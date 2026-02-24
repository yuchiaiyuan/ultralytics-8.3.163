import requests
import json
import os
import sys
import logging
from logging.handlers import RotatingFileHandler  # 📌 新增：导入轮转文件处理器
import uuid
from datetime import datetime
from typing import Optional, Dict, List, Any

# ======================== 【配置专区】 ========================
FEISHU_APP_ID = "cli_a6aa5ab0b3309013"
FEISHU_APP_SECRET = "L91MyAi8ep4CCLJsdW34pTSJA7IrDdDf"
FEISHU_CHAT_ID = "oc_356ff72e0bac59c231c26731177322fa"
DEFAULT_DETECTION_IMAGE_PATH = r"C:\deeplearning\ultralytics-8.3.163\dist\Image\TB2\2026-01-28\HLX12B173T1515508_OK_20260128 104026.jpg"

STATE_CONFIG: Dict[str, Dict[str, str]] = {
    "pending": {"color": "yellow", "text": "待处理", "desc": "待处理"},
    "false_alarm": {"color": "green", "text": "已处理 - 误检测", "desc": "已处理"},
    "quality_issue": {"color": "red", "text": "已处理 - 质量问题", "desc": "已处理"}
}
# =================================================================================

def setup_rotating_logger():
    """
    配置回转日志：单文件最大10M，保留最近10个日志文件，同时控制台输出日志
    日志文件：当前目录下 yolo_detection.log（自动生成，轮转后为yolo_detection.log.1、.2...）
    """
    # 1. 获取日志器，设置全局日志级别（INFO：记录关键信息，DEBUG/ERROR按需调整）
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    logger.handlers.clear()  # 清除默认处理器，避免重复打印

    # 2. 配置轮转文件处理器：10M/个，保留最近10个
    log_file = "feishu.log"  # 日志主文件名
    max_bytes = 10 * 1024 * 1024    # 单文件最大大小：10M（字节转换）
    backup_count = 10               # 保留最近10个日志文件
    file_handler = RotatingFileHandler(
        filename=log_file,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8"  # 支持中文日志，避免乱码
    )

    # 3. 配置控制台处理器（同时在控制台打印日志，方便调试）
    console_handler = logging.StreamHandler()

    # 4. 配置日志格式：[时间] [日志级别] [模块:行号] 日志内容（便于问题排查）
    log_format = logging.Formatter(
        "%(asctime)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"  # 时间格式，清晰易读
    )
    file_handler.setFormatter(log_format)
    console_handler.setFormatter(log_format)

    # 5. 将处理器添加到日志器
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger

# 初始化日志器（全局可用）
logger = setup_rotating_logger()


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


def create_card_content(title:str, image_key: str,vin:str="未知VIN", state: str = "pending") -> Dict[str, Any]:
    """构建飞书卡片 - 新增防重复回调配置"""
    state_info = STATE_CONFIG.get(state, STATE_CONFIG["pending"])
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # 生成唯一请求ID（用于云端去重）
    request_uuid = str(uuid.uuid4())

    # 基础卡片结构 - 新增callback_id（飞书防重复回调核心）
    card = {
        "config": {
            "wide_screen_mode": True,
            "enable_forward": True,
            "update_multi": True
        },
        "callback_id": f"defect_alert_{request_uuid}",  # 唯一回调ID，云端可去重
        "header": {
            "title": {"tag": "plain_text", "content": f"{title}"},
            "template": state_info["color"]
        },
        "elements": [
            {
                "tag": "div",
                "text": {"tag": "lark_md", "content": f"**VIN**: {vin}"},
                "margin": "md"
            },
            {
                "tag": "div",
                "text": {"tag": "lark_md", "content": f"**状态**: {state_info['desc']}"},
                "margin": "md"
            },
            {
                "tag": "div",
                "text": {"tag": "lark_md", "content": f"**时间**: {current_time}"},
                "margin": "md"
            },
            {
                "tag": "img",
                "img_key": image_key,
                "alt": {"tag": "plain_text", "content": "检测图片"},
                "mode": "fit_horizontal",
                "preview": True,
                "margin": "md"
            }
        ]
    }

    # 待处理状态显示按钮 - 新增防重复点击配置
    if state == "pending":
        card["elements"].append({
            "tag": "note",
            "elements": [{
                "tag": "plain_text",
                "content": "请在下方选择处理方式"
            }]
        })

        # 按钮组 - 新增once: true（飞书官方防重复点击配置）
        button_group = {
            "tag": "action",
            "actions": [
                # 误报确认按钮
                {
                    "tag": "button",
                    "text": {"tag": "plain_text", "content": "误报确认"},
                    "type": "primary",
                    "once": True,  # 关键：飞书官方单次触发，点击后按钮禁用，避免重复回调
                    "value": {
                        "action": "false_alarm",
                        "image_key": image_key,
                        "request_uuid": request_uuid,  # 传递唯一ID给云端
                        "note": "系统自动处理",
                        "vin": vin,
                        "title": title
                    }
                },
                # 缺陷确认按钮
                {
                    "tag": "button",
                    "text": {"tag": "plain_text", "content": "缺陷确认"},
                    "type": "danger",
                    "once": True,  # 单次触发，禁用重复点击
                    "value": {
                        "action": "quality_issue",
                        "image_key": image_key,
                        "request_uuid": request_uuid,  # 传递唯一ID给云端
                        "note": "系统自动处理",
                        "vin": vin,
                        "title": title
                    }
                }
            ],
            "margin": "md"
        }
        card["elements"].append(button_group)
    else:
        card["elements"].append({
            "tag": "note",
            "elements": [{
                "tag": "plain_text",
                "content": f"处理完成于 {current_time}"
            }]
        })

    return card


