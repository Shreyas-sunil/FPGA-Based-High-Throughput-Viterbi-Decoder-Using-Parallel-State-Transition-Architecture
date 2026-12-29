// AXI4-Stream wrapper of slvd_core for Zynq-7000 integration (AXI DMA or
// AXI4-Stream FIFO on the PL side of a Zynq-7020).
//   s_axis: one beat per radix-4 stage, tdata[4*SW-1:0] = 4 soft symbols
//           (first symbol in the MSBs); NR = N/2 beats per frame. tlast is
//           accepted and ignored (framing is by count).
//   m_axis: one beat per frame,
//           tdata = {pad, out_cycles[15:0], erasure, rank[6:0], data[K-1:0]},
//           data bit i = decoded information bit u_i; tlast = 1.
//           The default width is 128 bits because AXI DMA accepts only stream
//           widths of 8, 16, 32, 64, 128, 256, 512 or 1024 bits. OW must be one
//           of these and at least K + 24.
// The X_INTERFACE attributes let Vivado IP Integrator bind clock and reset when
// this file is packaged as IP or added to a block design as an RTL module.
`timescale 1ns/1ps
module slvd_axis #(
  parameter N        = 72,
  parameter CRCW     = 8,
  parameter [CRCW:0] CRC_POLY = 9'h145,
  parameter IW       = 2,
  parameter LMAX     = 16,
  parameter SW       = 3,
  parameter ET       = 63,
  parameter OW       = 128
)(
  (* X_INTERFACE_INFO = "xilinx.com:signal:clock:1.0 aclk CLK" *)
  (* X_INTERFACE_PARAMETER = "ASSOCIATED_BUSIF s_axis:m_axis, ASSOCIATED_RESET aresetn" *)
  input  wire          aclk,
  (* X_INTERFACE_INFO = "xilinx.com:signal:reset:1.0 aresetn RST" *)
  (* X_INTERFACE_PARAMETER = "POLARITY ACTIVE_LOW" *)
  input  wire          aresetn,
  input  wire [15:0]   s_axis_tdata,
  input  wire          s_axis_tvalid,
  output wire          s_axis_tready,
  input  wire          s_axis_tlast,
  output wire [OW-1:0] m_axis_tdata,
  output wire          m_axis_tvalid,
  input  wire          m_axis_tready,
  output wire          m_axis_tlast
);
  localparam K = N - CRCW;
  generate
    if (OW < K + 24)        begin : g_chk_ow  slvd_ERROR_OW_must_be_at_least_K_plus_24 u_err (); end
    if (LMAX > 127)         begin : g_chk_l   slvd_ERROR_axis_LMAX_must_be_at_most_127 u_err (); end
    if (SW > 4)             begin : g_chk_sw  slvd_ERROR_axis_SW_must_be_at_most_4 u_err (); end
  endgenerate

  wire [K-1:0] data;
  wire         erasure;
  wire [7:0]   rank;
  wire [15:0]  cycles;

  slvd_core #(.N(N), .CRCW(CRCW), .CRC_POLY(CRC_POLY), .IW(IW), .LMAX(LMAX), .SW(SW), .ET(ET)) u_core (
    .clk(aclk), .rst(~aresetn),
    .in_valid(s_axis_tvalid), .in_ready(s_axis_tready), .in_sym(s_axis_tdata[4*SW-1:0]),
    .out_valid(m_axis_tvalid), .out_ready(m_axis_tready),
    .out_data(data), .out_erasure(erasure), .out_rank(rank), .out_cycles(cycles));

  wire [K+23:0] word = {cycles, erasure, rank[6:0], data};
  assign m_axis_tdata = word;                // zero-extended to OW bits
  assign m_axis_tlast = 1'b1;

  wire unused = s_axis_tlast;
endmodule
