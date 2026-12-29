# Out-of-context constraints for slvd_axis on Zynq-7020 (used only when the block
# is synthesized and implemented on its own, never in a block design).
# 100 MHz starting target (FCLK_CLK0 default on PYNQ-Z2 / ZedBoard designs).
# synth_ooc.tcl rewrites the -period value when another period is requested.
create_clock -name aclk -period 10.000 [get_ports aclk]

# Assume the clock comes from a global buffer, so clock skew is estimated.
set_property HD.CLK_SRC BUFGCTRL_X0Y0 [get_ports aclk]

# Boundary budget: 2 ns of the period belong to the logic outside this block.
# Hold at the boundary is checked in the full design, not here.
set_input_delay  -clock aclk 2.000 [get_ports {aresetn s_axis_tdata[*] s_axis_tvalid s_axis_tlast m_axis_tready}]
set_output_delay -clock aclk 2.000 [get_ports {s_axis_tready m_axis_tdata[*] m_axis_tvalid m_axis_tlast}]
set_false_path -hold -from [get_ports {aresetn s_axis_tdata[*] s_axis_tvalid s_axis_tlast m_axis_tready}]
set_false_path -hold -to   [get_ports {s_axis_tready m_axis_tdata[*] m_axis_tvalid m_axis_tlast}]
