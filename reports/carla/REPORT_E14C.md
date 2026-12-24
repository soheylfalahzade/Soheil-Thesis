# E14c - confirmation at level busy, fresh seeds 6024-6063 (CARLA, API vehicle lists = upper bound)

Generated 2026-12-18 17:06. protocol_e14c.json sha256 c54d38c62cf5... **FINAL: the pre-registered rule applies**

## Cells (means)

| arm | runs | delay_ng (primary) | p95_ng | delay_ns | stuck veh/run | served/min | undrained runs | lock runs | box_jam_s | switches/h |
|---|---|---|---|---|---|---|---|---|---|---|
| va_g | 40 | 8.57 | 42.0 | 7.17 | 1.90 | 20.62 | 19 | 7 | 10.3 | 193 |
| act_sb | 40 | 10.35 | 48.3 | 8.86 | 1.95 | 20.59 | 19 | 5 | 5.8 | 159 |
| v4 | 40 | 8.70 | 31.5 | 7.53 | 1.30 | 20.68 | 22 | 5 | 8.9 | 258 |

## PRIMARY (single pre-registered test): va_g - act_sb, delay_ng_mean, level busy

- -1.780 [-2.790, -0.825] (n=40), one-sided sign-flip p=0.0006 -> **CONFIRMED**

## Secondary (Holm over 2)

- va_g - act_sb: -1.780 [-2.790, -0.825] (n=40), p=0.0006, Holm p=0.0012
- va_g - v4: -0.131 [-1.348, +1.274] (n=40), p=0.4258, Holm p=0.4258
- va_g - act_sb on delay_ns_mean: -1.690 [-2.562, -0.830]; va_g - v4: -0.362 [-1.378, +0.767]
- va_g - act_sb on stuck_n: -0.050 [-0.450, +0.300]; va_g - v4: +0.600 [+0.150, +1.100]
- va_g - act_sb on stopped_p95_ng: -6.350 [-13.000, -0.200]; va_g - v4: +10.475 [+4.125, +17.550]
- va_g - act_sb on box_jam_s: +4.450 [-3.450, +12.775]; va_g - v4: +1.425 [-5.525, +9.125]
- va_g - act_sb on n_left: -0.025 [-0.775, +0.650]; va_g - v4: +0.325 [-0.450, +1.200]

## Pooled with E14b busy seeds (descriptive; includes the seeds on which the question was raised)

- va_g - act_sb: -1.554 [-2.298, -0.816] (n=64)
- va_g - v4: -0.584 [-1.498, +0.449] (n=64)

