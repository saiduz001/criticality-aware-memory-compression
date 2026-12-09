#!/bin/bash
# One-time setup for the SPICE temperature check (Ubuntu 22.04 under WSL).
# Installs LLVM 18 and Rust, builds the OpenVAF-reloaded Verilog-A compiler,
# fetches the IHP SG13G2 SPICE models and cell netlists, compiles the PSP 103
# transistor model for ngspice (OSDI), installs ngspice from conda-forge and
# runs a small inverter test.
set -e
S=~/hw2/spice; mkdir -p $S; cd $S
echo "=== 1. LLVM 18 and Rust ==="
if [ ! -x /usr/lib/llvm-18/bin/llvm-config ]; then
  sudo apt-get update -q
  sudo apt-get install -y -q wget lsb-release software-properties-common gnupg
  wget -q https://apt.llvm.org/llvm.sh -O llvm.sh
  sudo bash llvm.sh 18
  sudo apt-get install -y -q llvm-18-dev libclang-18-dev libpolly-18-dev libzstd-dev zlib1g-dev libxml2-dev
fi
if [ ! -x ~/.cargo/bin/cargo ]; then
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal
fi
source ~/.cargo/env
echo "=== 2. OpenVAF-reloaded (takes 10-20 minutes) ==="
[ -d openvaf ] || git clone -q --depth 1 https://github.com/arpadbuermen/openvaf
( cd openvaf && export LLVM_SYS_181_PREFIX=/usr/lib/llvm-18 PATH=/usr/lib/llvm-18/bin:$PATH && \
  cargo build --release --features llvm18 --bin openvaf-r )
OV=$S/openvaf/target/release/openvaf-r
( cd openvaf && git log -1 --format='OpenVAF-reloaded commit %h %cd' )
echo "=== 3. IHP SG13G2 SPICE models and cell netlists ==="
if [ ! -d IHP-Open-PDK ]; then
  git clone -q --depth 1 --filter=blob:none --sparse https://github.com/IHP-GmbH/IHP-Open-PDK.git
  ( cd IHP-Open-PDK && git sparse-checkout set ihp-sg13g2/libs.tech/ngspice/models \
      ihp-sg13g2/libs.tech/verilog-a ihp-sg13g2/libs.ref/sg13g2_stdcell/spice )
fi
( cd IHP-Open-PDK && git log -1 --format='IHP-Open-PDK commit %h %cd' )
echo "=== 4. compile PSP 103 for ngspice ==="
PDK=$S/IHP-Open-PDK/ihp-sg13g2; O=$PDK/libs.tech/ngspice/osdi; mkdir -p $O
( cd $PDK/libs.tech/verilog-a && $OV -D__NGSPICE__ -o $O/psp103.osdi psp103/psp103.va )
ls -l $O/psp103.osdi
echo "=== 5. ngspice from conda-forge ==="
if [ ! -x $S/ng/bin/ngspice ]; then
  [ -x $S/bin/micromamba ] || curl -Ls https://micro.mamba.pm/api/micromamba/linux-64/latest | tar -xj -C $S bin/micromamba
  $S/bin/micromamba create -y -q -p $S/ng -c conda-forge ngspice
fi
$S/ng/bin/ngspice -v 2>&1 | grep -m1 ngspice
echo "=== 6. test: sg13g2_inv_1 driving 10 fF, slow corner 1.08 V ==="
for T in 125 150; do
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
echo -n "T = $T C: "; OMP_NUM_THREADS=1 $S/ng/bin/ngspice -b $S/inv_test.sp 2>&1 | grep -E "^dly|rror" | head -3
done
echo "SPICE SETUP OK"
