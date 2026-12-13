// Bounded sorted candidate queue (systolic insertion sort).
// * One insertion per cycle; entries kept in ascending cost order.
// * Ties: a new entry is placed after existing entries of equal cost (stable).
// * When full, the largest entry (or the new one) is dropped: only the DEPTH
//   best candidates can ever be emitted by a list decoder with cap DEPTH.
// * Pop removes the head (smallest cost) in one cycle.
`timescale 1ns/1ps
module slvd_pq #(
  parameter DEPTH = 16,
  parameter CW    = 12,
  parameter PW    = 16
)(
  input  wire          clk,
  input  wire          clr,
  input  wire          ins,
  input  wire [CW-1:0] ins_cost,
  input  wire [PW-1:0] ins_pay,
  input  wire          pop,
  output wire          head_valid,
  output wire [CW-1:0] head_cost,
  output wire [PW-1:0] head_pay
);
  reg [CW-1:0] cost [0:DEPTH-1];
  reg [PW-1:0] pay  [0:DEPTH-1];
  reg [DEPTH-1:0] vld;

  wire [DEPTH-1:0] gt;   // new entry belongs at or before position i
  genvar i;
  generate
    for (i = 0; i < DEPTH; i = i + 1) begin : g_cmp
      assign gt[i] = ~vld[i] | (ins_cost < cost[i]);
    end
  endgenerate

  assign head_valid = vld[0];
  assign head_cost  = cost[0];
  assign head_pay   = pay[0];

  integer k;
  always @(posedge clk) begin
    if (clr) begin
      vld <= {DEPTH{1'b0}};
    end else if (ins) begin
      for (k = 0; k < DEPTH; k = k + 1) begin
        if (gt[k]) begin
          if (k > 0 && gt[k-1]) begin
            cost[k] <= cost[k-1];
            pay[k]  <= pay[k-1];
            vld[k]  <= vld[k-1];
          end else begin
            cost[k] <= ins_cost;
            pay[k]  <= ins_pay;
            vld[k]  <= 1'b1;
          end
        end
      end
    end else if (pop) begin
      for (k = 0; k < DEPTH - 1; k = k + 1) begin
        cost[k] <= cost[k+1];
        pay[k]  <= pay[k+1];
        vld[k]  <= vld[k+1];
      end
      vld[DEPTH-1] <= 1'b0;
    end
  end
endmodule
