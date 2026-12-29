// Self-checking testbench of the AXI4-Stream wrapper. Drives golden-model vectors
// with a protocol-conforming master (valid and data hold until ready), applies
// output back-pressure, and checks the output word layout, tlast and that the
// output is stable while it is stalled.
`timescale 1ns/1ps
module tb_slvd_axis;
  `include "params.vh"
  localparam NR = P_N / 2;
  localparam K  = P_N - P_CRCW;
  localparam EW = K + 25;   // {cycles[15:0], erasure, rank[7:0], data[K-1:0]}
  localparam OW = 128;

  reg aclk = 0, aresetn = 0;
  always #5 aclk = ~aclk;

  reg  [4*P_SW-1:0] sym_mem [0:NFRAMES*NR-1];
  reg  [EW-1:0]     exp_mem [0:NFRAMES-1];

  reg  [15:0]   s_tdata = 0;
  reg           s_tvalid = 0, s_tlast = 0;
  wire          s_tready;
  wire [OW-1:0] m_tdata;
  wire          m_tvalid, m_tlast;
  reg           m_tready = 0;

  slvd_axis #(.N(P_N), .CRCW(P_CRCW), .CRC_POLY(P_CRC_POLY), .IW(P_IW),
              .LMAX(P_LMAX), .SW(P_SW), .ET(P_ET), .OW(OW)) dut (
    .aclk(aclk), .aresetn(aresetn),
    .s_axis_tdata(s_tdata), .s_axis_tvalid(s_tvalid), .s_axis_tready(s_tready), .s_axis_tlast(s_tlast),
    .m_axis_tdata(m_tdata), .m_axis_tvalid(m_tvalid), .m_axis_tready(m_tready), .m_axis_tlast(m_tlast));

  integer seed = 11;
  integer sidx = 0, fout = 0, errors = 0;
  initial begin
    $readmemh("sym.mem", sym_mem);
    $readmemh("exp.mem", exp_mem);
    repeat (4) @(posedge aclk);
    aresetn <= 1'b1;
  end

  // master: a new beat is offered only when the previous one was accepted
  always @(posedge aclk) if (aresetn) begin
    if (!s_tvalid || s_tready) begin
      if (sidx < NFRAMES * NR && ($random(seed) & 3) != 0) begin
        s_tvalid <= 1'b1;
        s_tdata  <= sym_mem[sidx];
        s_tlast  <= (sidx % NR == NR - 1);
        sidx = sidx + 1;
      end else s_tvalid <= 1'b0;
    end
    m_tready <= (($random(seed) & 3) == 0);
  end

  // slave: layout, tlast and stability while stalled
  wire [EW-1:0] ex  = exp_mem[fout];
  wire [OW-1:0] exw = {ex[EW-1 -: 16], ex[K+8], ex[K+6 -: 7], ex[K-1:0]};
  reg           stall = 0;
  reg  [OW-1:0] held;
  always @(posedge aclk) if (aresetn) begin
    if (stall && (!m_tvalid || m_tdata !== held)) begin
      errors = errors + 1; $display("STABILITY ERROR frame %0d", fout);
    end
    stall <= m_tvalid && !m_tready;
    held  <= m_tdata;
    if (m_tvalid && m_tready) begin
      if (m_tdata !== exw || m_tlast !== 1'b1) begin
        errors = errors + 1;
        $display("MISMATCH frame %0d: got %h last=%b exp %h", fout, m_tdata, m_tlast, exw);
      end
      if (fout == NFRAMES - 1) begin
        $display("axis frames=%0d mismatches=%0d", NFRAMES, errors);
        if (errors == 0) $display("TEST PASSED"); else $display("TEST FAILED");
        $finish;
      end
      fout <= fout + 1;
    end
  end

  initial begin
    #(200000000);
    $display("TIMEOUT fout=%0d", fout);
    $display("TEST FAILED");
    $finish;
  end
endmodule
