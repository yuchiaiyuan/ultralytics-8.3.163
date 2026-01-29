import datetime
import os
import time
import requests
from ultralytics import YOLO
import cv2

# ===================== 核心可配置参数（无需修改，保持原配置）=====================
MODEL_PATH = r"\\Mac\Home\Downloads\best-you.pt"
RTSP_URL = "rtsp://admin:7LIwsHkAu$@10.227.157.82:554/Streaming/Channels/101"
# RTSP_URL = r"C:\deeplearning\make_dataset\video\TB2-04L.mp4"
WINDOW_SIZE = (1280, 720)
CONF_THRESH = 0.4
TARGET_AREA = (1000, 800, 2600, 1200)  # 按你的需求调整区域坐标


none_product_num = 0  # 无产品/产品取走标识
none_product_flag = False  # 无产品/产品取走标识
new_product_num = 0  # 新产品标识
new_product_flag = False  # 新产品标识
try_count = 0 #检测不合格重试检测次数


# 📌 保存功能配置（核心：修改这部分即可控制保存行为）
SAVE_FRAMES = True  # 保存开关：True=开启保存，False=关闭保存
SAVE_PATH = r"C:\deeplearning\TB2"  # 保存根路径（自动创建，支持绝对/相对路径）
SAVE_ONLY_TARGET = True  # 仅保存「含区域内目标」的帧（True=节省空间，False=逐帧保存所有帧）
SAVE_FILENAME_TYPE = "time+frame"  # 文件名格式：time+frame=时间戳+帧计数，time=仅时间戳，frame=仅帧计数

# ==============================================================================

# 加载YOLO模型，关闭冗余日志
model = YOLO(MODEL_PATH)
model.verbose = False

# 创建可调整大小的显示窗口
cv2.namedWindow('Ultralytics', cv2.WINDOW_NORMAL)
cv2.resizeWindow('Ultralytics', *WINDOW_SIZE)



# 解析目标区域坐标并校验
area_x1, area_y1, area_x2, area_y2 = TARGET_AREA
assert area_x1 < area_x2 and area_y1 < area_y2 and area_x1 >=0 and area_y1 >=0, \
    "目标区域坐标无效！请保证 x1<x2、y1<y2 且所有坐标为非负数"


def ensure_directory_exists_os(dir_path: str) -> bool:
    """使用 os 模块实现的目录创建"""
    try:
        # 标准化路径（处理结尾斜杠）
        normalized_path = os.path.normpath(dir_path)

        # 检查并创建目录
        if not os.path.exists(normalized_path):
            os.makedirs(normalized_path, exist_ok=True)
        return True

    except OSError as e:
        print(f"目录创建失败 [{dir_path}]: {e}")
        return False

def draw_box_and_label(frame, box, label, color=(0, 255, 0), thickness=1, font_scale=0.8, font_thickness=2):
    """自定义绘制函数：保留原功能"""
    x1, y1, x2, y2 = map(int, box)
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, thickness)
    (w, h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, font_thickness)
    cv2.rectangle(frame, (x1, y1 - h - 5), (x1 + w, y1), color, -1)
    cv2.putText(frame, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, font_scale, (0, 0, 0), font_thickness)

def is_target_in_area(box, area):
    """
    判断目标是否在设定区域内：中心点判定法（修复Tensor类型转换）
    :param box: YOLO返回的Tensor类型检测框 (x1, y1, x2, y2)
    :param area: 设定目标区域 (x1, y1, x2, y2)
    :return: 布尔值（是否在区域内）、目标中心点坐标 (cx, cy)
    """
    # ✅ 修复Tensor类型：先转换为float数值再计算
    x1, y1, x2, y2 = float(box[0]), float(box[1]), float(box[2]), float(box[3])
    # 计算检测框的中心点坐标（原生float数值）
    cx = (x1 + x2) / 2
    cy = (y1 + y2) / 2
    ax1, ay1, ax2, ay2 = area
    # 判定规则：中心点在区域内 → 目标在区域内
    in_area = (ax1 < cx < ax2) and (ay1 < cy < ay2)
    return in_area, (cx, cy)

def get_vin():
    # 目标请求URL（含所有查询参数）
    url = "https://factory-mes-avi-service.prod-cncz02fa03.k8s.chehejia.com/viQueue"

    # 发起GET请求（params参数显式传递查询参数，比直接拼在URL更规范、易维护）
    params = {
        "requestUser": "AS2ATB2-AI",
        "workshop": "AS3",
        "lineSymbol": "AS3ATB2",
        "stationSymbol": "AS3ATB202"
    }

    # 发送请求并获取响应
    response = requests.get(url=url, params=params)

    # 解析响应数据（接口默认返回JSON格式，直接转为Python字典）
    data = response.json()

    # 打印结果（可根据需求处理data，如提取指定字段、保存到文件等）
    return data

