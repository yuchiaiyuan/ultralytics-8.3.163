from ultralytics import YOLO
import cv2

# 加载模型
model = YOLO(r"C:\deeplearning\ultralytics-8.3.163\runs\detect\train47\weights\best.pt")

# 创建可调整大小的窗口
cv2.namedWindow('Ultralytics', cv2.WINDOW_NORMAL)
# 设置窗口大小（宽度，高度）
cv2.resizeWindow('Ultralytics', 1280, 720)  # 根据需要调整尺寸


center_x_norm = 0.0
# 进行预测
for result in model.predict(
        source=r"rtsp://admin:7LIwsHkAu$@10.227.156.239:554/Streaming/Channels/101",  #163.190,92；
        #source = r"C:\Program Files\hikvision\client\components\vmsclient.1\bin\Download\C1-17滑轮_20260107173250\C1-17滑轮_20260107091514-20260107092014_1.mp4",
        stream=True,  # 使用流模式
        conf=0.5,
        save=False,
        # save_txt=True,
):
    # 获取带标注的帧
    frame = result.plot()

    boxes = result.boxes.cpu().numpy()

    for box in boxes:
        # 方法1：直接获取归一化坐标
        x_min_norm, y_min_norm, x_max_norm, y_max_norm = box.xyxyn[0]

        # 方法2：如果你已经有了像素坐标，也可以手动归一化
        # x_min_pix, y_min_pix, x_max_pix, y_max_pix = box.xyxy[0]
        # x_min_norm = x_min_pix / width
        # ... 以此类推

        # 计算归一化后的中心点坐标（这对你的工位百分比计算非常关键！）
        center_x_norm = (x_min_norm + x_max_norm) / 2.0
        center_y_norm = (y_min_norm + y_max_norm) / 2.0

        print(f"归一化中心点坐标: ({center_x_norm:.3f}, {center_y_norm:.3f})")
        # 输出例如: 归一化中心点坐标: (0.500, 0.450)
        # 这意味着产品中心点位于图像正中间(50%宽度)和45%高度的位置

        # 如果你想将归一化坐标转换回像素坐标（通常不需要）：
        x_min_pixel = int(x_min_norm * 1920)
        y_min_pixel = int(y_min_norm * 1080)

    cv2.putText(frame, f"(PositionX:  {center_x_norm:.3f}%)", (1200, 300),
                cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 255), 5)
    # 显示帧
    cv2.imshow('Ultralytics', frame)

    # 按'q'退出
    if cv2.waitKey(1) == ord('q'):
        break

# 关闭所有窗口
cv2.destroyAllWindows()