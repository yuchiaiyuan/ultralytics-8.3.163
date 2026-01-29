import requests
import json
import os
import sys
import logging
from datetime import datetime

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('feishu_bot.log')
    ]
)
logger = logging.getLogger('FeishuBot')

# 飞书应用配置
APP_ID = "cli_a6aa5ab0b3309013"  # 替换为你的应用ID
APP_SECRET = "L91MyAi8ep4CCLJsdW34pTSJA7IrDdDf"  # 替换为你的应用密钥
CHAT_ID = "oc_356ff72e0bac59c231c26731177322fa"  # 替换为目标群聊ID


def get_tenant_access_token():
    """获取租户访问令牌"""
    url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    headers = {"Content-Type": "application/json"}
    payload = {
        "app_id": APP_ID,
        "app_secret": APP_SECRET
    }
    try:
        logger.info("正在获取租户访问令牌...")
        response = requests.post(url, headers=headers, data=json.dumps(payload))
        response.raise_for_status()
        token_data = response.json()

        if token_data.get("code") != 0:
            logger.error(f"获取访问令牌失败: {token_data.get('msg')}")
            return None

        logger.info("成功获取租户访问令牌")
        return token_data.get("tenant_access_token")
    except Exception as e:
        logger.error(f"获取访问令牌时出错: {str(e)}")
        return None


def upload_image(image_path, token):
    """上传图片到飞书服务器并返回img_key"""
    url = "https://open.feishu.cn/open-apis/im/v1/images"
    headers = {"Authorization": f"Bearer {token}"}

    if not os.path.exists(image_path):
        logger.error(f"图片文件不存在: {image_path}")
        return None

    try:
        logger.info(f"正在上传图片: {image_path}")
        with open(image_path, 'rb') as file:
            files = {'image': (os.path.basename(image_path), file, 'image/jpeg')}
            data = {"image_type": "message"}

            response = requests.post(url, headers=headers, files=files, data=data)
            response.raise_for_status()

            result = response.json()
            if result.get("code") != 0:
                logger.error(f"图片上传失败: {result.get('msg')}")
                return None

            image_key = result.get("data", {}).get("image_key")
            logger.info(f"图片上传成功，img_key: {image_key}")
            return image_key
    except Exception as e:
        logger.error(f"图片上传时出错: {str(e)}")
        return None