# 开始RTSP流/视频流式检测
for result in model.predict(
        source=RTSP_URL,
        stream=True,
        conf=CONF_THRESH,
        save=False,
        show=False
):
    # 获取原始未标注帧
    frame = result.orig_img
    # 绘制设定的目标区域边框（红色）+ 区域名称
    cv2.rectangle(frame, (area_x1, area_y1), (area_x2, area_y2), (0, 0, 255), 2)
    cv2.putText(frame, "Target Area", (area_x1, area_y1 - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)

    in_area_result = {"3M": 0, "paomian1": 0}
    # 遍历所有检测结果，筛选并绘制
    if len(result.boxes) > 0:
        for box, score, cls in zip(result.boxes.xyxy, result.boxes.conf, result.boxes.cls):
            cls_name = model.names[int(cls)]  # 类别名称（int转换正常，无需修改）
            # ✅ 修复Tensor类型：置信度从Tensor转float再保留2位小数
            score_val = round(float(score), 2)
            # 判断目标是否在设定区域内（返回原生float中心点坐标）
            in_area, (cx, cy) = is_target_in_area(box, TARGET_AREA)
            # 中心点坐标保留1位小数（原生float可直接round）
            cx, cy = round(cx, 1), round(cy, 1)

            # 画面可视化区分：区域内绿框，区域外蓝框
            label = f"{cls_name}: {score_val}"
            if in_area:
                in_area_result[cls_name] += 1
                draw_box_and_label(frame, box, label, color=(0, 255, 0))
            else:
                draw_box_and_label(frame, box, label, color=(255, 0, 0))

    print(f"【目标区域内检测结果】：{in_area_result}")
    if in_area_result["paomian1"] == 0 and in_area_result["3M"] == 0:
        none_product_num += 1
        new_product_num = 0
        try_count = 0
        if none_product_num == 3:
            none_product_flag = True
            new_product_flag = False
        else:
            none_product_flag = False
    else:
        new_product_num += 1
        none_product_num = 0
        if new_product_num == 3:
            new_product_flag = True
            none_product_flag = False
        else:
            new_product_flag = False

    if new_product_flag:  #检测到新产品
        print("=================== 检测到新产品，保存检测结果 ===================")
        # 📌 核心保存逻辑：根据配置保存检测结果帧
        if SAVE_FRAMES:
                # 生成文件名和完整保存路径
            _3m_ = in_area_result["3M"]
            _pm_ = in_area_result["paomian1"]
            result = "OK" if _3m_ == 2 and _pm_ >= 12 else "NG"
            # 若不合格在重新检测 两次
            if result == "NG" and try_count < 3:
                new_product_num = 0
                try_count += 1
                print(f"!!!!!!!!!! 产品不合格，重检第{try_count}次 !!!!!!!!!!")

            data = get_vin()
            vin = data["data"][0]["vin"]


            save_filename =f'{vin}_{result}_3M-{_3m_}_PM-{_pm_}_{datetime.datetime.now().strftime("%Y%m%d %H%M%S")}.jpg'
            save_path = f'{SAVE_PATH}\\{datetime.datetime.now().strftime("%Y-%m-%d")}'
            ensure_directory_exists_os(save_path)

            save_full_path = os.path.join(save_path, save_filename)
            # 保存图片（cv2.imwrite：OpenCV核心保存函数，返回bool表示是否保存成功）
            save_success = cv2.imwrite(save_full_path, frame)
            # 打印保存信息
            if save_success:
                print(f"【保存成功】{save_full_path} ")
            else:
                print(f"【保存失败】无法保存 {save_full_path}，请检查路径权限/磁盘空间")

    if none_product_flag:  #检测到新产品
        print("-------------------- 产品被取走了 --------------------")
    # 显示带标注的帧
    cv2.imshow('Ultralytics', frame)

    time.sleep(1)

    # 按'q'键退出，兼容多系统
    if cv2.waitKey(1) & 0xFF == ord('q'):
        print("检测到退出指令，程序正常结束")
        break

# 释放所有资源，避免内存泄漏
cv2.destroyAllWindows()
del model
print("所有资源已释放完成")

