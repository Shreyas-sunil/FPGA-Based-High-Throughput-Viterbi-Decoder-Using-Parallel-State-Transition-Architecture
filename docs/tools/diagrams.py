import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle, Wedge
import numpy as np, sys
OUT = sys.argv[1]
INK="1F2933"; GREEN="2E7D5B"; AMBER="D98E04"; GREY="9AA5B1"; LIGHT="E6F2EC"; LAMB="FBEFD5"; LGREY="F0F2F4"; RED="B23A48"
def c(h): return "#"+h
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11})

def box(ax,x,y,w,h,text,fc=LIGHT,ec=GREEN,fs=11,bold=False,tc=INK):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.02,rounding_size=0.12",fc=c(fc),ec=c(ec),lw=1.6))
    ax.text(x+w/2,y+h/2,text,ha="center",va="center",fontsize=fs,color=c(tc),weight="bold" if bold else "normal",wrap=True)
def arr(ax,x1,y1,x2,y2,col=INK,lw=1.6,ls="-",txt=None,off=(0,0.15),fs=9,rad=0):
    ax.add_patch(FancyArrowPatch((x1,y1),(x2,y2),arrowstyle="-|>",mutation_scale=14,color=c(col),lw=lw,linestyle=ls,connectionstyle=f"arc3,rad={rad}"))
    if txt: ax.text((x1+x2)/2+off[0],(y1+y2)/2+off[1],txt,ha="center",fontsize=fs,color=c(col))
def canvas(w,h,xl,yl):
    fig,ax=plt.subplots(figsize=(w,h)); ax.set_xlim(0,xl); ax.set_ylim(0,yl); ax.axis("off"); return fig,ax
def save(fig,name):
    fig.savefig(f"{OUT}/{name}.png",dpi=160,bbox_inches="tight",facecolor="white"); plt.close(fig)

# 1 system overview
fig,ax=canvas(12,5.2,12,5.2)
ax.add_patch(FancyBboxPatch((0.2,0.3),3.2,4.5,boxstyle="round,pad=0.02",fc=c(LGREY),ec=c(GREY),lw=1.2,ls="--"))
ax.text(1.8,4.55,"Processing System\n(dual ARM Cortex-A9)",ha="center",va="center",fontsize=9.5,weight="bold")
box(ax,0.5,3.2,2.6,0.9,"Test driver / BER app\n(bare-metal or Linux)",fc="FFFFFF",ec=GREY,fs=9.5)
box(ax,0.5,1.8,2.6,0.9,"DDR3 frame buffers\n(LLRs in, bits out)",fc="FFFFFF",ec=GREY,fs=9.5)
box(ax,0.5,0.55,2.6,0.8,"AXI-Lite control\n(L_max, mode, stats)",fc="FFFFFF",ec=GREY,fs=9.5)
ax.add_patch(FancyBboxPatch((3.8,0.3),8.0,4.5,boxstyle="round,pad=0.02",fc="white",ec=c(GREEN),lw=1.4,ls="--"))
ax.text(7.8,4.55,"Programmable Logic (Artix-7 fabric of Zynq-7020)",ha="center",fontsize=10,weight="bold",color=c(GREEN))
box(ax,4.0,2.3,1.4,1.2,"AXI DMA\n(MM2S)",fc=LAMB,ec=AMBER,fs=9.5)
box(ax,5.8,2.3,1.9,1.2,"Radix-4\nwrap-around\nforward pass",fs=9.5,bold=True)
box(ax,8.1,2.3,1.2,1.2,"Frame\nFIFO",fc=LGREY,ec=GREY,fs=9.5)
box(ax,9.6,2.3,1.9,1.2,"Serial list\nengine\n+ CRC check",fs=9.5,bold=True)
box(ax,9.6,0.6,1.9,1.0,"AXI DMA\n(S2MM)",fc=LAMB,ec=AMBER,fs=9.5)
box(ax,5.8,0.6,1.9,1.0,"Metric-difference\nBRAM",fc=LGREY,ec=GREY,fs=9.5)
arr(ax,3.1,2.25,4.0,2.9,txt="AXI4 HP",off=(-0.2,0.15))
arr(ax,5.4,2.9,5.8,2.9); arr(ax,7.7,2.9,8.1,2.9); arr(ax,9.3,2.9,9.6,2.9)
arr(ax,6.75,2.3,6.75,1.6); arr(ax,7.7,1.1,9.6,2.5,col=GREY,txt="read",off=(0.2,-0.1))
arr(ax,10.55,2.3,10.55,1.6); arr(ax,9.6,0.75,3.1,1.95,col=AMBER,rad=-0.35)
ax.text(8.6,0.42,"decoded bits / erasure flag",fontsize=9,color=c(AMBER))
arr(ax,3.1,0.95,4.6,0.95,col=GREY)
ax.text(4.65,0.95,"to all blocks",va="center",fontsize=8.5,color=c(GREY))
save(fig,"01_system_overview")

