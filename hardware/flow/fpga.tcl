# Yosys: FPGA (Xilinx 7-series) synthesis of the decompressor. Env: RTL, OUT
yosys -import
read_verilog $::env(RTL)
synth_xilinx -top bdi_decomp -flatten
tee -o $::env(OUT).stat.txt stat