def create_card_content(image_key, state="pending", notes=None):
    """创建符合飞书规范的卡片消息内容"""
    # 状态映射表
    state_config = {
        "pending": {"color": "red", "text": "待处理"},
        "false_alarm": {"color": "green", "text": "已处理 - 误检测"},
        "quality_issue": {"color": "yellow", "text": "已处理 - 质量问题"}
    }
    state_info = state_config.get(state, state_config["pending"])

    # 创建基础卡片结构
    card = {
        "config": {
            "wide_screen_mode": True,
            "enable_forward": True
        },
        "header": {
            "title": {
                "tag": "plain_text",
                "content": "检测结果"
            },
            "template": state_info["color"]
        },
        "elements": []
    }

    # 添加图片元素
    if image_key:
        card["elements"].append({
            "tag": "img",
            "img_key": image_key,
            "alt": {
                "tag": "plain_text",
                "content": "检测图片"
            },
            "mode": "fit_horizontal",
            "preview": True
        })

    # 添加状态文本
    card["elements"].append({
        "tag": "div",
        "text": {
            "tag": "lark_md",
            "content": f"**状态**: {state_info['text']}"
        }
    })

    # 添加备注信息
    if notes:
        for note in notes:
            card["elements"].append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"**备注**: {note['content']} (添加于 {note['time']} 由 {note['user']})"
                }
            })

    # 添加操作按钮（仅当待处理状态时）
    if state == "pending":
        card["elements"].append({
            "tag": "action",
            "actions": [
                {
                    "tag": "button",
                    "text": {
                        "tag": "plain_text",
                        "content": "误检测"
                    },
                    "type": "primary",
                    "value": json.dumps({
                        "action": "false_alarm",
                        "image_key": image_key
                    }),
                    "confirm": {
                        "title": {
                            "tag": "plain_text",
                            "content": "添加备注"
                        },
                        "text": {
                            "tag": "plain_text",
                            "content": "请填写误检测原因:"
                        },
                        "confirm": {
                            "tag": "plain_text",
                            "content": "确认"
                        },
                        "cancel": {
                            "tag": "plain_text",
                            "content": "取消"
                        },
                        "form": {
                            "tag": "form",
                            "elements": [{
                                "tag": "textarea",
                                "name": "note",
                                "required": True,
                                "placeholder": {
                                    "tag": "plain_text",
                                    "content": "备注内容..."
                                }
                            }]
                        }
                    }
                },
                {
                    "tag": "button",
                    "text": {
                        "tag": "plain_text",
                        "content": "质量问题"
                    },
                    "type": "danger",
                    "value": json.dumps({
                        "action": "quality_issue",
                        "image_key": image_key
                    }),
                    "confirm": {
                        "title": {
                            "tag": "plain_text",
                            "content": "添加备注"
                        },
                        "text": {
                            "tag": "plain_text",
                            "content": "请填写质量问题描述:"
                        },
                        "confirm": {
                            "tag": "plain_text",
                            "content": "确认"
                        },
                        "cancel": {
                            "tag": "plain_text",
                            "content": "取消"
                        },
                        "form": {
                            "tag": "form",
                            "elements": [{
                                "tag": "textarea",
                                "name": "note",
                                "required": True,
                                "placeholder": {
                                    "tag": "plain_text",
                                    "content": "备注内容..."
                                }
                            }]
                        }
                    }
                }
            ]
        })

    return card


def send_message(chat_id, content, token):
    """发送消息到飞书"""
    url = "https://open.feishu.cn/open-apis/im/v1/messages"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}"
    }

    # 构建请求体
    payload = {
        "receive_id": chat_id,
        "msg_type": "interactive",
        "content": json.dumps(content)
    }

    # 查询参数
    params = {"receive_id_type": "chat_id"}

    try:
        logger.info("正在发送消息到飞书...")
        response = requests.post(
            url,
            headers=headers,
            params=params,
            data=json.dumps(payload, ensure_ascii=False)
        )

        # 检查响应状态
        if response.status_code != 200:
            logger.error(f"消息发送失败，HTTP状态码: {response.status_code}")
            return None

        result = response.json()
        if result.get("code") != 0:
            logger.error(f"消息发送失败: 错误码 {result.get('code')}, 错误信息: {result.get('msg')}")
            return None

        logger.info("消息发送成功")
        message_id = result.get("data", {}).get("message_id")
        logger.info(f"消息ID: {message_id}")
        return message_id
    except Exception as e:
        logger.error(f"发送消息时出错: {str(e)}")
        return None


def main():
    """主函数：整合上传图片和发送消息流程"""
    try:
        # 步骤1：获取访问令牌
        token = get_tenant_access_token()
        if not token:
            logger.error("无法获取访问令牌，程序终止")
            return

        # 步骤2：上传本地图片
        image_path = r"C:\deeplearning\ultralytics-8.3.163\dist\Image\TB2\2026-01-28\HLX12B173T1515508_OK_20260128 104026.jpg"
        image_key = upload_image(image_path, token)

        if not image_key:
            logger.error("图片上传失败，程序终止")
            return

        # 步骤3：创建卡片内容（初始状态为待处理，无备注）
        card_content = create_card_content(image_key, state="pending")

        # 步骤4：发送卡片消息
        message_id = send_message(CHAT_ID, card_content, token)

        if message_id:
            logger.info(f"卡片消息已成功发送，消息ID: {message_id}")
        else:
            logger.error("卡片消息发送失败")

    except Exception as e:
        logger.error(f"程序发生未预期错误: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())


if __name__ == "__main__":
    main()