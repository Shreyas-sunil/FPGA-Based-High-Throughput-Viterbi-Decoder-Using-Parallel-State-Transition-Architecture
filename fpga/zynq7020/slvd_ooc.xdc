# Out-of-context timing constraint for slvd_axis on Zynq-7020.
# 100 MHz starting target (FCLK_CLK0 default on PYNQ-Z2 / ZedBoard designs).
create_clock -name aclk -period 10.000 [get_ports aclk]
