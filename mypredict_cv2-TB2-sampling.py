import datetime
import os,json
import time
import requests
import logging  # 📌 新增：导入日志模块
from logging.handlers import RotatingFileHandler  # 📌 新增：导入轮转文件处理器
from ultralytics import YOLO
import cv2
import feishu_send
# ===================== 第一步：配置回转日志（核心新增）=====================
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
    log_file = "yolo_detection.log"  # 日志主文件名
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

# ===================== 核心可配置参数（保持原配置不变）=====================

# 默认配置值
DEFAULT_CONFIG = {
    "WINDOW_SIZE": [1280, 720],
    "TARGET_AREA": [1000, 800, 2600, 1200],
    "CONF_THRESH": 0.4,
    "stationSymbol": "AS3ATB202",
    "IP": "10.227.157.82",
    "MODEL_NAME": "best-you.pt",
    "FEATURES": 1,
    "FEATURE1_NAME": "label1",
    "FEATURE1_NUM": 1,
    "FEATURE2_NAME": "label2",
    "FEATURE2_NUM": 1,
    "FEATURE3_NAME": "label3",
    "FEATURE3_NUM": 1,
    "CHAT_ID":"oc_a65ff23a19a97e7846560c5e18ce9fe3",
    "TITLE":"【未定义标题】"


}

# 配置文件路径
CONFIG_FILE = "config.json"

def load_config():
    """从JSON文件加载配置，失败则返回默认配置"""
    if not os.path.exists(CONFIG_FILE):
        logger.error(f"⚠️ 配置文件 '{CONFIG_FILE}' 不存在，使用默认配置")
        return DEFAULT_CONFIG

    try:
        with open(CONFIG_FILE, 'r',encoding='utf-8') as f:
            config = json.load(f)
            logger.info(f"✅ 成功加载配置文件: {CONFIG_FILE}")
            return config
    except Exception as e:
        logger.error(f"❌ 配置文件加载失败: {str(e)}，使用默认配置")
        return DEFAULT_CONFIG

# 加载配置
config = load_config()
# 提取配置值（带默认值回退）
WINDOW_SIZE = tuple(config.get("WINDOW_SIZE", DEFAULT_CONFIG["WINDOW_SIZE"]))
CONF_THRESH = config.get("CONF_THRESH", DEFAULT_CONFIG["CONF_THRESH"])
TARGET_AREA = tuple(config.get("TARGET_AREA", DEFAULT_CONFIG["TARGET_AREA"]))
STATION_SYMBOL = config.get("stationSymbol", DEFAULT_CONFIG["stationSymbol"])
MODEL_PATH = config.get("MODEL_NAME", DEFAULT_CONFIG["MODEL_NAME"])
RTSP_URL = f'rtsp://admin:7LIwsHkAu$@{config.get("IP", DEFAULT_CONFIG["IP"])}:554/Streaming/Channels/101'
FEATURES = config.get("FEATURES", DEFAULT_CONFIG["FEATURES"])
FEATURE1_NAME = config.get("FEATURE1_NAME", DEFAULT_CONFIG["FEATURE1_NAME"])
FEATURE1_NUM = config.get("FEATURE1_NUM", DEFAULT_CONFIG["FEATURE1_NUM"])
FEATURE2_NAME = config.get("FEATURE2_NAME", DEFAULT_CONFIG["FEATURE2_NAME"])
FEATURE2_NUM = config.get("FEATURE2_NUM", DEFAULT_CONFIG["FEATURE2_NUM"])
FEATURE3_NAME = config.get("FEATURE3_NAME", DEFAULT_CONFIG["FEATURE3_NAME"])
FEATURE3_NUM = config.get("FEATURE3_NUM", DEFAULT_CONFIG["FEATURE3_NUM"])
CHAT_ID = config.get("CHAT_ID", DEFAULT_CONFIG["CHAT_ID"])
TITLE = config.get("TITLE", DEFAULT_CONFIG["TITLE"])

