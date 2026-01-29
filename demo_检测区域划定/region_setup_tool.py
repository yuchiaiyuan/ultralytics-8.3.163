# region_setup_tool.py
import cv2
import numpy as np
from custom_region_detector import CustomRegionDetector


class RegionSetupTool:
    def __init__(self, model_path):
        self.detector = CustomRegionDetector(model_path)
        self.current_points = []
        self.drawing = False
        self.current_camera = None
        self.current_image = None

    def mouse_callback(self, event, x, y, flags, param):
        """鼠标回调函数用于绘制区域"""
        if event == cv2.EVENT_LBUTTONDOWN:
            self.drawing = True
            self.current_points.append((x, y))

        elif event == cv2.EVENT_MOUSEMOVE and self.drawing:
            pass  # 可以实时显示绘制过程

        elif event == cv2.EVENT_LBUTTONUP:
            self.drawing = False

    def setup_region(self, camera_id, image_path):
        """交互式设置检测区域"""
        self.current_camera = camera_id
        self.current_points = []

        # 读取图像
        image = cv2.imread(image_path)
        self.current_image = image.copy()

        # 创建窗口和鼠标回调
        cv2.namedWindow('Region Setup')
        cv2.setMouseCallback('Region Setup', self.mouse_callback)

        print("Instructions:")
        print("1. Click to add points to define the detection region")
        print("2. Press 'r' to reset points")
        print("3. Press 's' to save the region")
        print("4. Press 'q' to quit without saving")

        while True:
            # 显示图像和当前点
            display_image = self.current_image.copy()

            # 绘制当前点
            for i, point in enumerate(self.current_points):
                cv2.circle(display_image, point, 5, (0, 0, 255), -1)
                if i > 0:
                    cv2.line(display_image, self.current_points[i - 1], point, (0, 255, 0), 2)

            # 如果有点，绘制闭合区域
            if len(self.current_points) > 2:
                pts = np.array(self.current_points, dtype=np.int32)
                cv2.polylines(display_image, [pts], True, (0, 255, 255), 2)

            cv2.imshow('Region Setup', display_image)

            key = cv2.waitKey(1) & 0xFF

            if key == ord('r'):  # 重置
                self.current_points = []

            elif key == ord('s'):  # 保存
                if len(self.current_points) > 2:
                    self.detector.set_camera_region(camera_id, self.current_points)
                    print(f"Region saved for camera {camera_id}")
                    break

            elif key == ord('q'):  # 退出
                print("Exiting without saving")
                break

        cv2.destroyAllWindows()