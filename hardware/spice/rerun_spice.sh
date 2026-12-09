#!/bin/bash
# SPICE part of run_spice150.sh only, with the fixed arc_spice.py.
# Uses the OpenROAD path reports that run_spice150.sh already wrote.
set -e
H=~/hw2; S=$H/spice; R=$H/run; cd $R
P=$H/ihp/ihp-sg13g2/libs.ref/sg13g2_stdcell
SLOW=$P/lib/sg13g2_stdcell_slow_1p08V_125C.lib
PDK=$S/IHP-Open-PDK/ihp-sg13g2
cp $S/arc_spice.py .
for v in bdi_decomp_v2 bdi_decomp; do
  [ -f path_${v}_slow.log ] || { echo "missing path_${v}_slow.log: run run_spice150.sh first"; exit 1; }
  echo "=== $v: SPICE per arc ==="
  python3 arc_spice.py --rpt path_${v}_slow.log --lib $SLOW \
    --cells $PDK/libs.ref/sg13g2_stdcell/spice/sg13g2_stdcell.spice \
    --models $PDK/libs.tech/ngspice/models --osdi $PDK/libs.tech/ngspice/osdi/psp103.osdi \
    --ngspice $S/ngspice/bin/ngspice --corner mos_ss --vdd 1.08 --temps=-40,25,125,150 --jobs 6 --out spice_$v
done
cp spice_bdi_decomp*.txt spice_bdi_decomp*.csv /mnt/c/Users/zaman/Downloads/
echo "SPICE150 DONE"
