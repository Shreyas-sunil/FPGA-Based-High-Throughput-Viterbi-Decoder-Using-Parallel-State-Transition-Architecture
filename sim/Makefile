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

vectors: $(VEC)/params.vh

$(VEC)/params.vh: ../model/slvd_golden.py ../model/gen_vectors.py
	$(PY) ../model/gen_vectors.py --out $(VEC) --frames $(FRAMES) --seed $(SEED) --lmax $(LMAX) --iw $(IW) --et $(ET) --sw $(SW) $(if $(GAIN),--gain $(GAIN))

obj_dir/Vtb: $(RTL) ../tb/tb_slvd_core.v $(VEC)/params.vh
	verilator --binary --timing -O3 -Wno-fatal -Wno-lint -Wno-style -I$(VEC) \
	  --top-module tb_slvd_core $(RTL) ../tb/tb_slvd_core.v -o Vtb

run: obj_dir/Vtb
	cd $(VEC) && ../obj_dir/Vtb | tee ../sim.log
	@grep -q "TEST PASSED" sim.log

# AXI4-Stream wrapper: protocol, word layout, stability under back-pressure
obj_axis/Vtb: $(RTL) ../rtl/slvd_axis.v ../tb/tb_slvd_axis.v $(VEC)/params.vh
	verilator --binary --timing -O3 -Wno-fatal -Wno-lint -Wno-style -I$(VEC) --Mdir obj_axis \
	  --top-module tb_slvd_axis $(RTL) ../rtl/slvd_axis.v ../tb/tb_slvd_axis.v -o Vtb

run-axis: obj_axis/Vtb
	cd $(VEC) && ../obj_axis/Vtb | tee ../sim_axis.log
	@grep -q "TEST PASSED" sim_axis.log

# Vivado simulator (needs Vivado settings64.sh in the environment)
run-xsim: $(VEC)/params.vh
	cd $(VEC) && xvlog -i . $(addprefix ../,$(RTL)) ../../rtl/slvd_axis.v ../../tb/tb_slvd_core.v ../../tb/tb_slvd_axis.v
	cd $(VEC) && xelab -debug off tb_slvd_core -s tb_core && xsim tb_core -R | tee ../sim.log
	@grep -q "TEST PASSED" sim.log
	cd $(VEC) && xelab -debug off tb_slvd_axis -s tb_axis && xsim tb_axis -R | tee ../sim_axis.log
	@grep -q "TEST PASSED" sim_axis.log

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
	rm -rf $(VEC) obj_dir obj_axis *.vvp sim.log sim_axis.log

.PHONY: all vectors run run-axis run-xsim run-iverilog model-test lint clean
