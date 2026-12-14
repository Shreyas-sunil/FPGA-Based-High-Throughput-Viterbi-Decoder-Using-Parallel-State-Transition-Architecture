// Self-checking testbench: drives golden-model vectors through slvd_core with
// random input gaps and output back-pressure, compares every output frame
// bit for bit (data, erasure, rank) and checks out_cycles against the cycle
// model of the golden model, and reports list-rank and latency statistics.
`timescale 1ns/1ps
module tb_slvd_core;
  `include "params.vh"
  localparam NR = P_N / 2;
  localparam K  = P_N - P_CRCW;
  localparam SW = P_SW;
  localparam EW = K + 25;   // {cycles[15:0], erasure, rank[7:0], data[K-1:0]}

  reg clk = 0, rst = 1;
  always #5 clk = ~clk;

  reg  [4*SW-1:0] sym_mem [0:NFRAMES*NR-1];
  reg  [EW-1:0]   exp_mem [0:NFRAMES-1];

  reg              in_valid;
  wire             in_ready;
  reg  [4*SW-1:0]  in_sym;
  wire             out_valid;
  reg              out_ready;
  wire [K-1:0]     out_data;
  wire             out_erasure;
  wire [7:0]       out_rank;
  wire [15:0]      out_cycles;

  slvd_core #(.N(P_N), .CRCW(P_CRCW), .CRC_POLY(P_CRC_POLY), .IW(P_IW),
              .LMAX(P_LMAX), .SW(P_SW), .DW(P_DW), .CW(P_CW), .ET(P_ET)) dut (
    .clk(clk), .rst(rst), .in_valid(in_valid), .in_ready(in_ready), .in_sym(in_sym),
    .out_valid(out_valid), .out_ready(out_ready), .out_data(out_data),
    .out_erasure(out_erasure), .out_rank(out_rank), .out_cycles(out_cycles));

  integer seed = 7;
  integer fin = 0, fout = 0, sidx = 0, errors = 0;
  integer rank_hist [0:255];
  integer erasures = 0, cyc_sum = 0, cyc_max = 0, i;

  initial begin
    $readmemh("sym.hex", sym_mem);
    $readmemh("exp.hex", exp_mem);
    for (i = 0; i < 256; i = i + 1) rank_hist[i] = 0;
    in_valid = 0; out_ready = 0; in_sym = 0;
    repeat (4) @(posedge clk);
    rst <= 0;
  end

  // driver with random gaps
  always @(posedge clk) if (!rst) begin
    if (in_valid && in_ready) begin
      sidx = sidx + 1;
      if (sidx % NR == 0) fin = fin + 1;
    end
    if (sidx < NFRAMES * NR && ($random(seed) & 3) != 0) begin
      in_valid <= 1'b1; in_sym <= sym_mem[sidx];
    end else in_valid <= 1'b0;
    out_ready <= (($random(seed) & 3) != 0);
  end

  // checker
  always @(posedge clk) if (!rst && out_valid && out_ready) begin
    if ({out_cycles, out_erasure, out_rank, out_data} !== exp_mem[fout]) begin
      errors = errors + 1;
      $display("MISMATCH frame %0d: got cyc=%0d er=%0d rank=%0d data=%h  exp cyc=%0d er=%0d rank=%0d data=%h",
               fout, out_cycles, out_erasure, out_rank, out_data,
               exp_mem[fout][EW-1 -: 16], exp_mem[fout][K+8], exp_mem[fout][K+7 -: 8], exp_mem[fout][K-1:0]);
    end
    if (out_erasure) erasures = erasures + 1; else rank_hist[out_rank] = rank_hist[out_rank] + 1;
    cyc_sum = cyc_sum + out_cycles;
    if (out_cycles > cyc_max) cyc_max = out_cycles;
    fout = fout + 1;
    if (fout == NFRAMES) begin
      $display("frames=%0d mismatches=%0d erasures=%0d mean_cycles=%0d max_cycles=%0d",
               NFRAMES, errors, erasures, cyc_sum / NFRAMES, cyc_max);
      for (i = 1; i <= P_LMAX; i = i + 1)
        if (rank_hist[i] != 0) $display("  rank %0d: %0d", i, rank_hist[i]);
      if (errors == 0) $display("TEST PASSED"); else $display("TEST FAILED");
      $finish;
    end
  end

  initial begin
    #(200000000);
    $display("TIMEOUT fout=%0d", fout);
    $display("TEST FAILED");
    $finish;
  end
endmodule
