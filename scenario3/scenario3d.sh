#!/bin/bash
# Scenario 3D: same as 3C (100 cold jobs, co-runner at 150 MB/s, 2 MB frame read
# per period), but each job also reports its release lateness and frame-read
# time, so we get response times from release and deadline misses.
cd ~/gem5; B=~/bins; C=~/s3/v2/crit_se.py; G=./build/RISCV/gem5.opt
run() {  # $1=task $2=setup
  t=$1; s=$2
  OUT=m5out/s3d/${t}_${s}
  [ -f $OUT/stats.txt ] && grep -q simSeconds $OUT/stats.txt && return
  case $s in
    alone)        O="--mode nocomp";;
    nocomp)       O="--mode nocomp";;
    all250)       O="--mode all --x 250ns";;
    aware250)     O="--mode aware --x 250ns";;
    aware250eng)  O="--mode aware --x 250ns --meta 0.3 --ovf 0.05";;
    aware250prio) O="--mode aware --x 250ns --meta 0.3 --ovf 0.05 --prio";;
  esac
  if [ $t = statemate ]; then P=4000; D=410; else P=5000; D=510; fi
  CR="$B/${t}_p5.riscv 100 $P 0 500 7 2048"
  if [ $s = alone ]; then
    $G --outdir=$OUT $C $O --crit "$CR" > $OUT.log 2>&1
  else
    $G --outdir=$OUT $C $O --crit "$CR" --qm "$B/infotain3.riscv 8 $D 150" > $OUT.log 2>&1
  fi
  echo "done: $t $s"
}
export -f run; export B C G
mkdir -p m5out/s3d
for t in statemate powerwindow; do
  for s in nocomp all250 aware250 aware250prio aware250eng alone; do echo "$t $s"; done
done | xargs -P 12 -L 1 bash -c 'run "$0" "$1"'
echo "ALL SCENARIO 3D RUNS FINISHED"
