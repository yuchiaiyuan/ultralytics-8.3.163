import requests
import json
import os
import sys
import logging
from datetime import datetime
from typing import Optional, Dict, List, Any

# ======================== 【配置专区 - 直接在此修改你的参数】 ========================
# 飞书应用核心配置
FEISHU_APP_ID = "cli_a6aa5ab0b3309013"
FEISHU_APP_SECRET = "L91MyAi8ep4CCLJsdW34pTSJA7IrDdDf"
FEISHU_CHAT_ID = "oc_356ff72e0bac59c231c26731177322fa"

# 默认检测图片路径
DEFAULT_DETECTION_IMAGE_PATH = r"C:\deeplearning\ultralytics-8.3.163\dist\Image\TB2\2026-01-28\HLX12B173T1515508_OK_20260128 104026.jpg"

# 状态配置映射
STATE_CONFIG: Dict[str, Dict[str, str]] = {
    "pending": {"color": "yellow", "text": "待处理", "desc": "待处理"},
    "false_alarm": {"color": "green", "text": "已处理 - 误检测", "desc": "已处理"},
    "quality_issue": {"color": "red", "text": "已处理 - 质量问题", "desc": "已处理"}
}
# =====================================================================================

# 日志配置
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler('feishu_defect_alert.log', encoding='utf-8')]
)
logger = logging.getLogger('FeishuDefectAlert')


def get_tenant_access_token() -> Optional[str]:
    """获取租户访问令牌"""
    if not FEISHU_APP_ID or not FEISHU_APP_SECRET:
        logger.error("飞书APP_ID/APP_SECRET未配置")
        return None

    url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    headers = {"Content-Type": "application/json"}
    payload = {"app_id": FEISHU_APP_ID, "app_secret": FEISHU_APP_SECRET}

    try:
        response = requests.post(url, headers=headers, data=json.dumps(payload), timeout=10)
        response.raise_for_status()
        token_data = response.json()
        if token_data.get("code") != 0:
            logger.error(f"获取令牌失败：{token_data.get('msg')}")
            return None
        return token_data.get("tenant_access_token")
    except Exception as e:
        logger.error(f"获取令牌异常：{str(e)}", exc_info=True)
        return None


def upload_image(image_path: str, token: str) -> Optional[str]:
    """上传图片到飞书，返回img_key"""
    image_path = os.path.abspath(image_path)
    if not os.path.exists(image_path) or not image_path.lower().endswith((".jpg", ".jpeg", ".png")):
        logger.error(f"图片路径无效：{image_path}")
        return None

    url = "https://open.feishu.cn/open-apis/im/v1/images"
    headers = {"Authorization": f"Bearer {token}"}
    try:
        with open(image_path, 'rb') as file:
            files = {'image': (os.path.basename(image_path), file, 'image/jpeg')}
            data = {"image_type": "message"}
            response = requests.post(url, headers=headers, files=files, data=data, timeout=30)
            response.raise_for_status()
            result = response.json()
            if result.get("code") != 0:
                logger.error(f"图片上传失败：{result.get('msg')}")
                return None
            return result.get("data", {}).get("image_key")
    except Exception as e:
        logger.error(f"图片上传异常：{str(e)}", exc_info=True)
        return None


