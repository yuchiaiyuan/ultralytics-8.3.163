# region_mask.py
import cv2
import numpy as np
from shapely.geometry import Point, Polygon


class RegionMaskGenerator:
    def __init__(self, image_size):
        self.image_size = image_size  # (width, height)
        self.mask = None

    def create_mask_from_points(self, points):
        """从点列表创建二进制掩码"""
        # 创建全零掩码
        self.mask = np.zeros((self.image_size[1], self.image_size[0]), dtype=np.uint8)

        # 将点转换为numpy数组
        pts = np.array(points, dtype=np.int32)

        # 创建多边形填充掩码
        cv2.fillPoly(self.mask, [pts], 255)

        return self.mask

    def is_point_in_region(self, point, region_points):
        """检查点是否在区域内"""
        polygon = Polygon(region_points)
        return polygon.contains(Point(point))

    def apply_mask(self, image, mask):
        """应用掩码到图像"""
        return cv2.bitwise_and(image, image, mask=mask)