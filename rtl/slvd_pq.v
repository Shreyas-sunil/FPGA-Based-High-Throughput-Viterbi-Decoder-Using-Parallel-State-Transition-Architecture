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
  wire [DEPTH-1:0] gtp;  // gt of the previous position (0 at the head)
  genvar i;
  generate
    for (i = 0; i < DEPTH; i = i + 1) begin : g_cmp
      assign gt[i] = ~vld[i] | (ins_cost < cost[i]);
    end
  endgenerate

  generate
    if (DEPTH > 1) begin : g_gtp
      assign gtp = {gt[DEPTH-2:0], 1'b0};
    end else begin : g_gtp1
      assign gtp = 1'b0;
    end
  endgenerate

  assign head_valid = vld[0];
  assign head_cost  = cost[0];
  assign head_pay   = pay[0];

  // Per-position update. Insert: positions before the new entry hold, the
  // insertion point takes the new entry, later positions shift down by one.
  // Pop: every position takes its successor.
  generate
    for (i = 0; i < DEPTH; i = i + 1) begin : g_pos
      wire [CW-1:0] prev_cost;
      wire [PW-1:0] prev_pay;
      wire          prev_vld;
      wire [CW-1:0] next_cost;
      wire [PW-1:0] next_pay;
      wire          next_vld;
      if (i > 0) begin : g_prev
        assign prev_cost = cost[i-1];
        assign prev_pay  = pay[i-1];
        assign prev_vld  = vld[i-1];
      end else begin : g_head
        assign prev_cost = {CW{1'b0}};
        assign prev_pay  = {PW{1'b0}};
        assign prev_vld  = 1'b0;
      end
      if (i < DEPTH - 1) begin : g_next
        assign next_cost = cost[i+1];
        assign next_pay  = pay[i+1];
        assign next_vld  = vld[i+1];
      end else begin : g_tail
        assign next_cost = cost[i];
        assign next_pay  = pay[i];
        assign next_vld  = 1'b0;
      end
      always @(posedge clk) begin
        if (clr) begin
          vld[i] <= 1'b0;
        end else if (ins) begin
          if (gt[i]) begin
            if (gtp[i]) begin
              cost[i] <= prev_cost;
              pay[i]  <= prev_pay;
              vld[i]  <= prev_vld;
            end else begin
              cost[i] <= ins_cost;
              pay[i]  <= ins_pay;
              vld[i]  <= 1'b1;
            end
          end
        end else if (pop) begin
          cost[i] <= next_cost;
          pay[i]  <= next_pay;
          vld[i]  <= next_vld;
        end
      end
    end
  endgenerate
endmodule
