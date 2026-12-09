#!/bin/bash
# Hardware v2: check v1 and v2 BDI decompressors in simulation, then
# synthesise both for FPGA and for IHP SG13G2 130 nm, place them with OpenROAD
# and run static timing at the worst automotive corner (slow, 1.08 V, 125 C)
# and at the typical corner (1.2 V, 25 C).
set -e
H=~/hw2; R=$H/run; mkdir -p $R; cd $R
export PATH=$H/eda/bin:$PATH
P=$H/ihp/ihp-sg13g2/libs.ref/sg13g2_stdcell
export LEFDIR=$P/lef
SLOW=$P/lib/sg13g2_stdcell_slow_1p08V_125C.lib
TYP=$P/lib/sg13g2_stdcell_typ_1p20V_25C.lib
cp ~/rtl/bdi_decomp.v ~/rtl/tb_bdi.v ~/rtl/gen_vectors.py $H/bdi_decomp_v2.v $H/*.tcl .
echo "=== 1. simulation (4000 random lines per seed) ==="
iverilog -o sim_v1 tb_bdi.v bdi_decomp.v; iverilog -o sim_v2 tb_bdi.v bdi_decomp_v2.v
python3 gen_vectors.py 4000 1; vvp -n sim_v1 | grep -E "checked|PASS|FAIL"
for s in 1 7 99 123; do python3 gen_vectors.py 4000 $s > /dev/null; echo -n "v2 seed $s: "; vvp -n sim_v2 | grep -E "checked" ; done
echo "=== 2. FPGA synthesis (Yosys $(yosys -V | cut -d' ' -f2)) ==="
for v in bdi_decomp bdi_decomp_v2; do
  RTL=$v.v OUT=fpga_$v yosys -q -c fpga.tcl > /dev/null 2>&1
  echo "$v: LUTs=$(awk '/LUT[1-6] /{s+=$2} END{print s}' fpga_$v.stat.txt) FFs=$(awk '/FD[RSCP]E /{s+=$2} END{print s}' fpga_$v.stat.txt) CARRY4=$(awk '/CARRY4/{print $2}' fpga_$v.stat.txt)"
done
echo "=== 3. IHP SG13G2 synthesis (slow 1.08 V 125 C library) ==="
for v in bdi_decomp bdi_decomp_v2; do
  RTL=$v.v LIB=$SLOW OUT=ihp_$v yosys -q -c asic_ihp.tcl > ihp_$v.log 2>&1
  echo "$v: $(grep -E 'Number of cells' ihp_$v.stat.txt | head -1 | xargs)  $(grep 'Chip area' ihp_$v.stat.txt | xargs)"
done
echo "=== 4. OpenROAD placement + static timing (5 ns clock, ideal clock tree) ==="
for v in bdi_decomp bdi_decomp_v2; do
  for c in slow typ; do
    [ $c = slow ] && L=$SLOW || L=$TYP
    LIB=$L NET=ihp_$v.v PERIOD=5 TAG=x openroad -no_init -exit pnr_sta.tcl > pnr_${v}_$c.log 2>&1
    echo "$v $c: $(grep -E '^Design area' pnr_${v}_$c.log)  path delay $(grep -m1 'data arrival time' pnr_${v}_$c.log | awk '{print $1}') ns  $(grep -E '^Total ' pnr_${v}_$c.log | awk '{print "power " $5 " W"}')"
  done
done
echo "HW2 DONE"
