#!/bin/bash
# Revised Scenario 3: 100 periodic jobs of a critical task (core 0, critical
# pool) with random release jitter, next to a bandwidth-regulated infotainment
# co-runner (core 1, QM pool) at three read rates. Critical memory is tagged by
# address. Optional engine side traffic and critical-first arbitration.
cd ~/gem5; B=~/bins; C=~/s3/v2/crit_se.py; G=./build/RISCV/gem5.opt
run() {  # $1=task $2=rate(MB/s, 0 = alone) $3=setup
  t=$1; r=$2; s=$3
  OUT=m5out/s3b/${t}_${r}_${s}
  [ -f $OUT/stats.txt ] && grep -q simSeconds $OUT/stats.txt && return
  case $s in
    nocomp)       O="--mode nocomp";;
    all50)        O="--mode all --x 50ns";;
    all250)       O="--mode all --x 250ns";;
    aware50)      O="--mode aware --x 50ns";;
    aware250)     O="--mode aware --x 250ns";;
    all250eng)    O="--mode all --x 250ns --meta 0.3 --ovf 0.05";;
    aware250eng)  O="--mode aware --x 250ns --meta 0.3 --ovf 0.05";;
    aware250prio) O="--mode aware --x 250ns --meta 0.3 --ovf 0.05 --prio";;
  esac
  if [ $t = statemate ]; then P=1000; D=106; else P=2000; D=206; fi
  CR="$B/${t}_p3.riscv 100 $P 256 500 7"
  if [ $r = 0 ]; then
    $G --outdir=$OUT $C $O --crit "$CR" > $OUT.log 2>&1
  else
    $G --outdir=$OUT $C $O --crit "$CR" --qm "$B/infotain3.riscv 8 $D $r" > $OUT.log 2>&1
  fi
  echo "done: $t $r $s"
}
export -f run; export B C G
mkdir -p m5out/s3b
for t in statemate powerwindow; do
  echo "$t 0 nocomp"
  for r in 100 250 500; do
    for s in nocomp all50 all250 aware50 aware250 all250eng aware250eng aware250prio; do
      echo "$t $r $s"
    done
  done
done | xargs -P 12 -L 1 bash -c 'run "$0" "$1" "$2"'
echo "ALL SCENARIO 3B RUNS FINISHED"