def create_card_content(image_key: str, state: str = "pending", notes: Optional[List[Dict[str, str]]] = None) -> Dict[str, Any]:
    """构建飞书卡片（核心：飞书内置表单弹窗，无外部跳转）"""
    state_info = STATE_CONFIG.get(state, STATE_CONFIG["pending"])
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 基础卡片结构
    card = {
        "config": {"wide_screen_mode": True, "enable_forward": True},
        "header": {
            "title": {"tag": "plain_text", "content": "【泡棉检测可疑缺陷预警】"},
            "template": state_info["color"]
        },
        "elements": [
            {"tag": "div", "text": {"tag": "lark_md", "content": f"**状态**: {state_info['desc']}"}, "margin": "md"},
            {"tag": "div", "text": {"tag": "lark_md", "content": f"**时间**: {current_time}"}, "margin": "md"},
            {"tag": "img", "img_key": image_key, "alt": {"tag": "plain_text", "content": "检测图片"},
             "mode": "fit_horizontal", "preview": True, "margin": "md"}
        ]
    }

    # 备注区域（初始为空）
    if notes and isinstance(notes, list):
        for note in notes:
            card["elements"].append({
                "tag": "div",
                "text": {"tag": "lark_md", "content": f"**note**: {note['content']} (添加于 {note['time']})"},
                "margin": "md"
            })

    # 待处理状态显示按钮（飞书内置表单弹窗，关键修复：缩进+飞书新版表单协议）
    if state == "pending":
        button_group = {
            "tag": "action",
            "actions": [
                # 误报确认按钮（飞书内置输入框）
                {
                    "tag": "button",
                    "text": {"tag": "plain_text", "content": "误报确认"},
                    "type": "primary",
                    "value": {"action": "false_alarm", "image_key": image_key},
                    # 飞书新版confirm.form（确保输入框显示，无外部跳转）
                    "confirm": {
                        "title": {"tag": "plain_text", "content": "误报确认"},
                        "text": {"tag": "plain_text", "content": "请填写误报原因："},
                        "actions": [
                            {
                                "tag": "button",
                                "text": {"tag": "plain_text", "content": "确认"},
                                "type": "primary",
                                "name": "confirm"
                            },
                            {
                                "tag": "button",
                                "text": {"tag": "plain_text", "content": "取消"},
                                "type": "default",
                                "name": "cancel"
                            }
                        ],
                        "fields": [
                            {
                                "tag": "input",
                                "type": "textarea",
                                "name": "note",  # 备注字段名，回调时取这个值
                                "label": {"tag": "plain_text", "content": "误报原因"},
                                "required": True,
                                "placeholder": {"tag": "plain_text", "content": "请输入误报原因..."}
                            }
                        ]
                    }
                },
                # 缺陷确认按钮
                {
                    "tag": "button",
                    "text": {"tag": "plain_text", "content": "缺陷确认"},
                    "type": "danger",
                    "value": {"action": "quality_issue", "image_key": image_key},
                    "confirm": {
                        "title": {"tag": "plain_text", "content": "缺陷确认"},
                        "text": {"tag": "plain_text", "content": "请填写缺陷描述："},
                        "actions": [
                            {
                                "tag": "button",
                                "text": {"tag": "plain_text", "content": "确认"},
                                "type": "primary",
                                "name": "confirm"
                            },
                            {
                                "tag": "button",
                                "text": {"tag": "plain_text", "content": "取消"},
                                "type": "default",
                                "name": "cancel"
                            }
                        ],
                        "fields": [
                            {
                                "tag": "input",
                                "type": "textarea",
                                "name": "note",
                                "label": {"tag": "plain_text", "content": "缺陷描述"},
                                "required": True,
                                "placeholder": {"tag": "plain_text", "content": "请输入缺陷描述..."}
                            }
                        ]
                    }
                }
            ],
            "margin": "md"
        }
        card["elements"].append(button_group)

    return card


def send_message(chat_id: str, card_content: Dict[str, Any], token: str) -> Optional[str]:
    """发送卡片到飞书群"""
    if not chat_id or not card_content:
        logger.error("群ID或卡片内容为空")
        return None

    url = "https://open.feishu.cn/open-apis/im/v1/messages"
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    payload = {
        "receive_id": chat_id,
        "msg_type": "interactive",
        "content": json.dumps(card_content, ensure_ascii=False)
    }
    params = {"receive_id_type": "chat_id"}

    try:
        response = requests.post(url, headers=headers, params=params, data=json.dumps(payload), timeout=15)
        response.raise_for_status()
        result = response.json()
        if result.get("code") != 0:
            logger.error(f"发送失败：{result.get('msg')}")
            return None
        return result.get("data", {}).get("message_id")
    except Exception as e:
        logger.error(f"发送异常：{str(e)}", exc_info=True)
        return None


def main(image_path: Optional[str] = None):
    """主函数"""
    target_image_path = image_path if image_path else DEFAULT_DETECTION_IMAGE_PATH
    token = get_tenant_access_token()
    if not token:
        return
    image_key = upload_image(target_image_path, token)
    if not image_key:
        return
    card_content = create_card_content(image_key)
    message_id = send_message(FEISHU_CHAT_ID, card_content, token)
    if message_id:
        logger.info(f"卡片发送成功，消息ID：{message_id}")


if __name__ == "__main__":
    cli_image_path = sys.argv[1] if len(sys.argv) > 1 else None
    main(cli_image_path)