# 打印当前配置（可选）
logger.info(f"当前配置: WINDOW_SIZE={WINDOW_SIZE}, CONF_THRESH={CONF_THRESH}, TARGET_AREA={TARGET_AREA} , STATION_SYMBOL={STATION_SYMBOL}, \
            MODEL_PATH={MODEL_PATH},RTSP_URL={RTSP_URL},FEATURES = {FEATURES},FEATURE1_NAME = {FEATURE1_NAME},FEATURE1_NUM = {FEATURE1_NUM},\
            FEATURE2_NAME = {FEATURE2_NAME},FEATURE2_NUM = {FEATURE2_NUM},FEATURE3_NAME = {FEATURE3_NAME},FEATURE3_NUM = {FEATURE3_NUM}\
            CHAT_ID={CHAT_ID},TITLE={TITLE}")



none_product_num = 0  # 无产品/产品取走计数
none_product_flag = False  # 无产品/产品取走标识
new_product_num = 0  # 新产品计数
new_product_flag = False  # 新产品标识
try_count = 0  # 检测不合格重试检测次数
task_id = 0
result_status = "None"

# 📌 保存功能配置（保持原配置不变）
SAVE_FRAMES = True  # 保存开关：True=开启保存，False=关闭保存
SAVE_PATH = r"Image"  # 保存根路径（自动创建，支持绝对/相对路径）
SAVE_ONLY_TARGET = True  # 仅保存「含区域内目标」的帧（True=节省空间，False=逐帧保存所有帧）
SAVE_FILENAME_TYPE = "time+frame"  # 文件名格式：time+frame=时间戳+帧计数，time=仅时间戳，frame=仅帧计数

# ==============================================================================

def ensure_directory_exists_os(dir_path: str) -> bool:
    """使用 os 模块实现的目录创建（📌 替换print为日志）"""
    try:
        normalized_path = os.path.normpath(dir_path)
        if not os.path.exists(normalized_path):
            os.makedirs(normalized_path, exist_ok=True)
            logger.info(f"目录创建成功：{normalized_path}")
        return True
    except OSError as e:
        logger.error(f"目录创建失败 [{dir_path}]，错误信息：{str(e)}")
        return False

def draw_box_and_label(frame, box, label, color=(0, 255, 0), thickness=1, font_scale=0.8, font_thickness=2):
    """自定义绘制函数（保持原功能不变）"""
    x1, y1, x2, y2 = map(int, box)
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, thickness)
    (w, h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, font_thickness)
    cv2.rectangle(frame, (x1, y1 - h - 5), (x1 + w, y1), color, -1)
    cv2.putText(frame, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, font_scale, (0, 0, 0), font_thickness)

def is_target_in_area(box, area):
    """判断目标是否在设定区域内（保持原功能不变）"""
    x1, y1, x2, y2 = float(box[0]), float(box[1]), float(box[2]), float(box[3])
    cx = (x1 + x2) / 2
    cy = (y1 + y2) / 2
    ax1, ay1, ax2, ay2 = area
    in_area = (ax1 < cx < ax2) and (ay1 < cy < ay2)
    return in_area, (cx, cy)

def get_vin():
    """获取VIN码（📌 增加日志+异常处理，替换print）"""
    url = "https://factory-mes-avi-service.prod-cncz02fa03.k8s.chehejia.com/viQueue"
    params = {
        "requestUser": "AS2ATB2-AI",
        "workshop": "AS3",
        "lineSymbol": "AS3ATB2",
        "stationSymbol": STATION_SYMBOL
    }
    try:
        response = requests.get(url=url, params=params, timeout=10)
        response.raise_for_status()  # 非200状态码抛出异常
        data = response.json()
        vin = data["data"][0]["vin"]
        logger.info(f"VIN码获取成功：{vin}")
        return data
    except requests.exceptions.ConnectionError:
        logger.error("VIN码请求失败：网络连接异常，无法访问接口")
    except requests.exceptions.Timeout:
        logger.error("VIN码请求失败：接口响应超时（超过10秒）")
    except requests.exceptions.HTTPError as e:
        logger.error(f"VIN码请求失败：HTTP错误，状态码{response.status_code}，详情：{str(e)}")
    except (KeyError, IndexError):
        logger.error(f"VIN码解析失败：接口返回数据格式异常，原始数据：{data if 'data' in locals() else '无'}")
    except Exception as e:
        logger.error(f"VIN码获取异常：未知错误，详情：{str(e)}")
    return None

