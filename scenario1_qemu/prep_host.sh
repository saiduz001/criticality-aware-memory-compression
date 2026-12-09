#!/bin/bash
# Scenario 1 v3, on the WSL host: build and download everything the guest needs.
set -e
K=~/s1v3; G=$K/guest; mkdir -p $G/dn/cfg $G/dn/data; cd $K
CC=riscv64-linux-gnu-gcc
# 1. control tasks as long-running periodic processes (objects from Scenario 3)
$CC -O2 -static -DTASK=statemate   periodic_rt.c ~/s3/sm.o -o $G/statemate_rt
$CC -O2 -static -DTASK=powerwindow periodic_rt.c ~/s3/pw.o -o $G/powerwindow_rt
# 2. ADAS perception: darknet with YOLOv4-tiny and YOLOv4 (pre-trained COCO weights)
[ -d darknet ] || git clone -q --depth 1 https://github.com/AlexeyAB/darknet.git
cd darknet
make -j8 CC=$CC CPP="riscv64-linux-gnu-g++ -std=c++11" LDFLAGS="-lm -pthread -static" > build.log 2>&1 || { tail -5 build.log; exit 1; }
cd $K
cp darknet/darknet $G/dn/
cp darknet/cfg/yolov4-tiny.cfg darknet/cfg/coco.data $G/dn/cfg/
sed -e 's/^width=608/width=416/' -e 's/^height=608/height=416/' darknet/cfg/yolov4.cfg > $G/dn/cfg/yolov4-416.cfg
cp -r darknet/data/labels darknet/data/coco.names darknet/data/dog.jpg $G/dn/data/
cd $G/dn
[ -f yolov4-tiny.weights ] || wget -q https://github.com/AlexeyAB/darknet/releases/download/darknet_yolo_v4_pre/yolov4-tiny.weights
[ -f yolov4.weights ] || wget -q https://github.com/AlexeyAB/darknet/releases/download/darknet_yolo_v3_optimal/yolov4.weights
# 3. infotainment media: a real 1080p H.264 clip (Big Buck Bunny, 10 s, 10 MB)
cd $G
[ -f bbb.mp4 ] || wget -q -O bbb.mp4 https://test-videos.co.uk/vids/bigbuckbunny/mp4/h264/1080/Big_Buck_Bunny_1080_10s_10MB.mp4
cp $K/pagemap.py $K/guest_*.sh $G/
chmod +x $G/*.sh $G/statemate_rt $G/powerwindow_rt
ls -lh $G $G/dn
# 4. functional check of YOLOv4-tiny in QEMU user mode
echo "--- YOLOv4-tiny on data/dog.jpg (QEMU user mode, about a minute) ---"
cd $G/dn && echo data/dog.jpg | qemu-riscv64-static ./darknet detector test cfg/coco.data cfg/yolov4-tiny.cfg yolov4-tiny.weights -dont_show 2>&1 | grep -E "Predicted|%" | head -6
echo "PREP OK"
