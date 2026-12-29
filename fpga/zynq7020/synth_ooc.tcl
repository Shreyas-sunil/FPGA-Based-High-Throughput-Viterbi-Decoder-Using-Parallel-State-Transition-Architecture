# Non-project Vivado flow: out-of-context synthesis + implementation of the
# PST-SLVD AXI4-Stream IP for a Zynq-7020 (xc7z020clg400-1, PYNQ-Z2 part;
# use xc7z020clg484-1 for ZedBoard).
#   vivado -mode batch -source fpga/zynq7020/synth_ooc.tcl -tclargs [part] [period_ns]
# Results go to build/zynq7020/. The script exits with an error when setup or
# hold timing is not met, so it can be used in a script or a sweep.
set part   [expr {[llength $argv] > 0 ? [lindex $argv 0] : "xc7z020clg400-1"}]
set period [expr {[llength $argv] > 1 ? [lindex $argv 1] : "10.000"}]
if {![string is double -strict $period] || $period <= 0} {
  error "period must be a positive number of ns, got '$period'"
}
set here   [file dirname [file normalize [info script]]]
set root   [file normalize "$here/../.."]
set out    "$root/build/zynq7020"
file mkdir $out

# The requested period must be known to synthesis, not only to place and route,
# so the constraint file is written with it before synth_design.
set fh [open $here/slvd_ooc.xdc r]; set xdc [read $fh]; close $fh
if {[regsub -line {^(create_clock .*-period )\S+} $xdc "\\1$period" xdc] != 1} {
  error "create_clock -period not found in slvd_ooc.xdc"
}
set fh [open $out/slvd_ooc.xdc w]; puts -nonewline $fh $xdc; close $fh

read_verilog [list $root/rtl/slvd_bm4.v $root/rtl/slvd_pq.v $root/rtl/slvd_core.v $root/rtl/slvd_axis.v]
read_xdc -mode out_of_context $out/slvd_ooc.xdc
synth_design -top slvd_axis -part $part -mode out_of_context -flatten_hierarchy rebuilt
write_checkpoint      -force $out/slvd_axis_synth.dcp
report_utilization    -file $out/post_synth_util.rpt
report_ram_utilization -file $out/post_synth_ram.rpt
report_timing_summary -file $out/post_synth_timing.rpt

proc slack {type} {
  return [get_property SLACK [get_timing_paths -max_paths 1 -nworst 1 -delay_type $type]]
}

opt_design
place_design -directive Explore
phys_opt_design -directive Explore
route_design -directive Explore
if {[slack max] < 0} {
  phys_opt_design -directive AggressiveExplore
}
report_utilization     -hierarchical -file $out/post_route_util_hier.rpt
report_utilization     -file $out/post_route_util.rpt
report_timing_summary  -max_paths 10 -file $out/post_route_timing.rpt
report_timing          -max_paths 20 -nworst 1 -sort_by group -file $out/post_route_paths.rpt
report_methodology     -file $out/post_route_methodology.rpt
report_drc             -file $out/post_route_drc.rpt
report_power           -file $out/post_route_power.rpt
write_checkpoint -force $out/slvd_axis_routed.dcp

set wns  [slack max]
set whs  [slack min]
set fmax [expr {1000.0 / ($period - $wns)}]
puts [format "RESULT part=%s period=%.3f ns WNS=%.3f ns WHS=%.3f ns Fmax=%.1f MHz" $part $period $wns $whs $fmax]
puts "Reports: $out"
if {$wns < 0 || $whs < 0} {
  error "timing not met, see $out/post_route_timing.rpt"
}
