import requests
import json
import time
import uuid
from datetime import datetime
from flask import Flask, request, jsonify

# 飞书应用配置
APP_ID = "cli_a6aa5ab0b3309013"  # 替换为你的应用ID
APP_SECRET = "L91MyAi8ep4CCLJsdW34pTSJA7IrDdDf"  # 替换为你的应用密钥

app = Flask(__name__)


def get_tenant_access_token():
    """获取租户访问令牌"""
    url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    headers = {"Content-Type": "application/json"}
    payload = {
        "app_id": APP_ID,
        "app_secret": APP_SECRET
    }
    try:
        response = requests.post(url, headers=headers, data=json.dumps(payload))
        response.raise_for_status()
        token_data = response.json()
        if token_data.get("code") != 0:
            print(f"获取访问令牌失败: {token_data.get('msg')}")
            return None
        return token_data.get("tenant_access_token")
    except Exception as e:
        print(f"获取访问令牌时出错: {str(e)}")
        return None


def create_card_content(image_key, state="pending", notes=None):
    """创建卡片消息内容，支持不同状态"""
    # 根据状态设置卡片颜色
    color_map = {
        "pending": "red",  # 待处理 - 红色
        "false_alarm": "green",  # 误检测 - 绿色
        "quality_issue": "yellow"  # 质量问题 - 黄色
    }
    color = color_map.get(state, "red")

    # 状态文本映射
    status_text = {
        "pending": "待处理",
        "false_alarm": "已处理 - 误检测",
        "quality_issue": "已处理 - 质量问题"
    }

    # 基础卡片元素
    elements = [
        {
            "tag": "img",
            "img_key": image_key,
            "alt": {"tag": "plain_text", "content": "检测图片"},
            "mode": "fit_horizontal",
            "preview": True
        },
        {
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": f"**状态**: {status_text[state]}"
            }
        }
    ]

    # 添加已有的备注信息
    if notes:
        for note in notes:
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"**备注**: {note['content']} (添加于 {note['time']} 由 {note['user']})"
                }
            })

    # 添加操作按钮（仅当待处理状态时显示）
    if state == "pending":
        elements.append({
            "tag": "action",
            "actions": [
                {
                    "tag": "button",
                    "text": {"tag": "plain_text", "content": "误检测"},
                    "type": "primary",
                    # 封装所有需要的信息在value中
                    "value": json.dumps({
                        "action": "false_alarm",
                        "image_key": image_key,
                        "current_state": state,
                        "notes": notes or []
                    }),
                    "confirm": {
                        "title": "添加备注",
                        "text": {"tag": "plain_text", "content": "请填写误检测原因:"},
                        "confirm_text": "确认",
                        "cancel_text": "取消",
                        "form": [{
                            "key": "note",
                            "required": True,
                            "placeholder": "备注内容...",
                            "type": "textarea"
                        }]
                    }
                },
                {
                    "tag": "button",
                    "text": {"tag": "plain_text", "content": "质量问题"},
                    "type": "danger",
                    # 封装所有需要的信息在value中
                    "value": json.dumps({
                        "action": "quality_issue",
                        "image_key": image_key,
                        "current_state": state,
                        "notes": notes or []
                    }),
                    "confirm": {
                        "title": "添加备注",
                        "text": {"tag": "plain_text", "content": "请填写质量问题描述:"},
                        "confirm_text": "确认",
                        "cancel_text": "取消",
                        "form": [{
                            "key": "note",
                            "required": True,
                            "placeholder": "备注内容...",
                            "type": "textarea"
                        }]
                    }
                }
            ]
        })

    return {
        "config": {
            "wide_screen_mode": True,
            "enable_forward": True
        },
        "header": {
            "title": {"tag": "plain_text", "content": "检测结果"},
            "template": color
        },
        "elements": elements
    }


def update_card_message(message_id, token, image_key, new_state, new_note, user_info, existing_notes=None):
    """更新卡片消息状态和内容"""
    url = f"https://open.feishu.cn/open-apis/im/v1/messages/{message_id}"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}"
    }

    # 准备备注列表
    all_notes = existing_notes or []
    if new_note:
        all_notes.append({
            "content": new_note,
            "user": user_info.get("name", "未知用户"),
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })

    # 创建更新后的卡片内容
    card_content = create_card_content(
        image_key,
        state=new_state,
        notes=all_notes
    )

    # 构建请求体
    payload = {
        "content": json.dumps(card_content)
    }

    try:
        response = requests.put(
            url,
            headers=headers,
            data=json.dumps(payload)
        )
        response.raise_for_status()

        result = response.json()
        if result.get("code") != 0:
            print(f"消息更新失败: {result.get('msg')}")
            return False

        print(f"消息更新成功！状态更新为: {new_state}")
        return True
    except Exception as e:
        print(f"消息更新时出错: {str(e)}")
        print("响应内容:", response.text if 'response' in locals() else "")
        return False


@app.route('/feishu/callback', methods=['POST'])
def feishu_callback():
    """处理飞书回调请求"""
    data = request.json

    # 验证回调请求（实际使用时需要验证签名）
    # if not verify_signature(request.headers, request.data):
    #     return jsonify({"error": "Invalid signature"}), 401

    # 处理URL验证
    if data.get("type") == "url_verification":
        return jsonify({"challenge": data.get("challenge")})

    # 处理卡片交互事件
    if data.get("type") == "event_callback":
        event = data.get("event")
        if event.get("type") == "message_card":
            return handle_card_interaction(event)

    return jsonify({"status": "ignored"}), 200


def handle_card_interaction(event):
    """处理卡片交互事件"""
    # 获取用户信息
    user_id = event.get("user", {}).get("open_id")
    message_id = event.get("open_message_id")

    # 获取按钮操作数据
    action_value = event.get("action", {}).get("value")
    if not action_value:
        print("未找到按钮操作值")
        return jsonify({"error": "Missing action value"}), 400

    try:
        # 解析按钮中封装的所有信息
        action_data = json.loads(action_value)
        action_type = action_data.get("action")
        image_key = action_data.get("image_key")
        current_state = action_data.get("current_state", "pending")
        existing_notes = action_data.get("notes", [])
    except Exception as e:
        print(f"解析按钮数据时出错: {str(e)}")
        return jsonify({"error": "Invalid action data"}), 400

    # 获取用户输入的新备注
    note_content = event.get("action", {}).get("form", {}).get("note")

    # 获取用户信息
    user_info = {
        "id": user_id,
        "name": f"用户{user_id[-4:]}" if user_id else "未知用户"
    }

    # 根据操作类型确定新状态
    if action_type == "false_alarm":
        new_state = "false_alarm"
    elif action_type == "quality_issue":
        new_state = "quality_issue"
    else:
        return jsonify({"error": "Unknown action type"}), 400

    # 获取访问令牌
    token = get_tenant_access_token()
    if not token:
        return jsonify({"error": "Failed to get access token"}), 500

    # 更新消息
    success = update_card_message(
        message_id,
        token,
        image_key,
        new_state,
        note_content,
        user_info,
        existing_notes
    )

    return jsonify({"success": success})


if __name__ == '__main__':
    # 启动回调服务
    app.run(host='0.0.0.0', port=5000, debug=True)