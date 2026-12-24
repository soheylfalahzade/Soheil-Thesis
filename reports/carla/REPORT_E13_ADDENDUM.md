# E13 addendum (Part A): dual metric, multiplicity, lock-free view

Source: e13_runs, 510 run files. Pre-registered criteria are untouched; this adds a multiplicity correction and exploratory views. Anything labelled EXPLORATORY was chosen after seeing the outcomes.

## 1. Lock (box_jam_s > 0) per arm and level

| level | arm | runs | lock runs | seeds |
|---|---|---|---|---|
| mod | mp_arr | 30 | 1 | [4028] |
| mod | mpc | 30 | 0 | [] |
| mod | ref | 30 | 0 | [] |
| mod | v4 | 30 | 1 | [4028] |
| mod | va | 30 | 0 | [] |
| hi2 | mp_arr | 30 | 1 | [4006] |
| hi2 | mpc | 30 | 1 | [4006] |
| hi2 | ref | 30 | 3 | [4003, 4006, 4023] |
| hi2 | v4 | 30 | 1 | [4020] |
| hi2 | v4_il | 30 | 0 | [] |
| hi2 | va | 30 | 0 | [] |
| heavy | mp_arr | 30 | 4 | [4002, 4017, 4019, 4020] |
| heavy | mpc | 30 | 2 | [4006, 4019] |
| heavy | ref | 30 | 4 | [4001, 4010, 4017, 4022] |
| heavy | v4 | 30 | 4 | [4002, 4017, 4020, 4029] |
| heavy | v4_il | 30 | 3 | [4017, 4020, 4029] |
| heavy | va | 30 | 2 | [4006, 4019] |

Fisher exact (heavy, lock vs ref):

- mp_arr: 4/30 vs ref 4/30, p = 1.00
- mpc: 2/30 vs ref 4/30, p = 0.67
- v4: 4/30 vs ref 4/30, p = 1.00
- v4_il: 3/30 vs ref 4/30, p = 1.00
- va: 2/30 vs ref 4/30, p = 0.67

Share of total J contributed by lock runs (heavy): mp_arr 56%, mpc 29%, ref 45%, v4 56%, v4_il 55%, va 28%

## 2. Pre-registered criteria with Holm correction (10 tests; one-sided sign-flip p; heavy: non-inferiority, H0: difference >= +2.0)

| test | mean diff J | 95% CI | 99.5% CI | p | Holm p | verdict |
|---|---|---|---|---|---|---|
| mp_arr - v4 @ mod | -0.620 | [-1.245, +0.268] | [-1.438, +0.970] | 0.0658 | 0.3951 | NOT supported after Holm |
| mp_arr - v4 @ hi2 | -0.997 | [-4.183, +1.787] | [-5.647, +2.867] | 0.2502 | 0.9972 | NOT supported after Holm |
| mp_arr - v4 @ heavy (<= +2.0) | -0.517 | [-4.809, +2.719] | [-6.535, +4.210] | 0.1181 | 0.5905 | NOT supported after Holm |
| va - v4 @ mod | -0.881 | [-1.652, -0.308] | [-1.989, -0.162] | 0.0012 | 0.0120 | supported |
| va - v4 @ hi2 | -1.228 | [-4.102, +0.834] | [-5.507, +1.467] | 0.2493 | 0.9972 | NOT supported after Holm |
| va - v4 @ heavy (<= +2.0) | -3.716 | [-8.850, +0.712] | [-11.271, +2.044] | 0.0108 | 0.0976 | NOT supported after Holm |
| mpc - v4 @ mod | -0.810 | [-1.604, -0.137] | [-1.940, +0.131] | 0.0133 | 0.1064 | NOT supported after Holm |
| mpc - v4 @ hi2 | -0.567 | [-3.435, +1.564] | [-4.867, +2.434] | 0.4060 | 0.9972 | NOT supported after Holm |
| mpc - v4 @ heavy (<= +2.0) | -3.136 | [-8.276, +1.405] | [-10.755, +3.012] | 0.0265 | 0.1855 | NOT supported after Holm |
| v4_il - v4 @ heavy (< 0) | +0.367 | [-1.471, +1.903] | [-2.521, +2.586] | 0.6542 | 0.9972 | NOT supported after Holm |

## 3. EXPLORATORY: seeds without any lock in ref, v4, mp_arr, va, mpc (same seeds for all arms)

- mod (n=29 lock-free seeds): va - v4 -0.574 [-0.935, -0.224]; va - ref -1.480 [-1.949, -1.019]; mpc - va +0.047 [-0.410, +0.575]; mp_arr - v4 -0.591 [-1.243, +0.331]; va vs ref -34%
- hi2 (n=26 lock-free seeds): va - v4 -0.458 [-0.827, -0.078]; va - ref -1.251 [-1.623, -0.913]; mpc - va +0.387 [-0.140, +0.932]; mp_arr - v4 -0.608 [-0.915, -0.297]; va vs ref -28%
- heavy (n=21 lock-free seeds): va - v4 -0.690 [-1.076, -0.288]; va - ref -1.603 [-3.261, -0.631]; mpc - va +0.496 [+0.041, +0.932]; mp_arr - v4 -0.105 [-0.626, +0.537]; va vs ref -30%

## 4. v4 vs ref over time (J, ref - v4; positive = v4 better)

- earlier sets (from the hand-off, T8/T9/E11): mod about +1.15, hi2 about +2.91
- E13 fresh seeds: mod +0.607 [-0.118, +1.167]; hi2 +0.979 [-2.162, +3.723]; heavy -0.470 [-5.703, +4.960]

