# Package slvd_axis as a Vivado IP so it can be dropped into a Zynq-7020 block
# design (Zynq PS -> AXI DMA MM2S -> slvd_axis -> AXI DMA S2MM).
#   vivado -mode batch -source fpga/zynq7020/package_ip.tcl
# In the block design set the AXI DMA stream widths to 16 bits (MM2S) and
# 128 bits (S2MM). Every decoded frame is one 128-bit beat with tlast = 1.
set here [file dirname [file normalize [info script]]]
set root [file normalize "$here/../.."]
set ipdir "$root/build/ip/slvd_axis"
file delete -force $ipdir                ;# generated output of an earlier run
file mkdir $ipdir
create_project -force slvd_ip $root/build/ip_proj -part xc7z020clg400-1
add_files [list $root/rtl/slvd_bm4.v $root/rtl/slvd_pq.v $root/rtl/slvd_core.v $root/rtl/slvd_axis.v]
set_property top slvd_axis [current_fileset]
update_compile_order -fileset sources_1
ipx::package_project -root_dir $ipdir -vendor user.org -library user -taxonomy /UserIP -import_files
set core [ipx::current_core]
set_property display_name "PST-SLVD Viterbi decoder" $core
set_property description  "Serial list Viterbi decoder for CRC-aided tail-biting convolutional codes, AXI4-Stream" $core

# s_axis / m_axis are inferred from the port names, their clock and reset from
# the X_INTERFACE attributes in slvd_axis.v. Stop if any of that is missing.
foreach busif {s_axis m_axis aclk aresetn} {
  if {[llength [ipx::get_bus_interfaces $busif -of_objects $core]] == 0} {
    error "bus interface $busif was not inferred"
  }
}
set_property core_revision 1 $core
ipx::create_xgui_files $core
ipx::update_checksums $core
ipx::check_integrity $core
ipx::save_core $core
close_project
puts "IP packaged in $ipdir"
