# T10 - downstream-aware pressure (straight-through exit term) and exit occupancy before gridlock (CARLA)

Generated 2026-12-12 10:23. protocol_t10.json sha256 b6fc3724e35f... Seeds 3400-3429. ref = T8/T9 runs; ref_d = same controller with exit diagnostics (determinism check); mpx = beta 1.0. PRIMARY: J_normal mpx - ref at heavy. NO-HARM: upper bound at mod <= +0.5.

## Cells (means)

| level | config | runs | J_normal | norm_stopped | max_wait | crossed/min | box_jam_s | gridlock runs | amb crossed | exit_q_mean | exit_q_max | exit_q_before_jam (gridlock runs) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mod | ref | 30 | 4.54 | 3.04 | 15.0 | 7.07 | 3.7 | 3 | 28 | - | - | - |
| mod | mpx | 30 | 7.35 | 4.46 | 28.9 | 6.97 | 5.2 | 3 | 28 | 1.47 | 3.13 | 0.67 |
| hi2 | ref | 30 | 6.13 | 4.04 | 20.9 | 11.17 | 3.4 | 1 | 29 | - | - | - |
| hi2 | ref_d | 30 | 6.11 | 4.03 | 20.9 | 11.17 | 3.4 | 1 | 29 | 3.20 | 6.10 | 1.00 |
| hi2 | mpx | 30 | 9.21 | 5.51 | 37.0 | 10.84 | 4.4 | 2 | 29 | 3.01 | 6.00 | 3.00 |
| heavy | ref | 30 | 7.26 | 4.98 | 22.8 | 13.83 | 6.4 | 2 | 28 | - | - | - |
| heavy | ref_d | 30 | 7.26 | 4.98 | 22.8 | 13.83 | 6.4 | 2 | 28 | 4.22 | 7.43 | 0.50 |
| heavy | mpx | 30 | 11.42 | 6.81 | 46.1 | 13.27 | 6.4 | 2 | 28 | 3.96 | 7.10 | 0.50 |

## Determinism check: ref_d - ref (same controller, same seeds; only diagnostics differ)

- hi2: 30 seeds, identical J_normal on 29, mean |diff| 0.0195, mean diff -0.0195
- heavy: 30 seeds, identical J_normal on 30, mean |diff| 0.0000, mean diff +0.0000

## Paired mpx - ref (mean [95% bootstrap])

- **mod** (n=30): J_normal (NO-HARM) +2.814 [+1.737, +3.891]; norm_stopped_s_per_veh +1.428 [+0.875, +1.991]; max_wait_s +13.867 [+8.533, +19.267]; norm_crossed_per_min -0.100 [-0.343, +0.143]; box_jam_s +1.500 [+0.000, +4.500]; amb_stopped_s +4.233 [-0.400, +9.633]
  - no-harm criterion (upper bound <= +0.5): **NOT met**
- **hi2** (n=30): J_normal +3.073 [+2.036, +4.215]; norm_stopped_s_per_veh +1.463 [+0.833, +2.177]; max_wait_s +16.100 [+11.267, +21.300]; norm_crossed_per_min -0.329 [-0.657, -0.029]; box_jam_s +1.033 [+0.000, +3.100]; amb_stopped_s -0.500 [-3.600, +2.433]
- **heavy** (n=30): J_normal (PRIMARY) +4.161 [+3.118, +5.201]; norm_stopped_s_per_veh +1.831 [+1.255, +2.398]; max_wait_s +23.300 [+17.967, +29.033]; norm_crossed_per_min -0.557 [-0.943, -0.157]; box_jam_s +0.000 [+0.000, +0.000]; amb_stopped_s +4.767 [-0.233, +10.367]

## Exit occupancy and gridlock in ref_d runs (diagnostic)

- hi2: gridlock runs 1, others 29
  - exit_q_mean: gridlock 0.914 | no gridlock 3.275
  - exit_q_max: gridlock 2.000 | no gridlock 6.241
  - exit_q_frac_ge4: gridlock 0.000 | no gridlock 0.406
  - exit_q_before_jam in gridlock runs (sorted): [1]
  - Spearman(exit_q_mean, box_jam_s) over 30 runs: -0.31
- heavy: gridlock runs 2, others 28
  - exit_q_mean: gridlock 0.725 | no gridlock 4.466
  - exit_q_max: gridlock 1.000 | no gridlock 7.893
  - exit_q_frac_ge4: gridlock 0.000 | no gridlock 0.609
  - exit_q_before_jam in gridlock runs (sorted): [0, 1]
  - Spearman(exit_q_mean, box_jam_s) over 30 runs: -0.43

