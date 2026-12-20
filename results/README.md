# Model results

All files here are outputs of the Python models in `model/`. They are design targets and simulation results, not hardware measurements.

| File | Content | Command |
|---|---|---|
| `xcheck_L16_SW3.txt/.csv` | float vs fixed vs WAVA, SW=3, front-end gain 1.0 (before M1 fix) | `ber_xcheck.py --sw 3 --gain 1.0` |
| `xcheck_L16_SW5.txt/.csv` | same, SW=5, gain 1.0 (before M1 fix) | `ber_xcheck.py --sw 5 --gain 1.0` |
| `xcheck_L16_SW3_gain.txt/.csv` | same, SW=3, gain 0.7 | `ber_xcheck.py --snrs 1,2,3,4 --min-errors 100 --max-frames 200000 --sw 3` |
| `xcheck_L16_SW4_gain.txt/.csv` | same, SW=4, gain 0.5 | `ber_xcheck.py --snrs 1,2,3,4 --min-errors 100 --max-frames 200000 --sw 4` |
| `gain_sweep_SW3_3dB.txt` | fixed-point FER vs front-end gain at 3 dB, SW=3 | `gain_sweep.py --sw 3 --gains 0.5,0.6,0.7,0.8,0.9,1.0 --frames 20000` |
| `gain_sweep_SW4_3dB.txt` | same, SW=4 | `gain_sweep.py --sw 4 --gains 0.4,0.45,0.5,0.55,0.6,0.7,1.0 --frames 20000` |
| `latency_L16.txt` | throughput, latency and FIFO-depth model at LMAX=16 | `latency_model.py` |

Common settings: k=64, N=72, DSO CRC 0x145, LMAX=16, IW=2, ET off.

## Fixed-point loss (milestone M1)

| Soft width | Gain | FER fixed / float at 3 dB | at 4 dB | Loss at FER 1e-3 |
|---|---|---|---|---|
| 3 | 1.0 | 2.03 | 2.09 | 0.27 dB |
| 5 | 1.0 | 1.75 | 1.83 | 0.22 dB |
| 3 | 0.7 | 1.57 | 1.72 | 0.17 dB |
| 4 | 0.5 | 1.08 | 1.23 | 0.05 dB |

The loss is the Eb/N0 gap between the fixed and float FER curves at FER 1e-3, interpolated in log FER between the 3 dB and 4 dB points of each run. At 3 dB the 95% intervals of the SW=4 fixed-point and float FER overlap.

Cause: with gain 1.0 the quantizer clips at |y| = 1, while the noise standard deviation is about 0.75 at 3 dB. The 5-bit run at gain 1.0 still loses 0.22 dB, which shows that the loss comes from the clipping range rather than the number of levels. A float decoder fed the quantized samples loses as much as the fixed-point decoder, and DW=10 / CW=16 give the same FER on the same 8,000 frames at 3 dB, so metric and delta saturation do not contribute.
