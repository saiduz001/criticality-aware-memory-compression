#!/bin/bash
# Short checks of the new gem5 build and configuration (about 2 minutes).
cd ~/gem5; B=~/bins; C=~/s3/v2/crit_se.py; G=./build/RISCV/gem5.opt
mkdir -p m5out/qt
$G --outdir=m5out/qt/a $C --mode aware --x 100ns --meta 0.3 --ovf 0.05 --prio \
   --crit "$B/statemate_p3.riscv 3 2000 256 500 1" --qm "$B/infotain3.riscv 8 7 250" > m5out/qt/a.log 2>&1
echo "=== aware + engine traffic + priority ==="
grep -E "^job|infotain|Exiting|rror|atal" m5out/qt/a.log
grep -E "critBypassReads|compressedReads|engineMetaReads|engineReloc|engineDropped|critReadLat::(samples|mean)|ncReadLat::mean|critReadMax|ncReadMax" m5out/qt/a/stats.txt