# ===================== 程序主逻辑（📌 替换所有print为日志）=====================
if __name__ == "__main__":
    # 初始化日志后，打印程序启动信息
    logger.info("="*20 + " YOLO检测程序启动 " + "="*20)
    logger.info(f"模型路径：{MODEL_PATH}")
    logger.info(f"RTSP流地址：{RTSP_URL}")
    logger.info(f"目标检测区域：{TARGET_AREA}")
    logger.info(f"置信度阈值：{CONF_THRESH}")

    # 加载YOLO模型
    try:
        model = YOLO(MODEL_PATH)
        model.verbose = False
        logger.info("YOLO模型加载成功")
    except Exception as e:
        logger.error(f"YOLO模型加载失败，错误信息：{str(e)}", exc_info=True)
        exit(1)  # 模型加载失败，直接退出程序

    # 创建显示窗口
    cv2.namedWindow('Ultralytics', cv2.WINDOW_NORMAL)
    cv2.resizeWindow('Ultralytics', *WINDOW_SIZE)
    logger.info("检测显示窗口创建成功，窗口大小：{WINDOW_SIZE}")

    # 解析并校验目标区域
    area_x1, area_y1, area_x2, area_y2 = TARGET_AREA
    try:
        assert area_x1 < area_x2 and area_y1 < area_y2 and area_x1 >=0 and area_y1 >=0, \
            "目标区域坐标无效！请保证 x1<x2、y1<y2 且所有坐标为非负数"
        logger.info("目标检测区域坐标校验通过")
    except AssertionError as e:
        logger.error(f"目标检测区域坐标校验失败：{str(e)}", exc_info=True)
        exit(1)

    # 开始RTSP流/视频流式检测
    try:
        detection_generator = model.predict(
            source=RTSP_URL,
            stream=True,
            conf=CONF_THRESH,
            save=False,
            show=False
        )
        logger.info("RTSP流/视频流读取成功，开始检测")
    except Exception as e:
        logger.error(f"RTSP流/视频流读取失败，错误信息：{str(e)}", exc_info=True)
        exit(1)

    # 逐帧检测
    for result in detection_generator:
        frame = result.orig_img
        frame_back = frame.copy()

        # 绘制目标区域
        cv2.rectangle(frame, (area_x1, area_y1), (area_x2, area_y2), (0, 0, 255), 2)
        cv2.putText(frame, "Target Area", (area_x1, area_y1 - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)

        in_area_result = {FEATURE1_NAME: 0, FEATURE2_NAME: 0, FEATURE3_NAME: 0}

        # 遍历检测结果
        if len(result.boxes) > 0:
            for box, score, cls in zip(result.boxes.xyxy, result.boxes.conf, result.boxes.cls):
                cls_name = model.names[int(cls)]
                score_val = round(float(score), 2)
                in_area, (cx, cy) = is_target_in_area(box, TARGET_AREA)
                cx, cy = round(cx, 1), round(cy, 1)

                label = f"{cls_name}: {score_val}"
                if in_area:
                    in_area_result[cls_name] += 1
                    draw_box_and_label(frame, box, label, color=(0, 255, 0))
                else:
                    draw_box_and_label(frame, box, label, color=(255, 0, 0))

        # 记录目标区域内检测结果
        logger.info(f"【目标区域检测结果】{FEATURE1_NAME}：{in_area_result[FEATURE1_NAME]}，{FEATURE2_NAME}：{in_area_result[FEATURE2_NAME]}，{FEATURE3_NAME}：{in_area_result[FEATURE3_NAME]}")

        # 添加检测结果备注
        desc_text = f"{task_id} | Result[{result_status}] | {FEATURE1_NAME}[{in_area_result[FEATURE1_NAME]}] | {FEATURE2_NAME}[{in_area_result[FEATURE2_NAME]}] | {FEATURE3_NAME}[{in_area_result[FEATURE3_NAME]}]"
        cv2.putText(frame, desc_text, (200, 2000),
                    cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 255, 0), 5)

        # 产品状态判断
        logger.info(f"计算周期({task_id})，无件:{none_product_flag} - {none_product_num} 次，新品：{new_product_flag} - {new_product_num}次，重试：{try_count} 次")
        if in_area_result[FEATURE1_NAME] == 0 and in_area_result[FEATURE2_NAME] == 0 and in_area_result[FEATURE3_NAME] == 0:
            none_product_num += 1
            new_product_num = 0
            if none_product_num == 1: #次数过多会导致无法识别新产品
                task_id += 1
                try_count = 0
                none_product_flag = True
                new_product_flag = False
                result_status = "None"
                logger.info("-"*30 + " 检测到产品被取走 " + "-"*30)
            else:
                none_product_flag = False
        else:
            new_product_num += 1
            none_product_num = 0
            if new_product_num == 3:
                new_product_flag = True
                none_product_flag = False
                if try_count == 0:
                    logger.info("="*30 + " 检测到新产品，开始校验结果 " + "="*30)
            else:
                new_product_flag = False

        # 新产品检测逻辑
        if new_product_flag:
            _feature1_ = in_area_result[FEATURE1_NAME]
            _feature2_ = in_area_result[FEATURE2_NAME]
            _feature3_ = in_area_result[FEATURE3_NAME]
            if FEATURES == 1:
                result_status = "OK" if _feature1_ >= FEATURE1_NUM else "NG"
            elif FEATURES == 2:
                result_status = "OK" if _feature1_  >= FEATURE1_NUM and  _feature2_  >= FEATURE2_NUM else "NG"
            elif FEATURES == 3:
                result_status = "OK" if _feature1_  >= FEATURE1_NUM and  _feature2_  >= FEATURE2_NUM and  _feature3_  >= FEATURE3_NUM else "NG"

            # 获取VIN码，失败则跳过保存
            data = get_vin()
            if not data:
                logger.error("VIN码获取失败")
                #new_product_flag = False
                #new_product_num = 0
                vin = "_未知VIN_"
            else:
                vin = data["data"][0]["vin"]


            # 生成保存路径和文件名
            if SAVE_FRAMES:
                save_filename = f'{task_id}-{vin}_{result_status}_{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.jpg'
                save_path = f'{SAVE_PATH}\\{datetime.datetime.now().strftime("%Y-%m-%d")}'
                ensure_directory_exists_os(save_path)
                save_full_path = os.path.join(save_path, save_filename)

                # 保存图片
                save_success = cv2.imwrite(save_full_path, frame)

                '''
                #为游老师截取图片
                paths =  f'C:\\deeplearning\\TB2\\origin\\{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.jpg'
                cv2.imwrite(paths, frame_back)

                # 调整对比度参数 (1.0 为原始, >1 增强, <1 减弱)
                contrast_factor = 2  # 增强对比度
                adjusted = cv2.convertScaleAbs(frame_back, alpha=contrast_factor, beta= -240)
                paths = f'C:\\deeplearning\\TB2\\t1\\{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.jpg'
                cv2.imwrite(paths, adjusted)

                # 调整对比度参数 (1.0 为原始, >1 增强, <1 减弱)
                contrast_factor = 2  # 增强对比度
                adjusted = cv2.convertScaleAbs(frame_back, alpha=contrast_factor, beta=-255)
                paths = f'C:\\deeplearning\\TB2\\t2\\{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.jpg'
                cv2.imwrite(paths, adjusted)
                '''


                if save_success:
                    logger.info(f"{vin}检测结果图片保存成功：{save_full_path}，结果：{result_status}，{FEATURE1_NAME}数量：{_feature1_}，{FEATURE2_NAME}数量：{_feature2_}，{FEATURE3_NAME}数量：{_feature3_}")
                else:
                    logger.error(f"{vin}检测结果图片保存失败：{save_full_path}（请检查路径权限/磁盘空间）")

                # 不合格重检逻辑
                if result_status == "NG" and try_count < 3:
                    try_count += 1
                    new_product_num = 0
                    logger.warning(f"__________{vin}产品检测不合格，开始第{try_count}次重检（最大3次）__________")

                # 保存首次检测图片路径，防止后两次检测时产品被取走，推不带产品图片消息
                if try_count == 1 and result_status == "NG":
                    first_img_path = save_full_path
                # 飞书预警消息
                if try_count == 3 and result_status == "NG":
                    try_count += 1
                    feishu_send.main(CHAT_ID,TITLE,first_img_path or save_full_path, vin)

        # 显示带标注的帧
        cv2.imshow('Ultralytics', frame)
        time.sleep(1)

        # 按'q'键退出
        if cv2.waitKey(1) & 0xFF == ord('q'):
            logger.info("检测到退出指令（按下q键），程序开始正常退出")
            break

    # 释放所有资源
    cv2.destroyAllWindows()
    del model
    logger.info("所有资源已释放完成（窗口/模型）")
    logger.info("="*50 + " YOLO检测程序正常结束 " + "="*50)