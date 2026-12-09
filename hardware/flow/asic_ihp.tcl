# Yosys synthesis for IHP SG13G2 standard cells. Env: RTL, LIB, OUT
yosys -import
set rtl $::env(RTL); set lib $::env(LIB); set out $::env(OUT)
read_verilog $rtl
synth -top bdi_decomp -flatten
dfflibmap -liberty $lib
abc -liberty $lib -D 2000
hilomap -hicell sg13g2_tiehi L_HI -locell sg13g2_tielo L_LO
setundef -zero
opt_clean -purge
tee -o $out.stat.txt stat -liberty $lib
write_verilog -noattr -noexpr $out.v
