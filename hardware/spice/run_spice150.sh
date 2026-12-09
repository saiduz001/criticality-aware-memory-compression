#!/bin/bash
# Temperature check of the decompressor's critical path (run setup_spice.sh first).
# For v2 and v1: OpenROAD writes the critical path at the slow corner
# (1.08 V, 125 C) with input pins, then every cell arc on that path is simulated
# in ngspice with the IHP PSP models at -40, 25, 125 and 150 C.
set -e
H=~/hw2; S=$H/spice; R=$H/run; cd $R
export PATH=$H/eda/bin:$PATH
P=$H/ihp/ihp-sg13g2/libs.ref/sg13g2_stdcell
export LEFDIR=$P/lef
SLOW=$P/lib/sg13g2_stdcell_slow_1p08V_125C.lib
PDK=$S/IHP-Open-PDK/ihp-sg13g2
cp $S/path_report.tcl $S/arc_spice.py .
for v in bdi_decomp_v2 bdi_decomp; do
  echo "=== $v: OpenROAD path report ==="
  LIB=$SLOW NET=ihp_$v.v PERIOD=5 TAG=x openroad -no_init -exit path_report.tcl > path_${v}_slow.log 2>&1
  grep -m1 "data arrival time" path_${v}_slow.log
  echo "=== $v: SPICE per arc ==="
  python3 arc_spice.py --rpt path_${v}_slow.log --lib $SLOW \
    --cells $PDK/libs.ref/sg13g2_stdcell/spice/sg13g2_stdcell.spice \
    --models $PDK/libs.tech/ngspice/models --osdi $PDK/libs.tech/ngspice/osdi/psp103.osdi \
    --ngspice $S/ngspice/bin/ngspice --corner mos_ss --vdd 1.08 --temps=-40,25,125,150 --jobs 6 --out spice_$v
done
cp spice_bdi_decomp*.txt spice_bdi_decomp*.csv path_bdi_decomp*_slow.log /mnt/c/Users/zaman/Downloads/
echo "SPICE150 DONE"
