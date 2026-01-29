# -*- coding: utf-8 -*-
import requests
import json
import datetime
import base64
import hashlib
import hmac

# ======================== 【配置参数】 ========================
FEISHU_APP_ID = "cli_a6aa5ab0b3309013"
FEISHU_APP_SECRET = "L91MyAi8ep4CCLJsdW34pTSJA7IrDdDf"
FEISHU_VERIFICATION_TOKEN = "c-16f35a19b4cb8fe309ccb529f5d6537ebcf710d4"  # 从回调数据中获取的token
TIMEOUT = 10
FEISHU_DOMAIN = "https://open.feishu.cn"


# =================================================================================

def get_tenant_access_token():
    """获取租户访问令牌"""
    url = f"{FEISHU_DOMAIN}/open-apis/auth/v3/tenant_access_token/internal"
    headers = {"Content-Type": "application/json"}
    payload = {"app_id": FEISHU_APP_ID, "app_secret": FEISHU_APP_SECRET}

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=TIMEOUT)
        response.raise_for_status()
        token_data = response.json()

        if token_data.get("code") == 0:
            print("✅ 成功获取租户令牌")
            return token_data.get("tenant_access_token")
        else:
            print(f"❌ 获取token失败: {token_data}")
            return None
    except Exception as e:
        print(f"❌ 获取token异常: {str(e)}")
        return None


def parse_callback_data_corrected(body_data):
    """修正后的回调数据解析函数 - 根据实际回调数据结构调整"""
    print(f"📝 开始解析回调数据")

    # 处理挑战验证
    if "challenge" in body_data:
        return {"type": "challenge", "challenge": body_data["challenge"]}

    # 根据实际回调数据结构解析
    open_message_id = body_data.get("open_message_id", "")
    open_chat_id = body_data.get("open_chat_id", "")

    # 解析action数据
    action_data = body_data.get("action", {})
    action_value = action_data.get("value", {})

    action_type = action_value.get("action", "")
    img_key = action_value.get("image_key", "")

    result = {
        "open_message_id": open_message_id,
        "open_chat_id": open_chat_id,
        "action_type": action_type,
        "img_key": img_key
    }

    print(f"📝 解析结果: {result}")
    return result


def update_message_card_corrected(message_id, action_type, token):
    """修正后的消息卡片更新函数 - 严格按照飞书文档要求"""
    # 状态配置
    state_config = {
        "false_alarm": {"template": "green", "status_text": "已处理 - 误检测"},
        "quality_issue": {"template": "red", "status_text": "已处理 - 质量问题"}
    }

    config = state_config.get(action_type, state_config["false_alarm"])
    update_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 构建卡片内容 - 严格按照飞书文档示例格式
    card_content = {
        "config": {
            "wide_screen_mode": True,
            "enable_forward": True,
            "update_multi": True  # 重要：必须显式声明
        },
        "header": {
            "title": {
                "tag": "plain_text",
                "content": "【泡棉检测可疑缺陷预警】"
            },
            "template": config["template"]
        },
        "elements": [
            {
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"**状态**: {config['status_text']}"
                }
            },
            {
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"**处理时间**: {update_time}"
                }
            },
            {
                "tag": "note",
                "elements": [
                    {
                        "tag": "plain_text",
                        "content": f"处理完成于 {update_time}"
                    }
                ]
            }
        ]
    }

    # 严格按照飞书文档要求构建请求体
    request_body = {
        "content": json.dumps(card_content, ensure_ascii=False)
    }

    url = f"{FEISHU_DOMAIN}/open-apis/im/v1/messages/{message_id}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8",
    }

    try:
        print(f"📝 开始更新消息卡片: {message_id}")
        response = requests.patch(url, headers=headers, json=request_body, timeout=TIMEOUT)
        print(f"📝 更新接口响应状态码: {response.status_code}")
        print(f"📝 更新接口响应内容: {response.text}")

        if response.status_code == 200:
            result = response.json()
            if result.get("code") == 0:
                print("✅ 消息卡片更新成功")
                return True
            else:
                print(f"❌ 接口返回错误: {result}")
                return False
        else:
            print(f"❌ 接口返回非200状态码: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ 更新消息异常: {str(e)}")
        import traceback
        print(f"❌ 异常堆栈: {traceback.format_exc()}")
        return False


def main_handler(event, context):
    """修正后的主处理函数"""
    print(f"🚀 开始处理回调事件")

    try:
        # 解析请求体
        body_str = event.get("body", "{}")
        print(f"📝 原始请求体: {body_str}")

        try:
            body_data = json.loads(body_str) if body_str else {}
        except json.JSONDecodeError as e:
            print(f"❌ JSON解析失败: {str(e)}")
            return {
                "statusCode": 400,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"code": 400, "msg": "JSON格式错误"})
            }

        # 解析回调数据
        parsed_data = parse_callback_data_corrected(body_data)

        if not parsed_data:
            return {
                "statusCode": 400,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"code": 400, "msg": "解析回调数据失败"})
            }

        # 处理挑战验证
        if parsed_data.get("type") == "challenge":
            print("✅ 处理挑战验证请求")
            return {
                "statusCode": 200,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"challenge": parsed_data["challenge"]})
            }

        # 检查必要参数
        open_message_id = parsed_data.get("open_message_id")
        action_type = parsed_data.get("action_type")

        if not open_message_id:
            print("❌ 缺失参数: open_message_id")
            return {
                "statusCode": 400,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"code": 400, "msg": "缺失open_message_id参数"})
            }

        if not action_type:
            print("❌ 缺失参数: action_type")
            return {
                "statusCode": 400,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"code": 400, "msg": "缺失action_type参数"})
            }

        # 获取访问令牌
        token = get_tenant_access_token()
        if not token:
            return {
                "statusCode": 500,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"code": 500, "msg": "获取访问令牌失败"})
            }

        # 更新消息卡片
        success = update_message_card_corrected(open_message_id, action_type, token)

        if success:
            print("✅ 卡片更新成功")
            return {
                "statusCode": 200,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"code": 0, "msg": "处理成功"})
            }
        else:
            print("❌ 卡片更新失败")
            return {
                "statusCode": 500,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"code": 500, "msg": "卡片更新失败"})
            }

    except Exception as e:
        print(f"❌ 主函数异常: {str(e)}")
        import traceback
        print(f"❌ 异常堆栈: {traceback.format_exc()}")

        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"code": 500, "msg": "服务器内部错误"})
        }


# 本地测试
if __name__ == "__main__":
    # 使用您实际收到的回调数据进行测试
    test_event = {
        "body": json.dumps({
            "app_id": "cli_a6aa5ab0b3309013",
            "open_id": "ou_0405ecbc93535b7422606df7219f4ff7",
            "user_id": "c17e4315",
            "open_message_id": "om_x100b5895612d58a4b28b4661ff53161",
            "open_chat_id": "oc_356ff72e0bac59c231c26731177322fa",
            "tenant_key": "2c0f571beb8f975e",
            "token": "c-16f35a19b4cb8fe309ccb529f5d6537ebcf710d4",
            "action": {
                "value": {
                    "action": "false_alarm",
                    "image_key": "img_v3_02uc_30e91b71-09eb-4d2b-8b37-f928a81e0f3g"
                },
                "tag": "button"
            }
        })
    }

    result = main_handler(test_event, None)
    print(f"测试结果: {result}")