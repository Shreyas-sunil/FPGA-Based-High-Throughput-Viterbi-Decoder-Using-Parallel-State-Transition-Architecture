const pptxgen = require("pptxgenjs");
const path = require("path");
// Optional: theme colours are applied when SK points at the pptx skill directory.
const applyTheme = process.env.SK ? require(process.env.SK + "/scripts/apply_theme.js").applyTheme : async () => {};
const IMG = path.join(__dirname, "..", "images") + "/";
const OUT = path.join(__dirname, "..", "PST-SLVD_overview.pptx");
const THEME = { name: "PST-SLVD", headFontFace: "Cambria", bodyFontFace: "Calibri",
  colors: { dk1: "1F2933", lt1: "FFFFFF", dk2: "16322A", lt2: "E6F2EC", accent1: "2E7D5B", accent2: "D98E04",
            accent3: "3E6E8E", accent4: "B23A48", accent5: "9AA5B1", accent6: "6B4C9A", hlink: "2E7D5B", folHlink: "6B4C9A" } };
const pres = new pptxgen();
pres.layout = "LAYOUT_16x9";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "PST-SLVD project overview";
const C = pres.SchemeColor;

pres.defineSlideMaster({ title: "DARK", background: { color: "16322A" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.5, w: 8.8, h: 1.5, fontSize: 36, bold: true, color: C.background1, valign: "bottom" }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 3.15, w: 8.8, h: 1.6, fontSize: 16, color: C.background2, valign: "top" }, text: "" } },
  ] });
pres.defineSlideMaster({ title: "CONTENT", background: { color: "FFFFFF" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.25, w: 9.0, h: 0.7, fontSize: 26, bold: true, color: C.text2, valign: "middle" }, text: "" } },
    { text: { text: "PST-SLVD | Zynq-7020 | design targets, not measurements", options: { x: 0.5, y: 5.25, w: 6.5, h: 0.25, fontSize: 9, color: "9AA5B1", fontFace: "Calibri" } } },
  ],
  slideNumber: { x: 9.0, y: 5.25, w: 0.5, h: 0.25, fontSize: 9, color: "9AA5B1" } });

function numbered(items, fs = 14) {
  return items.map((t, i) => ({ text: t, options: { bullet: { type: "number" }, breakLine: i < items.length - 1, paraSpaceAfter: 6, fontSize: fs } }));
}
function content(title, sec) { const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec }); s.addText(title, { placeholder: "title" }); return s; }
function img(s, f, x, y, w, h, alt) { s.addImage({ path: IMG + f, x, y, w, h, altText: alt, sizing: { type: "contain", w, h } }); }
function src(s, t) { s.addText(t, { x: 0.5, y: 4.95, w: 9, h: 0.28, fontSize: 10, color: C.text1, italic: true, isTextBox: true, margin: 0 }); }
function stat(s, x, y, big, label, col) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: 2.7, h: 1.45, rectRadius: 0.12, fill: { color: C.background2 }, line: { color: C.background2 } });
  s.addText(big, { x: x + 0.15, y: y + 0.1, w: 2.4, h: 0.75, fontSize: 32, bold: true, color: col, fontFace: "Cambria", isTextBox: true, margin: 0 });
  s.addText(label, { x: x + 0.15, y: y + 0.85, w: 2.4, h: 0.5, fontSize: 12, color: C.text1, isTextBox: true, margin: 0 });
}

// 1 Title
pres.addSection({ title: "Introduction" });
let s = pres.addSlide({ masterName: "DARK", sectionTitle: "Introduction" });
s.addText("A parallel-state-transition serial list Viterbi decoder for CRC-aided tail-biting codes", { placeholder: "title" });
s.addText("FPGA-Based High-Throughput Viterbi Decoder Using Parallel State Transition Architecture\nZynq-7020 | target: IEEE TCAS-I | 2026-12-13, updated 2026-12-20", { placeholder: "body" });
s.addNotes("Project overview deck. RTL, golden model and bit-true regression are in the repository; Vivado and on-board runs are pending. All numbers are targets or analytical estimates.");

