#!/bin/bash
# Revised Scenario 2: latency sensitivity of the task body only, on LPDDR5,
# single core, every DRAM read delayed by X (compress all).
cd ~/gem5; B=~/bins; C=~/s3/v2/crit_se.py; G=./build/RISCV/gem5.opt
run() {  # $1=name $2=X(ns) $3..=crit command
  n=$1; x=$2; shift 2
  OUT=m5out/s2b/${n}_${x}
  [ -f $OUT/stats.txt ] && grep -q simSeconds $OUT/stats.txt && return
  if [ $x = 0 ]; then M="--mode nocomp"; else M="--mode all --x ${x}ns"; fi
  $G --outdir=$OUT $C $M --crit "$*" > $OUT.log 2>&1
  echo "done: $n $x"
}
export -f run; export B C G
mkdir -p m5out/s2b
for x in 0 5 20 50 100 250; do
  echo "statemate $x $B/statemate_p3.riscv 20 1000 256"
  echo "powerwindow $x $B/powerwindow_p3.riscv 10 2000 256"
  echo "basicmath $x $B/basicmath_job.riscv 2 1000 256 --"
  echo "bitcount $x $B/bitcount_job.riscv 2 1000 256 -- 75000"
  echo "qsort $x $B/qsort_job.riscv 2 1000 256 -- $B/qsort_input_small.dat"
  echo "susan $x $B/susan_job.riscv 2 1000 256 -- $B/susan_input_small.pgm /tmp/o_$x.pgm -s"
done | xargs -P 12 -L 1 bash -c 'run "$@"' _
echo "ALL SCENARIO 2B RUNS FINISHED"
