// PST-SLVD core: parallel-state-transition serial list Viterbi decoder for
// CRC-aided tail-biting convolutional codes (rate 1/2, K=7, G=171/133 octal).
//
// Datapath
//   1. Input buffer (NR radix-4 stages x 4 soft symbols).
//   2. Forward pass: 64 radix-4 ACS units update every state each cycle
//      (one radix-4 stage = two trellis steps per clock). IW wrap-around
//      iterations; path metrics are modulo PMW bits.
//      Branch metrics are looked up one stage ahead and registered (bm_r), so
//      the ACS loop is adder + compare + select only.
//   3. Delta stage (pipelined one cycle behind the ACS): per node, survivor
//      decision (2 b) and 4 candidate-minus-survivor deltas (DW b, saturating)
//      are written as one row per radix-4 stage into a block RAM.
//   4. Min-metric tree (log2(64)=6 cycles) selects the best end state.
//   5. Serial list engine: traceback (1 cycle/stage), combinational
//      tail-biting + CRC syndrome check, lazy child expansion into a bounded
//      sorted queue (slvd_pq), pop of the next-best candidate. Detours whose
//      stored delta exceeds ET are not inserted (edge-reduced sectionalized
//      trellis, Pi and Zhao, IEEE TBC 2025; radix-4 = section length 2).
//      Expansion is prefetched, without extra cycles, in three registered
//      steps: block RAM output -> 64:1 mux -> ex_sl; delta + parent cost ->
//      pq_ins_*; pq_ins_* -> queue compare and shift.
// All dynamic selections index unpacked arrays (plain 64:1 / 37:1 muxes); no
// variable part-select with a non-power-of-two stride reaches synthesis.
// The bit-true reference is model/slvd_golden.py.
`timescale 1ns/1ps
module slvd_core #(
  parameter N        = 72,        // tail-biting block length (data + CRC)
  parameter CRCW     = 8,
  parameter [CRCW:0] CRC_POLY = 9'h145,  // DSO CRC-8, nu=6 TBCC, k=64 (Yang et al. 2022)
  parameter IW       = 2,         // wrap-around forward iterations
  parameter LMAX     = 16,        // list cap (<= 128)
  parameter SW       = 3,         // soft symbol width
  parameter PMW      = 10,        // modulo path-metric width
  parameter DW       = 6,         // stored delta width
  parameter CW       = 12,        // list path-cost width
  parameter ET       = (1 << DW) - 1  // edge-reduction threshold: insert a detour
                                      // only if its delta <= ET (default: off)
)(
  input  wire              clk,
  input  wire              rst,
  // input: one radix-4 stage (4 soft symbols) per beat, NR beats per frame
  input  wire              in_valid,
  output wire              in_ready,
  input  wire [4*SW-1:0]   in_sym,
  // output: one decoded frame
  output reg               out_valid,
  input  wire              out_ready,
  output reg  [N-CRCW-1:0] out_data,     // out_data[i] = u_i
  output reg               out_erasure,
  output reg  [7:0]        out_rank,     // 1-based list rank, 0 on erasure
  output reg  [15:0]       out_cycles    // decode cycles (fwd + list)
);
  // ------------------------------------------------------------ constants
  localparam NS   = 64;
  localparam NR   = N / 2;
  localparam K    = N - CRCW;
  localparam BMW  = SW + 2;
  localparam SLW  = 2 + 4 * DW;           // per-state row slice
  localparam RW   = NS * SLW;             // row width
  localparam TW   = $clog2(NR + 1);
  localparam AW   = (NR > 1) ? $clog2(NR) : 1;
  localparam LW   = (LMAX > 1) ? $clog2(LMAX) : 1;
  localparam PW   = 1 + LW + TW + 6 + 2;  // queue payload
  localparam SVW  = (NR + 1) * 6;         // path state vector
  localparam [DW-1:0] DMAX = {DW{1'b1}};
  localparam [CW-1:0] CMAX = {CW{1'b1}};

  function integer parity7(input integer v);
    integer b; begin parity7 = 0; for (b = 0; b < 7; b = b + 1) parity7 = parity7 ^ ((v >> b) & 1); end
  endfunction
  // expected 4-bit coded pattern for radix-4 branch pred(s2,x) -> s2
  function integer r4pat(input integer s2, input integer x);
    integer sp, u0, u1, r, s1, p;
    begin
      sp = ((s2 << 2) & 63) | x;
      u0 = (s2 >> 4) & 1;
      u1 = (s2 >> 5) & 1;
      r  = (u0 << 6) | sp;
      p  = (parity7(r & 8'o171) << 3) | (parity7(r & 8'o133) << 2);
      s1 = (u0 << 5) | (sp >> 1);
      r  = (u1 << 6) | s1;
      r4pat = p | (parity7(r & 8'o171) << 1) | parity7(r & 8'o133);
    end
  endfunction
  // column i of the CRC check: x^(N-1-i) mod g(x)
  function [N*CRCW-1:0] crc_cols(input integer dummy);
    integer i, e;
    reg [CRCW:0] r;
    begin
      crc_cols = 0;
      for (i = 0; i < N; i = i + 1) begin
        r = 1;
        for (e = 0; e < N - 1 - i; e = e + 1) begin
          r = r << 1;
          if (r[CRCW]) r = r ^ CRC_POLY;
        end
        crc_cols[i*CRCW +: CRCW] = r[CRCW-1:0];
      end
    end
  endfunction
  localparam [N*CRCW-1:0] CRC_COL = crc_cols(0);

  function [5:0] pred(input [5:0] s, input [1:0] x);
    pred = {s[3:0], x};
  endfunction
  function mlt(input [PMW-1:0] a, input [PMW-1:0] b);   // modulo a < b
    reg [PMW-1:0] d; begin d = a - b; mlt = d[PMW-1]; end
  endfunction

  // ------------------------------------------------------------ parameter checks
  // An illegal combination stops elaboration on a missing module whose name
  // states the violated rule.
  generate
    if (N < 4 || (N % 2) != 0)      begin : g_chk_n   slvd_ERROR_N_must_be_even_and_at_least_4 u_err (); end
    if (LMAX < 1 || LMAX > 128)     begin : g_chk_l   slvd_ERROR_LMAX_must_be_1_to_128 u_err (); end
    if (IW < 1 || IW > 255)         begin : g_chk_iw  slvd_ERROR_IW_must_be_1_to_255 u_err (); end
    if (CW < PMW || PMW <= DW)      begin : g_chk_w   slvd_ERROR_need_DW_lt_PMW_le_CW u_err (); end
  endgenerate

  // ------------------------------------------------------------ FSM
  localparam ST_LOAD = 4'd0, ST_FWD = 4'd1, ST_FLUSH = 4'd2, ST_MIN = 4'd3,
             ST_TBP  = 4'd4, ST_TB  = 4'd5, ST_CHK   = 4'd6, ST_EXPE = 4'd7,
             ST_EXPP = 4'd8, ST_EXP = 4'd9, ST_POP   = 4'd10, ST_OUT = 4'd11,
             ST_ROOT = 4'd12;
  reg [3:0] st;
  genvar gs, gx;

  // ------------------------------------------------------------ input buffer
  (* ram_style = "distributed" *) reg [4*SW-1:0] ibuf [0:NR-1];
  reg [AW-1:0]   ld_cnt;
  assign in_ready = (st == ST_LOAD);
  always @(posedge clk)
    if (in_valid && in_ready) ibuf[ld_cnt] <= in_sym;

  // ------------------------------------------------------------ forward pass
  reg  [TW-1:0]      fj;           // current radix-4 stage 1..NR
  reg  [7:0]         it;
  reg  [NS*PMW-1:0]  pm_f;
  wire [NS*4*PMW-1:0] cand_f;
  wire [NS*PMW-1:0]  pm_nx_f;
  wire [NS*2-1:0]    win_f;

  // Branch metrics of the stage processed in the next cycle. bm_a is 0 while
  // loading (stage 1 arrives first) and runs one stage ahead of fj after that.
  reg  [AW-1:0]      bm_a;
  wire [16*BMW-1:0]  bm_nx;
  reg  [16*BMW-1:0]  bmv;
  slvd_bm4 #(.SW(SW), .BMW(BMW)) u_bm4 (.sym(ibuf[bm_a]), .bm(bm_nx));
  always @(posedge clk) begin
    bmv <= bm_nx;
    if (st == ST_LOAD)     bm_a <= (in_valid && ld_cnt == NR - 1) ? 1 : 0;
    else if (st == ST_FWD) bm_a <= (bm_a == NR - 1) ? 0 : bm_a + 1'b1;
    else                   bm_a <= 0;
  end

  generate
    for (gs = 0; gs < NS; gs = gs + 1) begin : g_acs
      for (gx = 0; gx < 4; gx = gx + 1) begin : g_br
        localparam integer PR = ((gs << 2) & 63) | gx;
        localparam integer PI = r4pat(gs, gx);
        assign cand_f[(gs*4+gx)*PMW +: PMW] =
          pm_f[PR*PMW +: PMW] + {{(PMW-BMW){1'b0}}, bmv[PI*BMW +: BMW]};
      end
      wire [PMW-1:0] c0 = cand_f[(gs*4+0)*PMW +: PMW];
      wire [PMW-1:0] c1 = cand_f[(gs*4+1)*PMW +: PMW];
      wire [PMW-1:0] c2 = cand_f[(gs*4+2)*PMW +: PMW];
      wire [PMW-1:0] c3 = cand_f[(gs*4+3)*PMW +: PMW];
      // all-pairs comparison; ties resolved to the lowest index
      wire l10 = mlt(c1, c0), l20 = mlt(c2, c0), l30 = mlt(c3, c0);
      wire l21 = mlt(c2, c1), l31 = mlt(c3, c1), l32 = mlt(c3, c2);
      wire w3 = l30 & l31 & l32;
      wire w2 = l20 & l21 & ~l32;
      wire w1 = l10 & ~l21 & ~l31;
      wire [1:0] win = w3 ? 2'd3 : w2 ? 2'd2 : w1 ? 2'd1 : 2'd0;
      assign win_f[gs*2 +: 2] = win;
      assign pm_nx_f[gs*PMW +: PMW] = w3 ? c3 : w2 ? c2 : w1 ? c1 : c0;
    end
  endgenerate

  // ------------------------------------------------------------ delta stage
  reg                 p_v;
  reg  [AW-1:0]       p_row;
  reg  [NS*4*PMW-1:0] cand_r;
  reg  [NS*2-1:0]     win_r;
  wire [RW-1:0]       drow;
  generate
    for (gs = 0; gs < NS; gs = gs + 1) begin : g_dlt
      wire [1:0]     w  = win_r[gs*2 +: 2];
      wire [PMW-1:0] r0 = cand_r[(gs*4+0)*PMW +: PMW];
      wire [PMW-1:0] r1 = cand_r[(gs*4+1)*PMW +: PMW];
      wire [PMW-1:0] r2 = cand_r[(gs*4+2)*PMW +: PMW];
      wire [PMW-1:0] r3 = cand_r[(gs*4+3)*PMW +: PMW];
      wire [PMW-1:0] cw = w[1] ? (w[0] ? r3 : r2) : (w[0] ? r1 : r0);
      assign drow[gs*SLW +: 2] = w;
      for (gx = 0; gx < 4; gx = gx + 1) begin : g_d
        wire [PMW-1:0] df = cand_r[(gs*4+gx)*PMW +: PMW] - cw;
        assign drow[gs*SLW + 2 + gx*DW +: DW] = (df > DMAX) ? DMAX : df[DW-1:0];
      end
    end
  endgenerate

  always @(posedge clk) begin
    p_v    <= (st == ST_FWD);
    p_row  <= fj - 1'b1;
    cand_r <= cand_f;
    win_r  <= win_f;
  end

  // decision/delta memory: one row per radix-4 stage (BRAM, simple dual port)
  // The read port is enabled only during the list search, so it never collides
  // with a write and does not toggle during the forward pass.
  (* ram_style = "block" *) reg [RW-1:0] dmem [0:NR-1];
  reg  [RW-1:0] rrow;
  reg  [AW-1:0] raddr;
  wire          dm_re = (st == ST_TBP) || (st == ST_TB)  || (st == ST_CHK) ||
                        (st == ST_EXPE) || (st == ST_EXPP) || (st == ST_EXP);
  always @(posedge clk)
    if (p_v) dmem[p_row] <= drow;
  always @(posedge clk)
    if (dm_re) rrow <= dmem[raddr];

  // ------------------------------------------------------------ min tree
  reg [NS*PMW-1:0] red_v;
  reg [NS*6-1:0]   red_i;
  reg [2:0]        mcnt;
  reg [5:0]        best;
  reg [PMW-1:0]    pmin;

  // ------------------------------------------------------------ list engine
  reg  [SVW-1:0]  S;                 // working path states S[0..NR]
  (* ram_style = "distributed" *)
  reg  [SVW-1:0]  paths [0:LMAX-1];  // states of emitted paths
  reg  [7:0]      l;                 // current path index
  reg  [TW-1:0]   jt;                // traceback/expansion top stage
  reg  [TW-1:0]   tb_j;
  reg  [TW-1:0]   ex_j;
  reg  [1:0]      ex_x;
  reg  [5:0]      es;
  reg  [CW-1:0]   cur_cost;

  reg  [5:0]      tb_s;              // S[tb_j]
  reg  [5:0]      ex_s;              // state whose slice is fetched next
  reg  [SLW-1:0]  ex_sl;             // slice the next detour is taken from
  reg  [PMW-1:0]  es_pm;             // end metric of the next end state

  // read address (combinational, registered inside the BRAM)
  //   TBP: row of stage jt; TB: row of the next lower stage, and in the last
  //   cycle the row of stage jt again (first stage to expand);
  //   EXP: row of the stage after the current one.
  always @* begin
    case (st)
      ST_TB:   raddr = (tb_j > 1) ? tb_j - 2'd2 : jt - 1'b1;
      ST_EXP:  raddr = (ex_j > 1) ? ex_j - 2'd2 : {AW{1'b0}};
      default: raddr = (jt   > 0) ? jt   - 1'b1 : {AW{1'b0}};
    endcase
  end

  // array views of the packed vectors
  wire [5:0]     S_a   [0:NR];
  wire [SLW-1:0] row_a [0:NS-1];
  wire [1:0]     dec_a [0:NS-1];
  wire [PMW-1:0] pm_a  [0:NS-1];
  generate
    for (gs = 0; gs <= NR; gs = gs + 1) begin : g_sa
      assign S_a[gs] = S[gs*6 +: 6];
    end
    for (gs = 0; gs < NS; gs = gs + 1) begin : g_ra
      assign row_a[gs] = rrow[gs*SLW +: SLW];
      assign dec_a[gs] = rrow[gs*SLW +: 2];
      assign pm_a[gs]  = pm_f[gs*PMW +: PMW];
    end
  endgenerate

  // traceback decision
  wire [1:0]     tb_d  = dec_a[tb_s];
  wire [5:0]     tb_ps = pred(tb_s, tb_d);

  // Candidate inserted in the next cycle (nx_*): end state nx_es during
  // CHK/EXPE, detour (nx_j, nx_x) during EXPP/EXP.
  wire           nx_end = (st == ST_CHK) || (st == ST_EXPE);
  wire [5:0]     nx_es  = (st == ST_EXPE) ? es + 1'b1 : 6'd0;
  wire           ex_wrap = (ex_x == 2'd3);
  wire [1:0]     nx_x   = (st == ST_EXP) ? ex_x + 1'b1 : 2'd0;
  wire [TW-1:0]  nx_j   = (st == ST_EXP) ? (ex_wrap ? ex_j - 1'b1 : ex_j) : jt;
  wire           nx_ev  = ((st == ST_CHK) && (l == 0)) || ((st == ST_EXPE) && (es != 6'd63));
  wire           nx_dv  = ((st == ST_EXPP) && (jt != 0)) ||
                          ((st == ST_EXP) && !(ex_wrap && ex_j == 1));

  wire [1:0]     ex_d  = ex_sl[1:0];
  wire [DW-1:0]  ex_dl = nx_x[1] ? (nx_x[0] ? ex_sl[2+3*DW +: DW] : ex_sl[2+2*DW +: DW])
                                 : (nx_x[0] ? ex_sl[2+1*DW +: DW] : ex_sl[2+0*DW +: DW]);
  wire [CW:0]    ex_sum = {1'b0, cur_cost} + {{(CW+1-DW){1'b0}}, ex_dl};
  wire [CW-1:0]  ex_cost = ex_sum[CW] ? CMAX : ex_sum[CW-1:0];
  wire [PMW-1:0] es_df   = es_pm - pmin;
  wire [CW-1:0]  es_cost = es_df;            // zero-extended

  // prefetch registers of the list engine
  wire [5:0]     es_ra = (st == ST_EXPE) ? es + 2'd2 : (st == ST_CHK) ? 6'd1 : 6'd0;
  always @(posedge clk) begin
    es_pm <= pm_a[es_ra];
    if (st == ST_TBP)                      ex_s <= S_a[jt];
    else if (st == ST_EXP && ex_x == 2'd0) ex_s <= S_a[ex_j - 1'b1];
    if (st == ST_CHK || (st == ST_EXP && ex_x == 2'd2)) ex_sl <= row_a[ex_s];
  end

  // tail-biting and CRC check of the working path
  function [CRCW-1:0] syndrome(input [N-1:0] u);
    integer q;
    begin
      syndrome = {CRCW{1'b0}};
      for (q = 0; q < N; q = q + 1)
        if (u[q]) syndrome = syndrome ^ CRC_COL[q*CRCW +: CRCW];
    end
  endfunction
  wire [N-1:0] ubits;
  generate
    for (gs = 1; gs <= NR; gs = gs + 1) begin : g_bits
      assign ubits[2*gs-2] = S[gs*6 + 4];
      assign ubits[2*gs-1] = S[gs*6 + 5];
    end
  endgenerate
  wire [CRCW-1:0] synd = syndrome(ubits);
  wire tb_ok  = (S[5:0] == S[NR*6 +: 6]);
  wire crc_ok = (synd == {CRCW{1'b0}});

  // queue
  wire          pq_clr = rst | (st == ST_LOAD);
  // edge-reduction gate; ET >= 2^DW-1 means no pruning (no comparator)
  wire          et_pass;
  generate
    if (ET >= (1 << DW) - 1) begin : g_et_off
      assign et_pass = 1'b1;
    end else begin : g_et_on
      localparam [DW-1:0] ETV = ET;
      assign et_pass = (ex_dl <= ETV);
    end
  endgenerate
  wire [LW-1:0] l_lw = l[LW-1:0];
  // Registered insert port. An insert prepared in a CHK cycle that ends the
  // frame is harmless: the queue is cleared during ST_LOAD.
  reg           pq_ins;
  reg  [CW-1:0] pq_ins_cost;
  reg  [PW-1:0] pq_ins_pay;
  always @(posedge clk) begin
    pq_ins      <= ~rst & ((nx_ev && (nx_es != best)) ||
                           (nx_dv && (nx_x != ex_d) && et_pass));
    pq_ins_cost <= nx_end ? es_cost : ex_cost;
    pq_ins_pay  <= nx_end ? {1'b1, {LW{1'b0}}, {TW{1'b0}}, nx_es, 2'b00}
                          : {1'b0, l_lw, nx_j, 6'd0, nx_x};
  end
  wire          pq_hv;
  wire [CW-1:0] pq_hc;
  wire [PW-1:0] pq_hp;
  wire          pq_pop = (st == ST_POP) && pq_hv;

  slvd_pq #(.DEPTH(LMAX), .CW(CW), .PW(PW)) u_pq (
    .clk(clk), .clr(pq_clr), .ins(pq_ins), .ins_cost(pq_ins_cost), .ins_pay(pq_ins_pay),
    .pop(pq_pop), .head_valid(pq_hv), .head_cost(pq_hc), .head_pay(pq_hp));

  // decode head payload
  wire          hp_end = pq_hp[PW-1];
  wire [LW-1:0] hp_par = pq_hp[PW-2 -: LW];
  wire [TW-1:0] hp_t   = pq_hp[8 +: TW];
  wire [5:0]    hp_s   = pq_hp[7:2];
  wire [1:0]    hp_x   = pq_hp[1:0];
  // parent path with the state before stage hp_t replaced by the detour state
  wire [SVW-1:0] par_S = paths[hp_par];
  wire [SVW-1:0] det_S;
  generate
    for (gs = 0; gs < NR; gs = gs + 1) begin : g_det
      assign det_S[gs*6 +: 6] = (hp_t == gs + 1) ? pred(par_S[(gs+1)*6 +: 6], hp_x)
                                                 : par_S[gs*6 +: 6];
    end
  endgenerate
  assign det_S[NR*6 +: 6] = par_S[NR*6 +: 6];
  always @(posedge clk)
    if (st == ST_CHK) paths[l_lw] <= S;

  // ------------------------------------------------------------ sequencer
  integer k;
  always @(posedge clk) begin
    if (st != ST_LOAD && st != ST_OUT) out_cycles <= out_cycles + 1'b1;
    case (st)
      ST_LOAD: if (in_valid) begin
        if (ld_cnt == NR - 1) begin
          ld_cnt <= 0; st <= ST_FWD; fj <= 1; it <= 0;
          pm_f <= {NS*PMW{1'b0}}; out_cycles <= 0;
        end else ld_cnt <= ld_cnt + 1'b1;
      end
      ST_FWD: begin
        pm_f <= pm_nx_f;
        if (fj == NR) begin
          fj <= 1;
          if (it == IW - 1) st <= ST_FLUSH; else it <= it + 1'b1;
        end else fj <= fj + 1'b1;
      end
      ST_FLUSH: begin  // last delta row is written this cycle
        red_v <= pm_f;
        for (k = 0; k < NS; k = k + 1) red_i[k*6 +: 6] <= k;
        mcnt <= 0; st <= ST_MIN;
      end
      ST_MIN: begin
        for (k = 0; k < NS / 2; k = k + 1) begin
          if (mlt(red_v[(2*k+1)*PMW +: PMW], red_v[(2*k)*PMW +: PMW])) begin
            red_v[k*PMW +: PMW] <= red_v[(2*k+1)*PMW +: PMW];
            red_i[k*6 +: 6]     <= red_i[(2*k+1)*6 +: 6];
          end else begin
            red_v[k*PMW +: PMW] <= red_v[(2*k)*PMW +: PMW];
            red_i[k*6 +: 6]     <= red_i[(2*k)*6 +: 6];
          end
        end
        mcnt <= mcnt + 1'b1;
        if (mcnt == 3'd5) st <= ST_ROOT;
      end
      ST_ROOT: begin  // root path: best end state, cost 0
        best <= red_i[5:0]; pmin <= red_v[PMW-1:0];
        S[NR*6 +: 6] <= red_i[5:0];
        l <= 0; cur_cost <= 0; jt <= NR; st <= ST_TBP;
      end
      ST_TBP: begin
        if (jt == 0) st <= ST_CHK;
        else begin tb_j <= jt; tb_s <= S_a[jt]; st <= ST_TB; end
      end
      ST_TB: begin
        for (k = 0; k < NR; k = k + 1)
          if (tb_j == k + 1) S[k*6 +: 6] <= tb_ps;
        tb_s <= tb_ps;
        tb_j <= tb_j - 1'b1;
        if (tb_j == 1) st <= ST_CHK;
      end
      ST_CHK: begin
        if (tb_ok && crc_ok) begin
          out_data <= ubits[K-1:0]; out_erasure <= 1'b0; out_rank <= l + 1'b1;
          out_valid <= 1'b1; st <= ST_OUT;
        end else if (l == LMAX - 1) begin
          out_data <= 0; out_erasure <= 1'b1; out_rank <= 0;
          out_valid <= 1'b1; st <= ST_OUT;
        end else if (l == 0) begin
          es <= 0; st <= ST_EXPE;
        end else st <= ST_EXPP;
      end
      ST_EXPE: begin
        es <= es + 1'b1;
        if (es == 6'd63) st <= ST_EXPP;
      end
      ST_EXPP: begin
        if (jt == 0) st <= ST_POP;
        else begin ex_j <= jt; ex_x <= 0; st <= ST_EXP; end
      end
      ST_EXP: begin
        ex_x <= ex_x + 1'b1;
        if (ex_x == 2'd3) begin
          ex_j <= ex_j - 1'b1;
          if (ex_j == 1) st <= ST_POP;
        end
      end
      ST_POP: begin
        if (!pq_hv) begin
          out_data <= 0; out_erasure <= 1'b1; out_rank <= 0;
          out_valid <= 1'b1; st <= ST_OUT;
        end else begin
          l <= l + 1'b1;
          cur_cost <= pq_hc;
          if (hp_end) begin
            S[NR*6 +: 6] <= hp_s; jt <= NR;
          end else begin
            S <= det_S; jt <= hp_t - 1'b1;
          end
          st <= ST_TBP;
        end
      end
      ST_OUT: if (out_ready) begin
        out_valid <= 1'b0; st <= ST_LOAD;
      end
      default: st <= ST_LOAD;
    endcase
    // Reset last, on control registers only: data registers get no reset and no
    // reset-derived clock enable, which keeps the reset net small.
    if (rst) begin
      st <= ST_LOAD; ld_cnt <= 0; out_valid <= 1'b0;
    end
  end
endmodule
