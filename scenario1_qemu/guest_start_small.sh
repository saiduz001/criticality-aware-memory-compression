#!/bin/bash
# Scenario 1 v3, inside the guest: start the infotainment (QM) load and the
# first set of critical tasks (two control tasks + YOLOv4-tiny perception).
cd ~/s1v3
setsid nohup ./statemate_rt 1000   > /dev/null 2>&1 < /dev/null &
setsid nohup ./powerwindow_rt 5000 > /dev/null 2>&1 < /dev/null &
setsid nohup bash -c 'cd dn && yes data/dog.jpg | ./darknet detector test cfg/coco.data cfg/yolov4-tiny.cfg yolov4-tiny.weights -dont_show' > tiny.log 2>&1 < /dev/null &
# QM: real 1080p H.264 video playback (decoded in a loop at real-time pace)
setsid nohup ffmpeg -nostdin -loglevel error -stream_loop -1 -re -i bbb.mp4 -f null - > video.log 2>&1 < /dev/null &
# QM: display/composition buffers holding 20 decoded 1080p frames (BGRA)
ffmpeg -nostdin -loglevel error -y -i bbb.mp4 -frames:v 20 -pix_fmt bgra -f rawvideo /dev/shm/fb_pool.raw
sleep 5
ps -eo pid,comm,rss --sort=-rss | head -10
