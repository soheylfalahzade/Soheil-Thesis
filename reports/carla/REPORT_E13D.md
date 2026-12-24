# E13-D - physics of the CARLA junction and the all-red sweep (reference controller, instrumented)

Generated 2026-12-14 04:20. protocol_e13d.json sha256 cda885d3da14... Reference controller (10/60/0), API perception, seeds 3400-3429 (heavy) and 3400-3409 (mod). J_normal = norm_stopped + 0.1 * max_wait.

## All-red sweep (paired by seed against the T8 ref runs, all-red 2)

| level | all-red | runs | J | norm_stopped | max_wait | crossed/min | box_jam_s | gridlock runs | amb crossed | switches/h | J - ref(ar2) [95%] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| heavy | 2 | 30 | 7.26 | 4.98 | 22.8 | 13.83 | 6.4 | 2 | 28 | 227 | +0.000 [+0.000, +0.000] (n=30) |
| heavy | 3 | 30 | 11.03 | 7.52 | 35.1 | 13.04 | 19.1 | 7 | 24 | 212 | +3.763 [+0.907, +7.474] (n=30) |
| heavy | 4 | 30 | 11.25 | 7.75 | 35.0 | 14.11 | 16.1 | 5 | 25 | 217 | +3.982 [+1.186, +7.691] (n=30) |
| mod | 2 | 10 | 4.43 | 2.95 | 14.8 | 7.16 | 3.3 | 1 | 9 | 165 | +0.000 [+0.000, +0.000] (n=10) |
| mod | 3 | 10 | 6.18 | 4.05 | 21.3 | 6.99 | 9.0 | 1 | 9 | 167 | +1.746 [-0.140, +4.744] (n=10) |
| mod | 4 | 10 | 6.82 | 4.55 | 22.7 | 7.16 | 9.0 | 1 | 9 | 177 | +2.384 [+0.798, +5.225] (n=10) |

## Determinism check (instrumented all-red 2 vs T8 ref, same seeds)

- heavy: 30 seeds, identical J on 30, mean |diff| 0.0000
- mod: 10 seeds, identical J on 10, mean |diff| 0.0000

## Measured physics (all runs of a cell, warm-up excluded)

| cell | crossings | on green | during yellow | during all-red | headway median s [Q1,Q3] (bursts) | start-up: first crossing after green onset, median s (n) | mean crossing speed m/s | switches | vehicles in box at switch start | switches with box >= 1 | moving within 30 m at switch | dilemma vehicles at switch | queue at switch |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| heavy ar2 | 968 | 0.76 | 0.08 | 0.03 | 1.50 [1.31, 2.00] (38) | 2.00 (111) | 4.81 | 265 | 1.45 | 0.59 | 0.58 | 0.00 | 0.12 |
| heavy ar3 | 913 | 0.73 | 0.11 | 0.05 | 1.33 [1.33, 1.67] (29) | 2.00 (111) | 4.73 | 247 | 2.24 | 0.68 | 0.64 | 0.00 | 0.28 |
| heavy ar4 | 988 | 0.73 | 0.11 | 0.07 | 1.33 [1.25, 1.50] (24) | 2.00 (108) | 4.67 | 253 | 2.47 | 0.79 | 0.72 | 0.00 | 0.20 |
| mod ar2 | 167 | 0.78 | 0.04 | 0.05 | nan [-, -] (0) | 2.00 (12) | 5.02 | 64 | 0.67 | 0.36 | 0.27 | 0.00 | 0.02 |
| mod ar3 | 163 | 0.77 | 0.04 | 0.05 | nan [-, -] (0) | 2.00 (12) | 5.00 | 65 | 1.02 | 0.34 | 0.25 | 0.00 | 0.08 |
| mod ar4 | 167 | 0.76 | 0.05 | 0.10 | nan [-, -] (0) | 2.00 (10) | 4.88 | 69 | 1.43 | 0.57 | 0.30 | 0.00 | 0.07 |

## Gridlock anatomy (first-jam snapshot; all-red 2 runs, heavy and mod)

-  seed 3408: first jam t=52 s, phase 1 (yellow False, all-red False), 6 s after the last green onset; box vehicles 9 (EW stopped/moving 4/0, NS stopped/moving 4/1); both axes in the box: True; stopped-in-box series (last 12 steps): [7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 8]
-  seed 3416: first jam t=77 s, phase 0 (yellow False, all-red False), 15 s after the last green onset; box vehicles 8 (EW stopped/moving 4/0, NS stopped/moving 4/0); both axes in the box: True; stopped-in-box series (last 12 steps): [7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 8]
-  seed 3405: first jam t=127 s, phase 0 (yellow False, all-red False), 26 s after the last green onset; box vehicles 8 (EW stopped/moving 3/0, NS stopped/moving 5/0); both axes in the box: True; stopped-in-box series (last 12 steps): [7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 8]

Calibration written to e13_calibration.json (headway h, start-up estimate, crossing speed, arrival rates): inputs for the predictive controller's model constants, measured, not tuned on outcomes.

