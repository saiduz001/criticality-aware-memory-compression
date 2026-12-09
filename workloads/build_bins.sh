#!/bin/bash
# Build all RISC-V workload binaries for the revised experiments.
set -e
CC=riscv64-linux-gnu-gcc
S=~/s3/v2; B=~/bins; mkdir -p $S/obj
cd $S
# TACLeBench tasks: reuse the objects built for Scenario 3 (main renamed)
$CC -O2 -static -DTASK=statemate   periodic_v3.c ~/s3/sm.o -o $B/statemate_p3.riscv
$CC -O2 -static -DTASK=powerwindow periodic_v3.c ~/s3/pw.o -o $B/powerwindow_p3.riscv
# MiBench automotive kernels: only the call of the benchmark's main is timed
F=$(find ~ -name basicmath_small.c -not -path "*/s3/*" 2>/dev/null | head -1)
[ -z "$F" ] && { echo "MiBench sources not found"; exit 1; }
M=$(dirname $(dirname $F)); echo "MiBench automotive folder: $M"
cd $M/basicmath && $CC -O2 -Dmain=bench_main -r -nostdlib basicmath_small.c rad2deg.c cubic.c isqrt.c -o $S/obj/bm.o
cd $M/bitcount  && $CC -O2 -Dmain=bench_main -r -nostdlib bitcnt_1.c bitcnt_2.c bitcnt_3.c bitcnt_4.c bitcnts.c bitfiles.c bitstrng.c bstr_i.c -o $S/obj/bc.o
cd $M/qsort     && $CC -O2 -Dmain=bench_main -r -nostdlib qsort_small.c -o $S/obj/qs.o
cd $M/susan     && $CC -O2 -Dmain=bench_main -r -nostdlib susan.c -o $S/obj/su.o
cp $M/qsort/input_small.dat $B/qsort_input_small.dat
cp $M/susan/input_small.pgm $B/susan_input_small.pgm
cd $S
$CC -O2 -static job_main.c obj/bm.o -lm -o $B/basicmath_job.riscv
$CC -O2 -static job_main.c obj/bc.o     -o $B/bitcount_job.riscv
$CC -O2 -static job_main.c obj/qs.o -lm -o $B/qsort_job.riscv
$CC -O2 -static job_main.c obj/su.o -lm -o $B/susan_job.riscv
# bandwidth-regulated infotainment co-runner
$CC -O2 -static infotain.c -o $B/infotain3.riscv
ls -lh $B/*_p3.riscv $B/*_job.riscv $B/infotain3.riscv
echo "BUILD OK"