# 2 encoder K=7
fig,ax=canvas(12,4.2,12,4.2)
ax.text(0.3,2.0,"u[n]",fontsize=12,va="center",weight="bold")
xs=[1.6+i*1.35 for i in range(7)]
for i,x in enumerate(xs):
    box(ax,x-0.45,1.65,0.9,0.7,"u[n]" if i==0 else f"D{i}",fc=LGREY if i==0 else LIGHT,ec=GREY if i==0 else GREEN,fs=10)
    if i<6: arr(ax,x+0.45,2.0,x+0.9,2.0)
arr(ax,0.9,2.0,1.15,2.0)
g1=[1,1,1,1,0,0,1]  # 171 octal
g2=[1,0,1,1,0,1,1]  # 133 octal
ax.add_patch(Circle((11.2,3.5),0.3,fc="white",ec=c(INK),lw=1.5)); ax.text(11.2,3.5,"+",ha="center",va="center",fontsize=16)
ax.add_patch(Circle((11.2,0.5),0.3,fc="white",ec=c(INK),lw=1.5)); ax.text(11.2,0.5,"+",ha="center",va="center",fontsize=16)
for i,x in enumerate(xs):
    if g1[i]: ax.plot([x,x,10.9],[2.35,3.5,3.5] if False else [2.35,3.5,3.5],color=c(GREEN),lw=1.2) if False else ax.plot([x,x],[2.35,3.5],color=c(GREEN),lw=1.3)
    if g2[i]: ax.plot([x,x],[1.65,0.5],color=c(AMBER),lw=1.3)
ax.plot([xs[0],10.9],[3.5,3.5],color=c(GREEN),lw=1.3); ax.plot([xs[0],10.9],[0.5,0.5],color=c(AMBER),lw=1.3)
arr(ax,11.5,3.5,11.95,3.5); arr(ax,11.5,0.5,11.95,0.5)
ax.text(11.2,3.95,"c0 (G0 = 171 octal)",ha="center",fontsize=10,color=c(GREEN))
ax.text(11.2,0.0,"c1 (G1 = 133 octal)",ha="center",fontsize=10,color=c(AMBER))
ax.text(6.0,4.05,"Rate 1/2, K = 7, 64 states: the 6 delay cells D1..D6 form the encoder state",ha="center",fontsize=10.5,color=c(INK))
save(fig,"02_encoder_k7")

# 3 trellis K=3 (7,5) with survivor path
fig,ax=plt.subplots(figsize=(12,4.8)); ax.axis("off")
states=["00","01","10","11"]; T=6
def nxt(s,u): return (u<<1)|(s>>1)
def out(s,u):
    b1=(s>>1)&1; b0=s&1
    return f"{u^b1^b0}{u^b0}"
ys={s:3-s for s in range(4)}
for t in range(T):
    for s in range(4):
        for u in (0,1):
            n=nxt(s,u)
            ax.plot([t,t+1],[ys[s],ys[n]],color=c(GREY),lw=1.0,ls="-" if u==0 else "--",zorder=1)
            if t==0: ax.text(t+0.14,ys[s]+(ys[n]-ys[s])*0.14+0.06,out(s,u),fontsize=8,color=c(INK))
msg=[1,0,1,1,0,0]; s=0; path=[0]
for u in msg: s=nxt(s,u); path.append(s)
for t in range(T): ax.plot([t,t+1],[ys[path[t]],ys[path[t+1]]],color=c(GREEN),lw=3.2,zorder=2,ls="-" if msg[t]==0 else "--")
for t in range(T+1):
    for s in range(4): ax.add_patch(Circle((t,ys[s]),0.09,fc="white",ec=c(INK),zorder=3))
