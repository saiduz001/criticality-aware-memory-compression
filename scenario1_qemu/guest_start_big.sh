#!/bin/bash
# Scenario 1 v3, inside the guest: add the large perception task
# (YOLOv4 at 416x416, about 245 MB of weights).
cd ~/s1v3
setsid nohup bash -c 'cd dn && yes data/dog.jpg | ./darknet detector test cfg/coco.data cfg/yolov4-416.cfg yolov4.weights -dont_show' > big.log 2>&1 < /dev/null &
sleep 5
ps -eo pid,comm,rss --sort=-rss | head -10
