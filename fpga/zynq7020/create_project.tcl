# Create a Vivado project for the GUI: RTL, out-of-context constraints and both
# self-checking testbenches with their golden-model vectors.
#   make -C sim clean && make -C sim vectors FRAMES=100     (needs Python + numpy)
#   vivado -mode batch -source fpga/zynq7020/create_project.tcl -tclargs [part]
#   vivado build/vivado/slvd.xpr
set part [expr {[llength $argv] > 0 ? [lindex $argv 0] : "xc7z020clg400-1"}]
set here [file dirname [file normalize [info script]]]
set root [file normalize "$here/../.."]
set vec  "$root/sim/vectors"

create_project -force slvd $root/build/vivado -part $part
add_files -norecurse [list $root/rtl/slvd_bm4.v $root/rtl/slvd_pq.v $root/rtl/slvd_core.v $root/rtl/slvd_axis.v]
set_property top slvd_axis [get_filesets sources_1]

add_files -fileset constrs_1 -norecurse $here/slvd_ooc.xdc
# slvd_axis has more ports than the package has pins, so it is built on its own
# out of context. For a bitstream, package the IP and use a block design.
set_property -name {STEPS.SYNTH_DESIGN.ARGS.MORE OPTIONS} -value {-mode out_of_context} -objects [get_runs synth_1]

if {[file exists $vec/params.vh]} {
  add_files -fileset sim_1 -norecurse [list $root/tb/tb_slvd_core.v $root/tb/tb_slvd_axis.v $vec/sym.mem $vec/exp.mem]
  set_property include_dirs $vec [get_filesets sim_1]
  set_property top tb_slvd_axis  [get_filesets sim_1]
  set_property -name {xsim.simulate.runtime} -value {all} -objects [get_filesets sim_1]
} else {
  puts "WARNING: no vectors in $vec, simulation sources not added. Run: make -C sim vectors FRAMES=100"
}
update_compile_order -fileset sources_1
puts "Project: $root/build/vivado/slvd.xpr"
