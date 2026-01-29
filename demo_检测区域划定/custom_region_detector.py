# custom_region_detector.py
import cv2
import numpy as np
from ultralytics import YOLO
from region_mask import RegionMaskGenerator
from config import CameraConfig


class CustomRegionDetector:
    def __init__(self, model_path, config_file="camera_config.json"):
        self.model = YOLO(model_path)
        self.config = CameraConfig(config_file)
        self.mask_generator = None

    def set_camera_region(self, camera_id, region_points):
        """设置摄像机的检测区域"""
        self.config.set_region(camera_id, region_points)

    def detect_in_region(self, image, camera_id, confidence_threshold=0.5):
        """在指定区域内进行检测"""
        # 获取摄像机配置的区域
        region_points = self.config.get_region(camera_id)

        if region_points is None:
            # 如果没有设置区域，在整个图像上检测
            results = self.model(image, conf=confidence_threshold)
            return self.process_results(results[0], image, None)

        # 初始化掩码生成器
        height, width = image.shape[:2]
        self.mask_generator = RegionMaskGenerator((width, height))

        # 创建区域掩码
        mask = self.mask_generator.create_mask_from_points(region_points)

        # 应用掩码
        masked_image = self.mask_generator.apply_mask(image, mask)

        # 在掩码图像上进行检测
        results = self.model(masked_image, conf=confidence_threshold)

        # 处理结果，过滤区域外的检测
        return self.process_results(results[0], image, region_points)

    def process_results(self, results, image, region_points):
        """处理检测结果，过滤区域外的检测"""
        detections = []
        height, width = image.shape[:2]

        if results.boxes is not None:
            boxes = results.boxes.cpu().numpy()

            for i, box in enumerate(boxes):
                # 获取边界框坐标
                x1, y1, x2, y2 = box.xyxy[0].astype(int)
                confidence = box.conf[0]
                class_id = int(box.cls[0])

                # 计算中心点
                center_x = (x1 + x2) / 2
                center_y = (y1 + y2) / 2

                # 如果指定了区域，检查是否在区域内
                if region_points is not None:
                    if not self.mask_generator.is_point_in_region((center_x, center_y), region_points):
                        continue  # 跳过区域外的检测

                detections.append({
                    'bbox': [x1, y1, x2, y2],
                    'center': (center_x, center_y),
                    'confidence': confidence,
                    'class_id': class_id,
                    'class_name': results.names[class_id]
                })

        return detections

    def draw_detections(self, image, detections, region_points=None):
        """在图像上绘制检测结果和区域"""
        result_image = image.copy()

        # 绘制检测区域
        if region_points is not None:
            pts = np.array(region_points, dtype=np.int32)
            cv2.polylines(result_image, [pts], True, (0, 255, 255), 2)
            cv2.putText(result_image, "Detection Region", (pts[0][0], pts[0][1] - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)

        # 绘制检测结果
        for detection in detections:
            x1, y1, x2, y2 = detection['bbox']
            confidence = detection['confidence']
            class_name = detection['class_name']

            # 绘制边界框
            cv2.rectangle(result_image, (x1, y1), (x2, y2), (0, 255, 0), 2)

            # 绘制标签
            label = f"{class_name}: {confidence:.2f}"
            cv2.putText(result_image, label, (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)

            # 绘制中心点
            center_x, center_y = detection['center']
            cv2.circle(result_image, (int(center_x), int(center_y)), 5, (0, 0, 255), -1)

        return result_image