for s in range(4): ax.text(-0.35,ys[s],f"S{s} ({states[s]})",ha="right",va="center",fontsize=10)
for t in range(T+1): ax.text(t,-0.55,f"t={t}",ha="center",fontsize=9,color=c(GREY))
for t,u in enumerate(msg): ax.text(t+0.5,3.45,f"u={u}",ha="center",fontsize=9.5,color=c(GREEN),weight="bold")
ax.set_xlim(-1.4,T+0.3); ax.set_ylim(-0.8,3.75)
ax.plot([4.6,5.0],[-0.95,-0.95],color=c(GREY),lw=1.2,clip_on=False); ax.text(5.05,-0.95,"input 0",va="center",fontsize=9)
ax.plot([5.7,6.1],[-0.95,-0.95],color=c(GREY),lw=1.2,ls="--",clip_on=False); ax.text(6.15,-0.95,"input 1",va="center",fontsize=9)
ax.text(-1.3,-0.95,"Illustrative K=3 (7,5) trellis. Green = path for message 1 0 1 1 0 0. Branch labels at t=0 = encoder output c0c1.",fontsize=9,va="center")
save(fig,"03_trellis_k3")

# 4 ACS butterfly
fig,ax=canvas(12,4.8,12,4.8)
box(ax,0.2,3.2,1.6,0.8,"PM[2j]",fc=LGREY,ec=GREY); box(ax,0.2,0.8,1.6,0.8,"PM[2j+1]",fc=LGREY,ec=GREY)
box(ax,3.0,3.2,1.3,0.8,"+ BM_a"); box(ax,3.0,2.1,1.3,0.8,"+ BM_b"); box(ax,3.0,0.8,1.3,0.8,"+ BM_c")
box(ax,5.6,2.5,1.6,1.3,"Compare\n(modulo)",fc=LAMB,ec=AMBER)
box(ax,8.0,2.5,1.4,1.3,"Select\n(MUX)")
box(ax,10.3,2.75,1.5,0.8,"PM'[j]",fc=LGREY,ec=GREY,bold=True)
box(ax,8.0,0.5,1.4,0.9,"decision d_j\n(1 bit)",fc=LAMB,ec=AMBER,fs=10)
arr(ax,1.8,3.6,3.0,3.6); arr(ax,1.8,1.2,3.0,2.5); arr(ax,1.8,1.2,3.0,1.2)
arr(ax,4.3,3.6,5.6,3.4); arr(ax,4.3,2.5,5.6,2.9)
arr(ax,7.2,3.15,8.0,3.15); arr(ax,9.4,3.15,10.3,3.15); arr(ax,6.4,2.5,8.0,0.95,col=AMBER)
arr(ax,4.3,1.2,5.0,1.2,col=GREY); ax.text(5.05,1.2,"to the twin\nbutterfly half PM'[j+32]",fontsize=8.5,va="center",color=c(GREY))
ax.text(6.0,4.45,"Radix-2 ACS for K=7: states 2j and 2j+1 feed states j and j+32 (32 butterflies per stage)",ha="center",fontsize=10.5)
save(fig,"04_acs_butterfly")

# 5 radix-2 vs radix-4
fig,axs=plt.subplots(1,2,figsize=(12,4.4))
for ax in axs: ax.axis("off"); ax.set_xlim(-0.6,2.6); ax.set_ylim(-0.7,3.7)
ax=axs[0]
for t in range(2):
    for s in range(4):
        for u in (0,1):
            n=nxt(s,u); ax.plot([t,t+1],[3-s,3-n],color=c(GREY),lw=1)
ys2=[3-s for s in range(4)]
for t in range(3):
    for y in ys2: ax.add_patch(Circle((t,y),0.08,fc="white",ec=c(INK),zorder=3))
ax.set_title("Radix-2: 1 stage per clock, 2-way compare",fontsize=11)
for t in range(2): ax.text(t+0.5,-0.5,f"clock {t+1}",ha="center",fontsize=9,color=c(GREY))
ax=axs[1]
for s in range(4):
    for u1 in (0,1):
        for u2 in (0,1):
            n=nxt(nxt(s,u1),u2); ax.plot([0,2],[3-s,3-n],color=c(GREEN) if n==0 else c(GREY),lw=2.2 if n==0 else 0.9)
