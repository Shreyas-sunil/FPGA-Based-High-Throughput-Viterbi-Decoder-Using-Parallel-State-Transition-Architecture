# Package slvd_axis as a Vivado IP so it can be dropped into a Zynq-7020 block
# design (Zynq PS -> AXI DMA MM2S -> slvd_axis -> AXI DMA S2MM).
#   vivado -mode batch -source fpga/zynq7020/package_ip.tcl
set here [file dirname [file normalize [info script]]]
set root [file normalize "$here/../.."]
set ipdir "$root/build/ip/slvd_axis"
file mkdir $ipdir
create_project -force slvd_ip $root/build/ip_proj -part xc7z020clg400-1
add_files [list $root/rtl/slvd_bm4.v $root/rtl/slvd_pq.v $root/rtl/slvd_core.v $root/rtl/slvd_axis.v]
set_property top slvd_axis [current_fileset]
update_compile_order -fileset sources_1
ipx::package_project -root_dir $ipdir -vendor user.org -library user -taxonomy /UserIP -import_files
ipx::infer_bus_interfaces xilinx.com:interface:axis_rtl:1.0 [ipx::current_core]
ipx::associate_bus_interfaces -busif s_axis -clock aclk [ipx::current_core]
ipx::associate_bus_interfaces -busif m_axis -clock aclk [ipx::current_core]
set_property core_revision 1 [ipx::current_core]
ipx::create_xgui_files [ipx::current_core]
ipx::update_checksums [ipx::current_core]
ipx::save_core [ipx::current_core]
close_project
puts "IP packaged in $ipdir"
