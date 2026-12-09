# OpenROAD: same flow as pnr_sta.tcl; the path report also lists input pins (for the SPICE check)
# for the synthesised decompressor. Env: NET (netlist), LIB (liberty used for
# timing), LEFDIR, PERIOD (ns), TAG (output prefix)
set lefdir $::env(LEFDIR)
read_lef $lefdir/sg13g2_tech.lef
read_lef $lefdir/sg13g2_stdcell.lef
read_liberty $::env(LIB)
read_verilog $::env(NET)
link_design bdi_decomp
create_clock -name clk -period $::env(PERIOD) [get_ports clk]
set_input_delay 0 -clock clk [delete_from_list [all_inputs] [get_ports clk]]
set_output_delay 0 -clock clk [all_outputs]
set_driving_cell -lib_cell sg13g2_buf_4 [delete_from_list [all_inputs] [get_ports clk]]
set_load 0.01 [all_outputs]
initialize_floorplan -utilization 55 -aspect_ratio 1 -core_space 5 -site CoreSite
make_tracks
place_pins -hor_layers Metal3 -ver_layers Metal2
set_wire_rc -signal -layer Metal3
set_wire_rc -clock -layer Metal4
global_placement -density 0.65
estimate_parasitics -placement
repair_design
detailed_placement
check_placement
estimate_parasitics -placement
set tag $::env(TAG)
report_design_area
report_worst_slack -max -digits 3
report_tns -digits 3
report_checks -path_delay max -format full -fields {input_pins fanout cap slew} -digits 4
report_power
exit