for t in (0,2):
    for y in ys2: ax.add_patch(Circle((t,y),0.08,fc="white",ec=c(INK),zorder=3))
ax.set_title("Radix-4: 2 stages per clock, 4-way compare",fontsize=11)
ax.text(1,-0.5,"clock 1",ha="center",fontsize=9,color=c(GREY))
ax.text(2.15,3,"4 branches into S0",fontsize=9,color=c(GREEN),va="center")
save(fig,"05_radix2_vs_radix4")

# 6 tail-biting ring
fig,ax=canvas(10.6,5,10.6,5)
th=np.linspace(0,2*np.pi,200)
ax.plot(2.5+1.8*np.cos(th),2.5+1.8*np.sin(th),color=c(GREEN),lw=3)
for k in range(12):
    a=2*np.pi*k/12; ax.add_patch(Circle((2.5+1.8*np.cos(a),2.5+1.8*np.sin(a)),0.09,fc="white",ec=c(INK),zorder=3))
ax.annotate("",xy=(2.5+1.8*np.cos(0.35),2.5+1.8*np.sin(0.35)),xytext=(2.5+1.8*np.cos(0.05),2.5+1.8*np.sin(0.05)),arrowprops=dict(arrowstyle="-|>",color=c(GREEN),lw=2))
ax.text(2.5,2.6,"start state\n= end state\n(no tail bits)",ha="center",va="center",fontsize=10.5)
box(ax,5.1,3.4,4.6,1.1,"Iteration 1: all 64 start metrics = 0,\nrun forward pass over N stages",fs=9.5)
box(ax,5.1,2.0,4.6,1.1,"Iteration i: start metrics = end metrics of\niteration i-1 (wrap-around, WAVA)",fs=9.5)
box(ax,5.1,0.6,4.6,1.1,"Stop when best survivor is tail-biting\n(start = end), or after I_max iterations",fc=LAMB,ec=AMBER,fs=9.5)
arr(ax,7.4,3.4,7.4,3.1); arr(ax,7.4,2.0,7.4,1.7)
ax.annotate("",xy=(9.7,2.55),xytext=(9.7,1.15),arrowprops=dict(arrowstyle="-|>",color=c(GREY),lw=1.4,connectionstyle="arc3,rad=0.6"))
ax.text(10.1,1.85,"not TB:\nrepeat",fontsize=8.5,color=c(GREY),va="center")
save(fig,"06_tail_biting")

# 7 SLVD flow
fig,ax=canvas(12,5,12,5)
box(ax,0.2,3.6,2.4,1.0,"Wrap-around Viterbi\nforward pass",bold=True,fs=10)
box(ax,3.1,3.6,2.4,1.0,"Store survivors +\nmerge-metric differences",fc=LGREY,ec=GREY,fs=10)
box(ax,6.0,3.6,2.4,1.0,"Candidate path l\n(l=1: ML tail-biting path)",fs=10)
box(ax,8.9,3.6,2.6,1.0,"CRC check",fc=LAMB,ec=AMBER,bold=True,fs=10.5)
box(ax,8.9,1.8,2.6,1.0,"Output message\n(accept)",fc=LIGHT,ec=GREEN,bold=True,fs=10)
box(ax,4.6,1.8,3.0,1.0,"Next-best path l+1 from\npriority queue of detours",fs=10)
box(ax,4.6,0.2,3.0,0.9,"l = L_max reached:\ndeclare erasure",fc="FBE3E6",ec=RED,fs=10)
arr(ax,2.6,4.1,3.1,4.1); arr(ax,5.5,4.1,6.0,4.1); arr(ax,8.4,4.1,8.9,4.1)
arr(ax,10.2,3.6,10.2,2.8,col=GREEN,txt="pass",off=(0.35,0))
arr(ax,8.9,3.7,7.6,2.5,col=RED,txt="fail",off=(0.25,0.15))
arr(ax,6.1,2.8,7.0,3.6,col=INK)
arr(ax,6.1,1.8,6.1,1.1,col=RED,txt="l = L_max",off=(0.6,-0.05))
ax.text(0.2,1.2,"Expected list rank E[l]\ntends to 1 at high SNR [Yang 2022],\nso the average cost is close\nto one Viterbi pass.",fontsize=9.5,color=c(INK))
save(fig,"07_slvd_flow")

