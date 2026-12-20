# Bit-true RTL regression against the Python golden model.
# Default simulator: Verilator (>= 5.0, --timing). Icarus target 'run-iverilog' is
# functional but roughly 1000x slower on this design.
#   make            generate vectors, compile, run
#   make FRAMES=2000 SEED=3 LMAX=32
#   make clean && make SW=4            4-bit soft input (front-end gain 0.5)
FRAMES ?= 400
SEED   ?= 1
LMAX   ?= 16
IW     ?= 2
ET     ?= -1
SW     ?= 3
GAIN   ?=
VEC    := vectors
RTL    := ../rtl/slvd_bm4.v ../rtl/slvd_pq.v ../rtl/slvd_core.v
PY     ?= python3

all: run

$(VEC)/params.vh: ../model/slvd_golden.py ../model/gen_vectors.py
	$(PY) ../model/gen_vectors.py --out $(VEC) --frames $(FRAMES) --seed $(SEED) --lmax $(LMAX) --iw $(IW) --et $(ET) --sw $(SW) $(if $(GAIN),--gain $(GAIN))

obj_dir/Vtb: $(RTL) ../tb/tb_slvd_core.v $(VEC)/params.vh
	verilator --binary --timing -O3 -Wno-fatal -Wno-lint -Wno-style -I$(VEC) \
	  --top-module tb_slvd_core $(RTL) ../tb/tb_slvd_core.v -o Vtb

run: obj_dir/Vtb
	cd $(VEC) && ../obj_dir/Vtb | tee ../sim.log
	@grep -q "TEST PASSED" sim.log

tb_core.vvp: $(RTL) ../tb/tb_slvd_core.v $(VEC)/params.vh
	iverilog -g2012 -I $(VEC) -s tb_slvd_core -o $@ $(RTL) ../tb/tb_slvd_core.v

run-iverilog: tb_core.vvp
	cd $(VEC) && vvp -n ../tb_core.vvp | tee ../sim.log
	@grep -q "TEST PASSED" sim.log

model-test:
	cd ../model && $(PY) test_golden.py

lint:
	verilator --lint-only -Wall -Wno-DECLFILENAME -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC \
	  -Wno-UNUSEDSIGNAL -Wno-BLKSEQ --top-module slvd_axis $(RTL) ../rtl/slvd_axis.v

clean:
	rm -rf $(VEC) obj_dir *.vvp sim.log

.PHONY: all run run-iverilog model-test lint clean
