// Radix-4 branch-metric unit: the 16 possible 4-bit coded patterns of one
// radix-4 stage are scored once and shared by all 64 ACS units.
// sym[4*SW-1 -: SW] is the first symbol c1(u0); sym[SW-1:0] is the last, c2(u1).
// Pattern bit 3 corresponds to the first symbol. Metric = distance (lower is better).
`timescale 1ns/1ps
module slvd_bm4 #(
  parameter SW  = 3,
  parameter BMW = SW + 2
)(
  input  wire [4*SW-1:0]  sym,
  output wire [16*BMW-1:0] bm
);
  localparam [SW-1:0] SMAX = {SW{1'b1}};
  wire [SW-1:0] r0 = sym[4*SW-1 -: SW];
  wire [SW-1:0] r1 = sym[3*SW-1 -: SW];
  wire [SW-1:0] r2 = sym[2*SW-1 -: SW];
  wire [SW-1:0] r3 = sym[SW-1:0];
  genvar p;
  generate
    for (p = 0; p < 16; p = p + 1) begin : g_pat
      wire [SW-1:0] m0 = ((p >> 3) & 1) ? (SMAX - r0) : r0;
      wire [SW-1:0] m1 = ((p >> 2) & 1) ? (SMAX - r1) : r1;
      wire [SW-1:0] m2 = ((p >> 1) & 1) ? (SMAX - r2) : r2;
      wire [SW-1:0] m3 = ( p       & 1) ? (SMAX - r3) : r3;
      assign bm[p*BMW +: BMW] = {2'b00, m0} + {2'b00, m1} + {2'b00, m2} + {2'b00, m3};
    end
  endgenerate
endmodule
