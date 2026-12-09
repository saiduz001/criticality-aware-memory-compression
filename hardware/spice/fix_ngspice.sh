#!/bin/bash
# The PSP model compiled by openvaf-r uses the OSDI 0.4 interface, which needs
# ngspice 44 or newer. conda-forge only has ngspice 41, so build ngspice from
# source into ~/hw2/spice/ngspice and run the inverter test again.
set -e
S=~/hw2/spice; cd $S
sudo apt-get install -y -q build-essential bison flex libtool autoconf automake libreadline-dev git > /dev/null
V=45.2
echo "=== getting ngspice-$V source (GitHub mirror of the official repository) ==="
rm -rf ngspice-src
git clone -q --depth 1 -b ngspice-$V https://github.com/ngspice/ngspice ngspice-src
cd ngspice-src
echo "=== building ngspice-$V (5-10 minutes) ==="
./autogen.sh > autogen.log 2>&1 || { tail -20 autogen.log; exit 1; }
./configure --prefix=$S/ngspice --with-x=no --enable-osdi --enable-openmp --disable-debug --with-readline=yes > configure.log 2>&1 || { tail -20 configure.log; exit 1; }
make -j12 > make.log 2>&1 || { tail -30 make.log; exit 1; }
make install > install.log 2>&1
NG=$S/ngspice/bin/ngspice
$NG -v 2>&1 | grep -m1 ngspice
echo "=== test: sg13g2_inv_1 driving 10 fF, slow corner 1.08 V ==="
PDK=$S/IHP-Open-PDK/ihp-sg13g2; O=$PDK/libs.tech/ngspice/osdi
ok=0
for T in -40 25 125 150; do
cat > $S/inv_test.sp << EOT
* inverter test
.control
pre_osdi '$O/psp103.osdi'
.endc
.lib '$PDK/libs.tech/ngspice/models/cornerMOSlv.lib' mos_ss
.include '$PDK/libs.ref/sg13g2_stdcell/spice/sg13g2_stdcell.spice'
.temp $T
Vdd vdd 0 1.08
Vin in 0 PWL(0 0 0.5n 0 0.6n 1.08)
X1 out in vdd 0 sg13g2_inv_1
Cl out 0 10f
.tran 1p 3n
.meas tran tin when v(in)=0.54 rise=1
.meas tran tout when v(out)=0.54 fall=1
.meas tran dly param='tout-tin'
.end
EOT
  out=$(OMP_NUM_THREADS=1 $NG -b $S/inv_test.sp 2>&1)
  d=$(echo "$out" | grep -m1 "^dly" || true)
  if [ -n "$d" ]; then echo "T = $T C: $d"; ok=$((ok+1)); else echo "T = $T C: FAILED"; echo "$out" | grep -iE "error|osdi|warning" | head -8; fi
done
sed -i "s#--ngspice \$S/ng/bin/ngspice#--ngspice $NG#" $S/run_spice150.sh
grep -c "$NG" $S/run_spice150.sh > /dev/null && echo "run_spice150.sh now uses $NG"
[ $ok -eq 4 ] && echo "NGSPICE OK" || echo "NGSPICE TEST FAILED"