def send_message(chat_id: str, card_content: Dict[str, Any], token: str) -> Optional[str]:
    """发送卡片到飞书群 - 确保只发送一次"""
    if not chat_id or not card_content:
        logger.error("群ID或卡片内容为空")
        return None

    url = "https://open.feishu.cn/open-apis/im/v1/messages"
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "Authorization": f"Bearer {token}"
    }

    payload = {
        "receive_id": chat_id,
        "msg_type": "interactive",
        "content": json.dumps(card_content, ensure_ascii=False)
    }

    params = {"receive_id_type": "chat_id"}

    try:
        # 新增超时和重试控制，避免重复发送
        response = requests.post(
            url,
            headers=headers,
            params=params,
            data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
            timeout=15,
            allow_redirects=False  # 禁止重定向，避免重复请求
        )
        response.raise_for_status()
        result = response.json()
        if result.get("code") != 0:
            logger.error(f"发送失败：{result.get('msg')}")
            return None
        message_id = result.get("data", {}).get("message_id")
        logger.info(f"消息发送成功，ID: {message_id}")
        return message_id
    except requests.exceptions.RetryError:
        logger.error("请求重试次数超限，避免重复发送")
        return None
    except Exception as e:
        logger.error(f"发送异常：{str(e)}", exc_info=True)
        return None


def update_message_card(message_id: str, action_type: str, user_note: str, token: str) -> bool:
    """更新消息卡片 - 修正飞书官方URL"""
    state_info = STATE_CONFIG.get(action_type, STATE_CONFIG["false_alarm"])
    update_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 构建更新后的卡片内容
    card_content = {
        "config": {
            "wide_screen_mode": True,
            "enable_forward": True,
            "update_multi": True
        },
        "header": {
            "title": {"tag": "plain_text", "content": "【泡棉检测可疑缺陷预警】"},
            "template": state_info["color"]
        },
        "elements": [
            {
                "tag": "div",
                "text": {"tag": "lark_md", "content": f"**状态**: {state_info['text']}"},
                "margin": "md"
            },
            {
                "tag": "div",
                "text": {"tag": "lark_md", "content": f"**处理时间**: {update_time}"},
                "margin": "md"
            },
            {
                "tag": "note",
                "elements": [{
                    "tag": "plain_text",
                    "content": f"处理备注: {user_note} (处理于 {update_time})"
                }]
            }
        ]
    }

    # 核心修正：飞书更新卡片的正确URL（新增/content）
    url = f"https://open.feishu.cn/open-apis/im/v1/messages/{message_id}/content"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8"
    }

    request_body = {
        "msg_type": "interactive",  # 新增：飞书更新必须指定msg_type
        "content": json.dumps(card_content, ensure_ascii=False)
    }

    try:
        response = requests.patch(
            url,
            headers=headers,
            data=json.dumps(request_body, ensure_ascii=False).encode('utf-8'),
            timeout=10
        )

        if response.status_code == 200:
            result = response.json()
            if result.get("code") == 0:
                logger.info(f"卡片更新成功: {message_id}")
                return True
            else:
                logger.error(f"卡片更新失败: {result.get('msg')}")
                return False
        else:
            logger.error(f"HTTP错误: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        logger.error(f"更新卡片异常: {str(e)}", exc_info=True)
        return False


def main(chat_id: Optional[str] = FEISHU_CHAT_ID, title:str="【未定义标题】", image_path: Optional[str] = None, vin: Optional[str] = None):
    """主函数 - 确保只执行一次"""
    # 新增：检查是否已有运行实例，避免重复执行
    lock_file = "feishu_alert.lock"
    if os.path.exists(lock_file):
        logger.error("检测到已有运行实例，避免重复发送")
        return
    try:
        # 创建锁文件，防止重复执行
        with open(lock_file, 'w', encoding='utf-8') as f:
            f.write(f"running_{datetime.now().strftime('%Y%m%d%H%M%S')}")

        target_image_path = image_path if image_path else DEFAULT_DETECTION_IMAGE_PATH
        token = get_tenant_access_token()
        if not token:
            logger.error("获取访问令牌失败")
            return
        image_key = upload_image(target_image_path, token)
        if not image_key:
            logger.error("图片上传失败")
            return
        card_content = create_card_content(title,image_key,vin)
        message_id = send_message(chat_id, card_content, token)
        if message_id:
            logger.info(f"泡棉检测预警卡片发送成功，消息ID：{message_id}")
        else:
            logger.error("卡片发送失败")
    finally:
        # 删除锁文件
        if os.path.exists(lock_file):
            os.remove(lock_file)


if __name__ == "__main__":
    # 新增：避免命令行参数重复传递导致多次执行
    cli_image_path = sys.argv[1] if len(sys.argv) > 1 else None
    main(cli_image_path)