# 8 PST-SLVD architecture
fig,ax=canvas(12.5,6,12.5,6)
ax.add_patch(FancyBboxPatch((0.2,2.4),4.6,3.3,boxstyle="round,pad=0.02",fc="white",ec=c(GREEN),lw=1.4,ls="--"))
ax.text(2.5,5.45,"Forward-pass unit",ha="center",weight="bold",color=c(GREEN))
box(ax,0.4,4.2,1.9,0.9,"Branch-metric\nunit (3-bit LLR)",fs=9)
box(ax,2.7,4.2,1.9,0.9,"64-state radix-4\nACS array",fs=9,bold=True)
box(ax,0.4,2.7,1.9,0.9,"Modulo path\nmetrics (regs)",fc=LGREY,ec=GREY,fs=9)
box(ax,2.7,2.7,1.9,0.9,"Wrap-around\ncontrol (I_max)",fc=LAMB,ec=AMBER,fs=9)
arr(ax,2.3,4.65,2.7,4.65); arr(ax,3.65,4.2,3.65,3.6); arr(ax,2.7,3.15,2.3,3.15); arr(ax,1.35,3.6,2.7,4.4,col=GREY)
box(ax,5.2,3.4,1.5,1.4,"Ping-pong\nframe buffer\n(BRAM)",fc=LGREY,ec=GREY,fs=9)
arr(ax,4.8,4.1,5.2,4.1,txt="decisions,\nΔ metrics",off=(0,0.3),fs=8)
ax.add_patch(FancyBboxPatch((7.1,2.4),5.2,3.3,boxstyle="round,pad=0.02",fc="white",ec=c(GREEN),lw=1.4,ls="--"))
ax.text(9.7,5.45,"List unit (1..E engines)",ha="center",weight="bold",color=c(GREEN))
box(ax,7.3,4.2,2.3,0.9,"Detour candidate\ngenerator",fs=9)
box(ax,9.9,4.2,2.2,0.9,"Pipelined heap\n(priority queue)",fs=9,bold=True)
box(ax,7.3,2.7,2.3,0.9,"Traceback of\nl-th path",fs=9)
box(ax,9.9,2.7,2.2,0.9,"CRC-k check\n(bit-parallel LFSR)",fc=LAMB,ec=AMBER,fs=9)
arr(ax,6.7,4.1,7.3,4.6); arr(ax,9.6,4.65,9.9,4.65); arr(ax,10.3,4.2,9.3,3.6,txt="best",off=(0.05,0.1),fs=8)
arr(ax,9.6,3.15,9.9,3.15); arr(ax,11.7,3.6,11.7,4.2,col=RED,txt="fail",off=(0.25,-0.05),fs=8)
box(ax,3.0,0.5,3.2,1.2,"Latency/throughput model\nE[S] = C_fwd + E[l-1]·C_path",fc=LGREY,ec=GREY,fs=9.5)
box(ax,7.3,0.5,4.8,1.2,"Output: k info bits, or erasure flag\nwhen l reaches L_max; stats counters",fc=LIGHT,ec=GREEN,fs=9.5)
arr(ax,11.0,2.7,11.0,1.7)
ax.text(0.3,1.1,"Frames enter here\n(AXI-Stream LLRs)",fontsize=9,color=c(GREY))
arr(ax,1.3,1.7,1.3,2.4,col=GREY)
save(fig,"08_pst_slvd_architecture")

