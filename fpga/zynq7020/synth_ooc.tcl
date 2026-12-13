# Non-project Vivado flow: out-of-context synthesis + implementation of the
# PST-SLVD AXI4-Stream IP for a Zynq-7020 (xc7z020clg400-1, PYNQ-Z2 part;
# use xc7z020clg484-1 for ZedBoard).
#   vivado -mode batch -source fpga/zynq7020/synth_ooc.tcl -tclargs [part] [period_ns]
set part   [expr {[llength $argv] > 0 ? [lindex $argv 0] : "xc7z020clg400-1"}]
set period [expr {[llength $argv] > 1 ? [lindex $argv 1] : "10.000"}]
set here   [file dirname [file normalize [info script]]]
set root   [file normalize "$here/../.."]
set out    "$root/build/zynq7020"
file mkdir $out

read_verilog [list $root/rtl/slvd_bm4.v $root/rtl/slvd_pq.v $root/rtl/slvd_core.v $root/rtl/slvd_axis.v]
read_xdc -mode out_of_context $here/slvd_ooc.xdc
synth_design -top slvd_axis -part $part -mode out_of_context -flatten_hierarchy rebuilt
if {$period ne "10.000"} {
  create_clock -name aclk -period $period [get_ports aclk]
}
report_utilization    -file $out/post_synth_util.rpt
opt_design
place_design
phys_opt_design
route_design
report_utilization     -hierarchical -file $out/post_route_util_hier.rpt
report_utilization     -file $out/post_route_util.rpt
report_timing_summary  -file $out/post_route_timing.rpt
report_power           -file $out/post_route_power.rpt
write_checkpoint -force $out/slvd_axis_routed.dcp
puts "WNS: [get_property SLACK [get_timing_paths -max_paths 1 -nworst 1 -setup]]"