// 2 Problem and gap
s = content("Short packets need near-optimal, fast decoding", "Introduction");
stat(s, 0.5, 1.15, "k = 64", "CRC-TBCC with serial list decoding nears the RCU bound [Yang 2022]", C.accent1);
stat(s, 3.65, 1.15, "E[l] → 1", "Expected list rank at high SNR: average cost near one Viterbi pass", C.accent2);
stat(s, 6.8, 1.15, "0", "Published serial list Viterbi hardware found (parallel list only)", C.accent4);
s.addText(numbered([
  "Parallel list hardware scales with worst-case list size: FPGA P-LVD stopped at L = 64 [Hulse 2022]; TCAS-I 2017 PLVA [Wang 2017].",
  "Serial list decoding has variable latency per frame. No architecture or analysis bounds it. This project closes that gap.",
], 14), { x: 0.5, y: 2.85, w: 9, h: 1.9, valign: "top", color: C.text1, isTextBox: true });
src(s, "Sources: Yang et al., IEEE TIT 2022; Wang et al., IEEE TCAS-I 2017; Hulse, UCLA thesis 2022.");

// 3 System overview
s = content("System view on the Zynq-7020", "Introduction");
img(s, "01_system_overview.png", 0.5, 1.0, 9.0, 3.85, "Block diagram of PS and PL with AXI DMA, forward pass, FIFO and list engine");
src(s, "ARM PS streams 3-bit soft inputs via AXI DMA; PL returns decoded bits or an erasure flag.");

// 4 Encoder
pres.addSection({ title: "Viterbi fundamentals" });
s = content("Baseline code: rate 1/2, K = 7, generators 171/133", "Viterbi fundamentals");
img(s, "02_encoder_k7.png", 0.5, 1.0, 5.6, 2.0, "K=7 convolutional encoder");
s.addText(numbered([
  "Six delay cells hold the state: 2^6 = 64 states.",
  "Each input bit produces two coded bits (c0, c1).",
  "Free distance 10: the standard K = 7 pair [Lin and Costello].",
  "Soft input: 3-bit quantized samples after a front-end gain of 0.7 (4-bit with gain 0.5 verified as an option).",
], 14), { x: 6.3, y: 1.0, w: 3.2, h: 3.7, valign: "top", color: C.text1, isTextBox: true });
src(s, "Source: S. Lin and D. J. Costello, Error Control Coding, 2nd ed., 2004.");

// 5 Trellis
s = content("Viterbi finds the best path through the trellis", "Viterbi fundamentals");
img(s, "03_trellis_k3.png", 0.5, 0.95, 9.0, 2.75, "Four-state trellis with highlighted message path");
s.addText(numbered([
  "Branch metric: distance from received soft values to the branch label.",
  "Path metric: best accumulated metric into each state; only the survivor is kept.",
  "Decision bit per state per step; traceback recovers the bits [Viterbi 1967; Forney 1973].",
], 13), { x: 0.5, y: 3.75, w: 9, h: 1.15, valign: "top", color: C.text1, isTextBox: true });

// 6 ACS
s = content("The ACS loop limits the clock rate", "Viterbi fundamentals");
img(s, "04_acs_butterfly.png", 0.5, 1.0, 5.9, 2.6, "Radix-2 ACS butterfly");
s.addText(numbered([
  "Add branch metrics, compare, select, emit one decision bit.",
  "32 butterflies per stage for K = 7; all 64 states update in one clock.",
  "The recursion is a feedback loop and cannot be pipelined [Fettweis and Meyr 1989].",
], 14), { x: 6.6, y: 1.0, w: 2.9, h: 3.8, valign: "top", color: C.text1, isTextBox: true });

