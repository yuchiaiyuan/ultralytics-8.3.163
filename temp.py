import requests
import json
import os
import logging
from datetime import datetime

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('feishu_sender.log')
    ]
)
logger = logging.getLogger('FeishuSender')

# 飞书应用配置
APP_ID = os.environ.get('FEISHU_APP_ID', "cli_a6aa5ab0b3309013")
APP_SECRET = os.environ.get('FEISHU_APP_SECRET', "L91MyAi8ep4CCLJsdW34pTSJA7IrDdDf")
CHAT_ID = os.environ.get('FEISHU_CHAT_ID', "oc_356ff72e0bac59c231c26731177322fa")

# 回调服务配置（腾讯云函数API网关地址）
CALLBACK_URL = os.environ.get('CALLBACK_URL', "https://1395323583-6i0li1xfed.ap-guangzhou.tencentscf.com")


def load_config_from_env():
    """从环境变量加载配置并覆盖默认值"""
    global APP_ID, APP_SECRET, CHAT_ID, CALLBACK_URL

    APP_ID = os.getenv('FEISHU_APP_ID', APP_ID)
    APP_SECRET = os.getenv('FEISHU_APP_SECRET', APP_SECRET)
    CHAT_ID = os.getenv('FEISHU_CHAT_ID', CHAT_ID)
    CALLBACK_URL = os.getenv('CALLBACK_URL', CALLBACK_URL)

    logger.info("当前配置:")
    logger.info(f"APP_ID: {APP_ID[:3]}...{APP_ID[-3:]}")
    logger.info(f"CHAT_ID: {CHAT_ID}")
    logger.info(f"CALLBACK_URL: {CALLBACK_URL}")


def get_tenant_access_token():
    """获取租户访问令牌"""
    url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    headers = {"Content-Type": "application/json"}
    payload = {
        "app_id": APP_ID,
        "app_secret": APP_SECRET
    }
    try:
        logger.info("获取租户访问令牌...")
        response = requests.post(url, headers=headers, json=payload)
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
        logger.info(f"上传图片: {image_path}")
        with open(image_path, 'rb') as file:
            # 显式设置Content-Type为multipart/form-data
            files = {'image': (os.path.basename(image_path), file, 'image/jpeg')}
            data = {"image_type": "message"}

            response = requests.post(url, headers=headers, files=files, data=data)
            response.raise_for_status()

            result = response.json()
            if result.get("code") != 0:
                logger.error(f"图片上传失败: {result.get('msg')}")
                logger.error(f"完整响应: {json.dumps(result, indent=2)}")
                return None

            image_key = result.get("data", {}).get("image_key")
            logger.info(f"图片上传成功，img_key: {image_key}")
            return image_key
    except Exception as e:
        logger.error(f"图片上传时出错: {str(e)}")
        return None


def create_card_content(image_key, state="pending", notes=None):
    """
    创建符合飞书规范的卡片消息内容
    包含完整的按钮交互功能，与腾讯云函数上的回调服务集成
    """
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
        # 添加按钮URL指向回调服务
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
                    "url": CALLBACK_URL,  # 关键添加：指定回调URL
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
                    "url": CALLBACK_URL,  # 关键添加：指定回调URL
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
    """发送消息到飞书，包含回调功能集成"""
    url = "https://open.feishu.cn/open-apis/im/v1/messages"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}"
    }

    # 构建请求体
    payload = {
        "receive_id": chat_id,
        "msg_type": "interactive",
        "content": json.dumps(content, ensure_ascii=False)  # 确保中文字符正确
    }

    # 查询参数
    params = {"receive_id_type": "chat_id"}

    try:
        logger.info("发送消息到飞书...")
        response = requests.post(
            url,
            headers=headers,
            params=params,
            json=payload
        )

        # 记录详细请求和响应信息
        logger.debug(f"请求URL: {url}")
        logger.debug(f"请求头: {headers}")
        logger.debug(f"请求体: {json.dumps(payload, indent=2, ensure_ascii=False)}")
        logger.debug(f"响应状态码: {response.status_code}")
        logger.debug(f"响应内容: {response.text}")

        # 检查响应状态
        response.raise_for_status()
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
        if 'response' in locals():
            logger.error(f"响应内容: {response.text}")
        return None


def send_detection_result(image_path, chat_id=None):
    """完整的检测结果发送流程"""
    try:
        # 获取访问令牌
        token = get_tenant_access_token()
        if not token:
            logger.error("无法获取访问令牌，程序终止")
            return False

        # 上传图片
        image_key = upload_image(image_path, token)
        if not image_key:
            logger.error("图片上传失败，程序终止")
            return False

        # 创建卡片内容
        card_content = create_card_content(image_key, state="pending")

        # 记录卡片内容（用于调试）
        with open("card_content.json", "w", encoding="utf-8") as f:
            json.dump(card_content, f, indent=2, ensure_ascii=False)
            logger.info("卡片内容已保存到 card_content.json")

        # 发送消息
        target_chat_id = chat_id or CHAT_ID
        message_id = send_message(target_chat_id, card_content, token)

        if message_id:
            logger.info(f"检测结果已成功发送到群聊 {target_chat_id}")
            logger.info(f"消息ID: {message_id}")
            return True

        logger.error("卡片消息发送失败")
        return False
    except Exception as e:
        logger.error(f"发送检测结果时出错: {str(e)}")
        return False


def main():
    """主函数：命令行入口"""
    # 加载配置
    load_config_from_env()

    # 示例图片路径 - 实际使用时应通过参数传入
    image_path = r"C:\deeplearning\ultralytics-8.3.163\dist\Image\TB2\2026-01-28\HLX12B173T1515508_OK_20260128 104026.jpg"

    # 发送检测结果
    success = send_detection_result(image_path)

    if success:
        logger.info("操作成功完成")
        return 0

    logger.error("操作失败")
    return 1


if __name__ == "__main__":
    import sys

    sys.exit(main())