# 9 pipeline timing
fig,ax=plt.subplots(figsize=(12,3.4))
fw=[(0,4),(4,4),(8,4),(12,4),(16,4)]; ls_=[(4,1),(8,6),(14,1),(16,2),(20,1)]
cols=[GREEN,AMBER,"3E6E8E",RED,"6B4C9A"]
for i,(s,d) in enumerate(fw): ax.broken_barh([(s,d)],(1.2,0.6),fc=c(cols[i]),ec="white"); ax.text(s+d/2,1.5,f"F{i+1} fwd",ha="center",va="center",color="white",fontsize=9)
for i,(s,d) in enumerate(ls_): ax.broken_barh([(s,d)],(0.3,0.6),fc=c(cols[i]),ec="white",alpha=0.8); ax.text(s+d/2,0.6,f"F{i+1}" + (f" l={d}" if d>1 else ""),ha="center",va="center",color="white",fontsize=8.5)
ax.set_yticks([0.6,1.5]); ax.set_yticklabels(["List unit","Forward unit"]); ax.set_xlabel("time (arbitrary units; illustrative)")
ax.set_xlim(0,22); ax.set_ylim(0,2.2)
for sp in ["top","right"]: ax.spines[sp].set_visible(False)
ax.set_title("Frame-level decoupling: F2 needs 6 list paths; the FIFO absorbs it while F3, F4 forward passes continue",fontsize=10.5)
save(fig,"09_pipeline_timing")

# 10 modulo normalization
fig,ax=canvas(10,4.6,10,4.6)
ax.add_patch(Circle((2.3,2.3),1.8,fc="white",ec=c(INK),lw=1.5))
for k in range(16):
    a=np.pi/2-2*np.pi*k/16; ax.plot([2.3+1.7*np.cos(a),2.3+1.9*np.cos(a)],[2.3+1.7*np.sin(a),2.3+1.9*np.sin(a)],color=c(GREY))
ax.text(2.3,4.25,"0",ha="center"); ax.text(2.3,0.2,"2^(b-1)",ha="center",fontsize=9)
for a,col,l in [(np.pi/2-0.5,GREEN,"PM_a"),(np.pi/2-1.3,AMBER,"PM_b")]:
    ax.plot([2.3,2.3+1.6*np.cos(a)],[2.3,2.3+1.6*np.sin(a)],color=c(col),lw=2.5); ax.text(2.3+1.95*np.cos(a),2.3+1.95*np.sin(a),l,color=c(col),fontsize=10)
ax.add_patch(Wedge((2.3,2.3),0.8,np.degrees(np.pi/2-1.3),np.degrees(np.pi/2-0.5),fc=c(LAMB),ec=c(AMBER)))
ax.text(4.8,3.6,"b-bit wrap-around path metrics (Hekstra; Shung et al.)",fontsize=10.5,weight="bold")
for i,t in enumerate(["1. Metrics are allowed to overflow; no subtraction pass.",
                      "2. Compare uses the sign bit of (PM_a - PM_b) mod 2^b.",
                      "3. Correct while the metric spread stays below 2^(b-1).",
                      "4. Spread bound (radix-2, K=7): Δmax ≤ (K-1)·BM_max = 84.",
                      "5. 3-bit soft input: BM_max = 2·7 = 14 per branch.",
                      "6. b ≥ ⌈log2(Δmax + 2·BM_max)⌉ + 1 = 8; 9 bits for radix-4 margin."]):
    ax.text(4.8,3.1-0.45*i,t,fontsize=9.5)
save(fig,"10_modulo_metrics")

# 11 verification flow
fig,ax=canvas(12,3.6,12,3.6)
steps=[("Python golden model\n(encoder, AWGN, float\n+ bit-exact SLVD)",LGREY,GREY),("Test vectors\n(LLR files + seeds)",LGREY,GREY),
       ("RTL simulation\n(unit + top-level,\nbit-exact compare)",LIGHT,GREEN),("Vivado synth/impl\n(timing, utilisation,\nSAIF power)",LIGHT,GREEN),
       ("On-board test\nZynq-7020: DMA,\nILA, BER/FER sweep",LAMB,AMBER)]
for i,(t,fc,ec) in enumerate(steps):
    box(ax,0.2+i*2.4,1.1,2.1,1.6,t,fc=fc,ec=ec,fs=9)
    if i<4: arr(ax,2.3+i*2.4,1.9,2.6+i*2.4,1.9)
ax.annotate("",xy=(1.25,1.1),xytext=(10.85,1.1),arrowprops=dict(arrowstyle="-|>",color=c(GREY),connectionstyle="arc3,rad=-0.25",ls="--"))
ax.text(6.0,0.05,"measured FER, list-rank and latency histograms are compared with the model and the golden reference",ha="center",fontsize=9,color=c(GREY))
save(fig,"11_verification_flow")
print("done")
