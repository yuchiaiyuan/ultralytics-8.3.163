# config.py
import json
import os


class CameraConfig:
    def __init__(self, config_file="camera_config.json"):
        self.config_file = config_file
        self.config = self.load_config()

    def load_config(self):
        if os.path.exists(self.config_file):
            with open(self.config_file, 'r') as f:
                return json.load(f)
        return {}

    def save_config(self):
        with open(self.config_file, 'w') as f:
            json.dump(self.config, f, indent=4)

    def set_region(self, camera_id, region_points):
        """设置摄像机的检测区域"""
        if camera_id not in self.config:
            self.config[camera_id] = {}

        self.config[camera_id]['detection_region'] = region_points
        self.save_config()

    def get_region(self, camera_id):
        """获取摄像机的检测区域"""
        if camera_id in self.config and 'detection_region' in self.config[camera_id]:
            return self.config[camera_id]['detection_region']
        return None

    def list_cameras(self):
        """列出所有配置的摄像机"""
        return list(self.config.keys())