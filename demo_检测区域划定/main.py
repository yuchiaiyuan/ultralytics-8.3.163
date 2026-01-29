# main.py
import cv2
import argparse
from custom_region_detector import CustomRegionDetector
from region_setup_tool import RegionSetupTool


def main():
    parser = argparse.ArgumentParser(description='Custom Region Object Detection')
    parser.add_argument('--model', type=str, required=True, help='Path to YOLO model')
    parser.add_argument('--camera', type=str, required=True, help='Camera ID')
    parser.add_argument('--source', type=str, required=True, help='Video source (0 for webcam, or video file path)')
    parser.add_argument('--setup', action='store_true', help='Enter region setup mode')
    parser.add_argument('--images', type=str, help='Image for region setup')

    args = parser.parse_args()

    if args.setup:
        if not args.image:
            print("Error: --images parameter is required for setup mode")
            return

        # 进入区域设置模式
        setup_tool = RegionSetupTool(args.model)
        setup_tool.setup_region(args.camera, args.image)

    else:
        # 进入检测模式
        detector = CustomRegionDetector(args.model)

        # 打开视频源
        if args.source.isdigit():
            cap = cv2.VideoCapture(int(args.source))
        else:
            cap = cv2.VideoCapture(args.source)

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            # 在指定区域内进行检测
            detections = detector.detect_in_region(frame, args.camera)

            # 获取区域点用于绘制
            region_points = detector.config.get_region(args.camera)

            # 绘制检测结果
            result_frame = detector.draw_detections(frame, detections, region_points)

            # 显示结果
            cv2.imshow('Custom Region Detection', result_frame)

            # 按'q'退出
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

'''
使用命令行调用：
步骤1：划定检测范围
>python main.py --model yolo11n.pt --camera cam1 --source 0 --setup --images referenceImg.jpg
步骤2：启用检测
python main.py --model yolo11n.pt --camera cam1 --source rtsp://admin:7LIwsHkAu$@10.227.162.141:554/Streaming/Channels/101
'''