// 7 Radix-4
s = content("Radix-4 look-ahead doubles bits per clock", "Viterbi fundamentals");
img(s, "05_radix2_vs_radix4.png", 0.5, 0.95, 9.0, 3.1, "Radix-2 versus radix-4 trellis");
s.addText(numbered([
  "Two trellis steps per clock; four branches and a 4-way compare per state.",
  "Longer critical path, roughly 2x ACS area; net throughput gain above 1x [Black and Meng 1992].",
], 13), { x: 0.5, y: 4.05, w: 9, h: 0.85, valign: "top", color: C.text1, isTextBox: true });

// 8 Modulo metrics
s = content("Modulo path metrics remove renormalization", "Viterbi fundamentals");
img(s, "10_modulo_metrics.png", 0.5, 1.0, 9.0, 3.85, "Wrap-around path metric circle and width derivation");
src(s, "Sources: Hekstra, IEEE TCOM 1989; Shung et al., ICC 1990. Width to be confirmed in RTL.");

// 9 Tail-biting
pres.addSection({ title: "List decoding" });
s = content("Tail-biting removes the 6 tail bits", "List decoding");
img(s, "06_tail_biting.png", 0.5, 1.0, 6.2, 2.95, "Circular tail-biting trellis and WAVA iteration");
s.addText(numbered([
  "Start state = end state; no rate loss (6/70 saved at k = 64).",
  "WAVA iterates the trellis, reusing end metrics as start metrics [Shao et al. 2003].",
  "Same radix-4 ACS array; I_max is a parameter.",
], 13), { x: 6.85, y: 1.0, w: 2.65, h: 3.8, valign: "top", color: C.text1, isTextBox: true });

// 10 SLVD
s = content("CRC-aided serial list decoding tries paths in order", "List decoding");
img(s, "07_slvd_flow.png", 0.5, 0.95, 9.0, 3.4, "Serial list Viterbi decoding flow with CRC check and erasure");
s.addText(numbered([
  "Next-best path = cheapest unused detour (stored merge-metric difference) [Seshadri and Sundberg 1994].",
  "Stop at the first CRC pass, or declare an erasure at L_max.",
], 13), { x: 0.5, y: 4.3, w: 9, h: 0.75, valign: "top", color: C.text1, isTextBox: true });

// 11 Architecture
pres.addSection({ title: "Architecture" });
s = content("PST-SLVD: forward-pass unit + list unit", "Architecture");
img(s, "08_pst_slvd_architecture.png", 0.5, 0.95, 9.0, 4.0, "PST-SLVD block diagram");

// 12 Decoupling + model
s = content("A FIFO absorbs the variable list rank", "Architecture");
img(s, "09_pipeline_timing.png", 0.5, 0.95, 9.0, 2.5, "Illustrative schedule of forward and list units");
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.5, y: 3.55, w: 9.0, h: 1.35, rectRadius: 0.1, fill: { color: C.background2 }, line: { color: C.background2 } });
s.addText(numbered([
  "C_fwd = I·N/2 cycles (radix-4); S_list = C_crc + (l − 1)·C_path, capped at L_max.",
  "Throughput T = f·k / max(C_fwd, E[S_list]/E); tail latency and FIFO depth from the list-rank distribution.",
  "Formula example only: k = 64, N = 74, I = 2, f = 150 MHz gives about 130 Mb/s per forward unit.",
], 13), { x: 0.65, y: 3.6, w: 8.7, h: 1.25, valign: "middle", color: C.text1, isTextBox: true });

// 13 Zynq mapping
s = content("Zynq-7020 resource budget", "Architecture");
stat(s, 0.5, 1.1, "53,200", "LUTs: ACS array, heap, CRC, control", C.accent1);
stat(s, 3.65, 1.1, "140", "36 Kb BRAMs: decisions and metric differences", C.accent2);
stat(s, 6.8, 1.1, "2 × A9", "ARM cores: test driver, statistics, DMA control", C.accent3);
s.addText(numbered([
  "AXI DMA (MM2S/S2MM) over an AXI4 HP port to DDR3; AXI4-Lite for L_max, I_max and counters.",
  "No DSP slices needed for 9-bit metric adds.",
  "Initial timing target: 150 MHz on the -1 speed grade, to be confirmed post-route.",
], 14), { x: 0.5, y: 2.8, w: 9, h: 1.9, valign: "top", color: C.text1, isTextBox: true });
src(s, "Sources: AMD DS190 Zynq-7000 SoC Overview; AMD PG021 AXI DMA.");

