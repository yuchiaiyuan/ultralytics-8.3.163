from ultralytics import YOLO
import cv2

# 加载模型
model = YOLO(r"C:\deeplearning\ultralytics-8.3.163\runs\detect\train42\weights\best.pt")

# 创建可调整大小的窗口
cv2.namedWindow('Ultralytics', cv2.WINDOW_NORMAL)
# 设置窗口大小（宽度，高度）
cv2.resizeWindow('Ultralytics', 1280, 720)  # 根据需要调整尺寸

# 进行预测
for result in model.predict(
        source="rtsp://admin:7LIwsHkAu$@10.227.163.190:554/Streaming/Channels/101",  #163.190,92；
        stream=True,  # 使用流模式
        conf=0.5,
        save=False,
        # save_txt=True,
):
    # 获取带标注的帧
    frame = result.plot()

    # 显示帧
    cv2.imshow('Ultralytics', frame)

    # 按'q'退出
    if cv2.waitKey(1) == ord('q'):
        break

# 关闭所有窗口
cv2.destroyAllWindows()