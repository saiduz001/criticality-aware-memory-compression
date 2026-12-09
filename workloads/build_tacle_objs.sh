#!/bin/bash
# Build the TACLeBench task objects used by the job wrappers (periodic*.c,
# periodic_rt.c): statemate (bench/sequential) and powerwindow (bench/app),
# compiled with main renamed, so a wrapper can call <task>_init() and
# <task>_main() once per job.
# usage: bash build_tacle_objs.sh [output folder, default ~/s3]
set -e
CC=riscv64-linux-gnu-gcc; T=~/tacle-bench; O=${1:-~/s3}
[ -d $T ] || git clone -q --depth 1 https://github.com/tacle/tacle-bench $T
mkdir -p $O; W=$(mktemp -d)
$CC -O2 -c -Dmain=bench_main $T/bench/sequential/statemate/statemate.c -o $O/sm.o
P=$T/bench/app/powerwindow
for f in $P/*.c; do
  $CC -O2 -c -Dmain=bench_main -I$P -I$P/powerwindow_HeaderFiles $f -o $W/$(basename $f .c).o
done
riscv64-linux-gnu-ld -r $W/*.o -o $O/pw.o
rm -rf $W
riscv64-linux-gnu-size $O/sm.o $O/pw.o
