# E11 - timing parameters scheduled by queue load (CARLA)

Generated 2026-12-13 02:29. protocol_e11.json sha256 9fb7a6b4ef07... theta_lo 2.906, theta_hi 3.302 (calibration mean L: hi2 2.906, heavy 3.698). Test seeds 3500-3529. J_normal = norm_stopped + 0.1 * max_wait.

## Cells (means)

| level | arm | runs | J | norm_stopped | max_wait | crossed/min | box_jam_s | gridlock runs | amb crossed | L (q_ema60 mean) | w mean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| mod | sched | 30 | 3.18 | 2.08 | 11.0 | 7.19 | 1.2 | 1 | 30 | 1.55 | 0.16 |
| mod | ref | 30 | 4.03 | 2.68 | 13.5 | 7.43 | 1.2 | 1 | 30 | 1.62 | - |
| mod | v4 | 30 | 3.07 | 2.00 | 10.7 | 7.36 | 2.2 | 1 | 29 | 1.55 | - |
| hi2 | sched | 30 | 8.70 | 5.75 | 29.5 | 10.93 | 7.2 | 4 | 26 | 3.07 | 0.50 |
| hi2 | ref | 30 | 8.76 | 5.79 | 29.7 | 11.06 | 7.3 | 4 | 26 | 3.07 | - |
| hi2 | v4 | 30 | 5.03 | 3.41 | 16.2 | 12.24 | 3.9 | 2 | 29 | 2.81 | - |
| heavy | sched | 30 | 8.68 | 5.87 | 28.2 | 13.61 | 14.1 | 5 | 26 | 3.70 | 0.58 |
| heavy | ref | 30 | 9.23 | 6.24 | 29.9 | 13.60 | 13.6 | 5 | 26 | 3.74 | - |
| heavy | v4 | 30 | 9.50 | 6.63 | 28.7 | 13.74 | 8.1 | 3 | 27 | 3.83 | - |

## Paired differences (mean [95% bootstrap])

- **mod: sched - v4**: J +0.114 [-0.266, +0.469]; norm_stopped_s_per_veh +0.088 [-0.188, +0.357]; max_wait_s +0.267 [-0.900, +1.333]; norm_crossed_per_min -0.171 [-0.357, -0.000]; box_jam_s -0.967 [-2.900, +0.000]
- **mod: sched - ref**: J -0.849 [-1.248, -0.496]; norm_stopped_s_per_veh -0.599 [-0.932, -0.317]; max_wait_s -2.500 [-3.433, -1.667]; norm_crossed_per_min -0.243 [-0.500, +0.029]; box_jam_s +0.000 [+0.000, +0.000]
- **mod: v4 - ref**: J -0.963 [-1.404, -0.516]; norm_stopped_s_per_veh -0.687 [-1.050, -0.333]; max_wait_s -2.767 [-3.867, -1.667]; norm_crossed_per_min -0.071 [-0.329, +0.214]; box_jam_s +0.967 [+0.000, +2.900]
- **hi2: sched - v4**: J +3.668 [+0.639, +7.482]; norm_stopped_s_per_veh +2.338 [+0.330, +5.033]; max_wait_s +13.300 [+2.933, +26.333]; norm_crossed_per_min -1.314 [-2.214, -0.500]; box_jam_s +3.367 [-0.700, +8.633]
- **hi2: sched - ref**: J -0.063 [-0.326, +0.221]; norm_stopped_s_per_veh -0.037 [-0.244, +0.203]; max_wait_s -0.267 [-1.133, +0.733]; norm_crossed_per_min -0.129 [-0.357, +0.071]; box_jam_s -0.100 [-1.300, +1.000]
- **hi2: v4 - ref**: J -3.731 [-7.543, -0.693]; norm_stopped_s_per_veh -2.374 [-5.068, -0.350]; max_wait_s -13.567 [-26.600, -3.200]; norm_crossed_per_min +1.186 [+0.400, +2.029]; box_jam_s -3.467 [-8.833, +0.700]
- **heavy: sched - v4**: J -0.815 [-6.131, +4.676]; norm_stopped_s_per_veh -0.765 [-4.451, +3.163]; max_wait_s -0.500 [-16.533, +16.067]; norm_crossed_per_min -0.129 [-1.429, +1.157]; box_jam_s +6.000 [-5.867, +19.533]
- **heavy: sched - ref**: J -0.549 [-0.871, -0.282]; norm_stopped_s_per_veh -0.372 [-0.566, -0.186]; max_wait_s -1.767 [-3.300, -0.700]; norm_crossed_per_min +0.014 [-0.257, +0.300]; box_jam_s +0.433 [+0.000, +1.300]
- **heavy: v4 - ref**: J +0.266 [-5.158, +5.565]; norm_stopped_s_per_veh +0.393 [-3.460, +4.064]; max_wait_s -1.267 [-17.800, +15.033]; norm_crossed_per_min +0.143 [-1.086, +1.414]; box_jam_s -5.567 [-18.600, +6.167]

## Pre-registered criteria

- mod: upper bound of J (sched - v4) <= +0.5: **met** (upper bound +0.469)
- hi2: upper bound of J (sched - v4) <= +1.5: **NOT met** (upper bound +7.482)
- heavy: upper bound of J (sched - ref) <= +2.0: **met** (upper bound -0.282)