// 14 Verification
pres.addSection({ title: "Verification and contribution" });
s = content("Verification: golden model to board", "Verification and contribution");
img(s, "11_verification_flow.png", 0.5, 1.0, 9.0, 2.7, "Verification flow");
s.addText(numbered([
  "Bit-exact match of decoded bits, list rank and erasure flags against the Python model.",
  "FER and undetected-error rate vs Eb/N0 with at least 100 frame errors per point; RCU bound overlay.",
  "Model check: predicted vs measured throughput, 99th/99.9th percentile latency, FIFO occupancy.",
], 13), { x: 0.5, y: 3.75, w: 9, h: 1.15, valign: "top", color: C.text1, isTextBox: true });

// 15 Contributions
s = content("Contributions and baselines", "Verification and contribution");
const cards = [
  ["Architecture", "First serial list Viterbi hardware for CRC-TBCC (claim limited to serial list).", C.accent1],
  ["Model", "List-rank distribution to throughput, tail latency, FIFO depth, erasure rate.", C.accent2],
  ["Policy", "Joint L_max and FIFO depth with a guaranteed worst-case latency.", C.accent3],
  ["Generator", "Parameterized RTL over radix, states, L_max, engines, FIFO depth; DSE.", C.accent6],
];
cards.forEach((c, i) => {
  const x = 0.5 + i * 2.3;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.1, w: 2.1, h: 2.3, rectRadius: 0.12, fill: { color: C.background2 }, line: { color: C.background2 } });
  s.addShape(pres.shapes.OVAL, { x: x + 0.15, y: 1.25, w: 0.45, h: 0.45, fill: { color: c[2] }, line: { color: c[2] } });
  s.addText(String(i + 1), { x: x + 0.15, y: 1.25, w: 0.45, h: 0.45, align: "center", valign: "middle", fontSize: 14, bold: true, color: C.background1, isTextBox: true, margin: 0 });
  s.addText(c[0], { x: x + 0.7, y: 1.25, w: 1.35, h: 0.45, fontSize: 15, bold: true, color: C.text2, valign: "middle", isTextBox: true, margin: 0 });
  s.addText(c[1], { x: x + 0.15, y: 1.85, w: 1.85, h: 1.45, fontSize: 12, color: C.text1, valign: "top", isTextBox: true, margin: 0 });
});
s.addText(numbered([
  "Baselines: PLVA in TCAS-I 2017 [Wang]; FPGA P-LVD on ZCU106 [Hulse 2022]; WAVA [Shao 2003].",
  "Risks: beat parallel list at matched FER; low-SNR list-rank tail; ASIC numbers for TCAS-I.",
], 13), { x: 0.5, y: 3.6, w: 9, h: 1.2, valign: "top", color: C.text1, isTextBox: true });

// 16 Next steps
s = pres.addSlide({ masterName: "DARK", sectionTitle: "Verification and contribution" });
s.addText("Next steps", { placeholder: "title" });
s.addText(numbered([
  "Done: RTL and bit-true golden model, 0 mismatches incl. cycle counts; fixed-point loss 0.17 dB (3-bit) / 0.05 dB (4-bit).",
  "Synthesize on Zynq-7020; measure f_max, resources, power, on-board latency.",
  "Frame-level decoupling (M3) and parallel queue insert ports in RTL.",
  "Validate the latency model against out_cycles; run the L_max and FIFO-depth sweeps.",
], 15), { placeholder: "body" });

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("written");
})();
