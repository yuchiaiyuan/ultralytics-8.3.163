from ultralytics import YOLO

if __name__ == "__main__":
    model = YOLO(r"yolo11n.pt")
    model.train(
        data=r"i6-tb2.yaml",
        epochs=200,
        imgsz=640,
        batch=-1,
        cache="ram",
        workers=0,
    )