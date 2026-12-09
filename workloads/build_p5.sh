#!/bin/bash
# Build the v5 periodic task binaries (prints body, release lateness and frame-read time).
set -e
cd ~/s3/v2
riscv64-linux-gnu-gcc -O2 -static -DTASK=statemate   s3d/periodic.c ~/s3/sm.o -o ~/bins/statemate_p5.riscv
riscv64-linux-gnu-gcc -O2 -static -DTASK=powerwindow s3d/periodic.c ~/s3/pw.o -o ~/bins/powerwindow_p5.riscv
qemu-riscv64-static ~/bins/statemate_p5.riscv 3 4000 0 500 7 2048
qemu-riscv64-static ~/bins/powerwindow_p5.riscv 2 5000 0 500 7 2048
echo "BUILD P5 OK"
