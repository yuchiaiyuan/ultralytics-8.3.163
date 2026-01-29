from ultralytics import YOLO

model = YOLO(r"C:\deeplearning\ultralytics-8.3.163\runs\detect\train42\weights\best.pt")
print (model.task)
model.predict(
    source = r"rtsp://admin:7LIwsHkAu$@10.227.163.140:554/Streaming/Channels/101",
    save = False,
    show = True,
    #save_txt = True,
)