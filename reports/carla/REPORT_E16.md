# E16 summary (stages N, F, T, D)

Stage status: {"N": "done", "F": "done", "T": "done", "D": "done"}

# Stage N - non-stationary demand (level busy, straight-only; mix shifts A0-heavy -> A1/A3-heavy at t=110 s; same total inflow)

Webster plans: average {'g0': 12.8, 'g1': 9.5}, time-of-day [[0.0, 24.1, 6.7], [110.0, 6.7, 16.0]]

| arm | runs | delay_ng mean | median | p90 | p95_ng | stuck/run | lock runs | undrained | switches/h | g_mean(fva) |
|---|---|---|---|---|---|---|---|---|---|---|
| va_g | 16 | 12.03 | 11.69 | 14.8 | 42.1 | 0.44 | 8 | 1 | 125 | - |
| fva | 16 | 11.90 | 11.15 | 14.5 | 44.1 | 0.56 | 6 | 3 | 128 | 0.96 |
| act_sb | 16 | 13.44 | 12.25 | 17.1 | 46.6 | 0.25 | 8 | 0 | 103 | - |
| v4 | 16 | 11.28 | 10.17 | 13.3 | 32.3 | 0.31 | 3 | 3 | 217 | - |
| webster_avg | 16 | 11.21 | 11.20 | 12.7 | 30.9 | 0.00 | 0 | 0 | 245 | - |
| webster_tod | 16 | 17.20 | 16.84 | 21.8 | 70.4 | 0.56 | 0 | 1 | 227 | - |

## Pre-declared primary contrasts (delay_ng_mean, paired; Holm over 3; X better when mean < 0 and Holm p < 0.05)

- **va_g - webster_avg**: mean +0.82 [-0.33, +1.88] | median +1.37 [-1.31, +2.16] | first better in 31% (n=16), p=0.9113, Holm p=0.9113 -> **not shown**
- **va_g - webster_tod**: mean -5.18 [-6.57, -3.94] | median -4.77 [-5.77, -3.20] | first better in 100% (n=16), p=0.0001, Holm p=0.0003 -> **supported**
- **fva - va_g**: mean -0.13 [-1.54, +1.61] | median -0.14 [-1.01, +0.00] | first better in 62% (n=16), p=0.4308, Holm p=0.8617 -> **not shown**

## Descriptive paired differences

- va_g - act_sb: mean -1.42 [-2.58, -0.34] | median -0.92 [-2.69, +0.32] | first better in 62% (n=16)
- va_g - v4: mean +0.75 [-0.36, +1.92] | median +1.05 [-0.89, +2.08] | first better in 38% (n=16)
- fva - act_sb: mean -1.54 [-2.92, -0.09] | median -1.30 [-3.64, +0.31] | first better in 69% (n=16)
- fva - webster_tod: mean -5.31 [-7.34, -2.83] | median -5.45 [-7.58, -3.54] | first better in 94% (n=16)
- webster_tod - webster_avg: mean +6.00 [+4.56, +7.64] | median +5.29 [+3.97, +7.03] | first better in 0% (n=16)


# Stage F - emergency vehicle at level busy (ambulance from 60 m at t=70 s, alternating A0 / A1; detection from the API; non-ambulance traffic is what delay_ng measures)

| arm | runs | delay_ng mean | median | p90 | p95_ng | stuck/run | lock runs | undrained | switches/h | EV crossed | EV stopped s (mean / median / max) | EV time to cross s | false preempt s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| va_g_em | 16 | 9.52 | 6.29 | 16.9 | 43.8 | 1.94 | 4 | 9 | 203 | 8/16 | 108.06 / 93.50 / 231.0 | 12.8 | 0.0 |
| va_g_fe | 16 | 9.87 | 5.61 | 19.4 | 44.9 | 2.06 | 4 | 8 | 200 | 8/16 | 108.19 / 93.50 / 231.0 | 13.4 | 0.0 |
| fva_fe | 16 | 8.93 | 6.29 | 14.2 | 42.6 | 1.88 | 2 | 9 | 202 | 8/16 | 107.88 / 92.00 / 231.0 | 12.2 | 0.0 |
| act_sb_em | 16 | 10.40 | 7.12 | 23.2 | 45.2 | 2.00 | 3 | 8 | 166 | 8/16 | 106.94 / 92.00 / 231.0 | 13.0 | 0.0 |
| fuzzy | 16 | 10.27 | 8.63 | 19.4 | 47.1 | 1.69 | 4 | 9 | 175 | 8/16 | 109.19 / 98.50 / 231.0 | 12.2 | 0.0 |
| preempt | 16 | 15.48 | 13.60 | 20.5 | 57.6 | 1.81 | 2 | 8 | 108 | 8/16 | 111.25 / 99.00 / 231.0 | 12.8 | 0.0 |

## Pre-declared primary contrasts (paired by seed)

- **va_g_fe - va_g_em, normal-traffic delay**: mean +0.34 [-0.26, +1.33] | median +0.00 [+0.00, +0.00] | first better in 19% (n=16), one-sided p=0.5583 -> benefit not shown
- **va_g_fe - va_g_em, ambulance stopped time**: mean +0.12 [+0.00, +0.38] | median +0.00 [+0.00, +0.00] | first better in 0% (n=16); non-inferiority margin +1.0 s -> non-inferior
- **fva_fe - va_g_em, normal-traffic delay**: mean -0.59 [-1.93, +0.34] | median -0.03 [-0.54, +0.25] | first better in 50% (n=16), one-sided p=0.2384 -> benefit not shown
- **fva_fe - va_g_em, ambulance stopped time**: mean -0.19 [-0.50, +0.00] | median +0.00 [+0.00, +0.00] | first better in 12% (n=16); non-inferiority margin +1.0 s -> non-inferior

(two benefit tests: Bonferroni alpha 0.025 each)

## Descriptive

- act_sb_em - va_g_em: delay mean +0.87 [-1.03, +2.69] | median +0.57 [-0.11, +1.94] | first better in 38% (n=16) | EV stopped mean -1.12 [-4.12, +0.88] | median +0.00 [+0.00, +0.00] | first better in 19% (n=16)
- fuzzy - va_g_em: delay mean +0.75 [-0.89, +2.31] | median +0.91 [-0.05, +2.54] | first better in 31% (n=16) | EV stopped mean +1.12 [-2.00, +4.75] | median +0.00 [+0.00, +0.00] | first better in 12% (n=16)
- preempt - va_g_em: delay mean +5.96 [+3.24, +8.33] | median +7.48 [+4.00, +9.02] | first better in 12% (n=16) | EV stopped mean +3.19 [-0.38, +9.38] | median +0.00 [+0.00, +0.00] | first better in 12% (n=16)


# Stage T - trust supervisor, safety shell, decision latency (level busy)

## T1 advance-detector blackouts (vehicles farther than 9 m: 100%% miss at 50-90 s, 80%% at 140-180 s; the stop-bar zone and the queue detector stay intact)

| arm | runs | delay_ng mean | median | p90 | p95_ng | stuck/run | lock runs | undrained | switches/h | trust | decision latency |
|---|---|---|---|---|---|---|---|---|---|---|---|
| va_g | 10 | 10.19 | 7.03 | 16.8 | 46.8 | 2.00 | 3 | 7 | 191 | - | p99 0.06 / max 0.4 ms (mean p50 0.03) |
| va_t | 10 | 10.92 | 7.03 | 17.1 | 53.3 | 2.30 | 3 | 7 | 197 | trust 1.00 / fallback 0.00 | p99 0.12 / max 0.9 ms (mean p50 0.05) |
| va_s | 10 | 11.06 | 8.40 | 17.1 | 55.5 | 2.30 | 3 | 6 | 200 | trust 0.99 / fallback 0.00 | p99 0.11 / max 0.4 ms (mean p50 0.05) |
| act_sb | 10 | 11.11 | 10.72 | 15.3 | 62.4 | 2.10 | 1 | 6 | 149 | - | p99 0.06 / max 0.4 ms (mean p50 0.03) |
| v4 | 10 | 11.06 | 10.54 | 17.6 | 42.1 | 1.80 | 4 | 6 | 261 | - | p99 0.05 / max 0.5 ms (mean p50 0.02) |

Pre-declared primary contrasts (delay_ng_mean, paired; Holm over 2): 

- **va_s - va_g (blackouts)**: mean +0.87 [-0.28, +2.57] | median +0.00 [+0.00, +1.37] | first better in 10% (n=10), p=0.8732, Holm p=1.0000 -> **not shown**
- **va_s - va_t (blackouts)**: mean +0.14 [-0.41, +0.83] | median +0.00 [+0.00, +0.01] | first better in 10% (n=10), p=0.7474, Holm p=1.0000 -> **not shown**

Descriptive: va_t - va_g: mean +0.73 [-0.01, +2.21] | median +0.00 [-0.01, +0.00] | first better in 20% (n=10); va_s - act_sb: mean -0.05 [-2.67, +2.53] | median +0.02 [-1.62, +1.66] | first better in 50% (n=10); va_s - v4: mean -0.00 [-2.68, +2.15] | median +1.35 [-2.45, +2.72] | first better in 30% (n=10); va_g - act_sb: mean -0.92 [-4.11, +2.45] | median +0.02 [-4.33, +1.66] | first better in 50% (n=10)

## T2 healthy sensors (cost of the supervisor)

| arm | runs | delay_ng mean | median | p90 | p95_ng | stuck/run | lock runs | undrained | switches/h | trust |
|---|---|---|---|---|---|---|---|---|---|---|
| va_g | 10 | 9.72 | 7.79 | 12.6 | 45.4 | 2.50 | 2 | 7 | 175 | - |
| va_t | 10 | 10.00 | 8.67 | 12.6 | 48.3 | 2.50 | 2 | 7 | 178 | trust 1.00 / fallback 0.00 |
| va_s | 10 | 9.72 | 7.79 | 12.6 | 45.4 | 2.50 | 2 | 7 | 175 | trust 1.00 / fallback 0.00 |

- va_s - va_g: mean +0.00 [+0.00, +0.00] | median +0.00 [+0.00, +0.00] | first better in 0% (n=10)
- va_t - va_g: mean +0.27 [+0.00, +0.82] | median +0.00 [+0.00, +0.00] | first better in 0% (n=10)

## T3 safety shell around va_g (faults injected into the controller: exception / 300 ms stall; deadline 150 ms)

| variant | runs | delay_ng mean | vs clean va_g (paired mean [CI]) | failovers/run | exceptions | deadline misses | violations (phase jump / short yellow / short green) | policy ms p99 / max |
|---|---|---|---|---|---|---|---|---|
| shell0 | 10 | 9.72 | +0.00 [+0.00, +0.00] | 0.0 | 0 | 0 | 0 / 0 / 0 | p99 0.07 / max 1.1 |
| shell2 | 10 | 9.27 | -0.45 [-1.80, +0.85] | 11.2 | 51 | 61 | 0 / 2 / 0 | p99 270.04 / max 300.1 |
| shell10 | 10 | 9.88 | +0.16 [-1.24, +1.89] | 59.3 | 320 | 273 | 0 / 6 / 3 | p99 300.04 / max 300.1 |

## T4 wall-clock cost per call inside the simulator (all runs of this stage; python on this laptop, not an embedded target)

| call | p99 / max |
|---|---|
| policy.step | p99 0.08 / max 0.9 ms (mean p50 0.03) |
| read_obs (API) | p99 4.75 / max 7.8 ms (mean p50 2.21) |


# Stage D - ByteTrack queue estimate (read-only, controller uses the API), straight-only, va_g

Per cell: mean of every numeric perception key the runner wrote (q_dev / attribution / tracker counters), the decision-time breakdown, and the delay of the API-driven controller as the reference.

## light / ClearNoon (n=6)
- delay_ng mean 2.12, lock runs 0, wall mean 223 s
- latency of the tracker call (ms): p99 171.40 / max 230.4 ms (mean p50 104.21); decision: p99 0.06 / max 0.1 ms (mean p50 0.03); read_obs: p99 3.27 / max 4.1 ms (mean p50 2.38)
- cnt_actor_mean: mean 3.840 (min 3.262, max 4.426)
- cnt_bias: mean 0.332 (min -0.054, max 0.645)
- cnt_frames: mean 1131.833 (min 1081.000, max 1196.000)
- cnt_id_ratio: mean 1.313 (min 1.269, max 1.412)
- cnt_ids_per_tracked_actor: mean 1.183 (min 1.145, max 1.212)
- cnt_mae: mean 0.476 (min 0.343, max 0.695)
- cnt_recall: mean 0.951 (min 0.890, max 0.979)
- cnt_reported_mean: mean 4.173 (min 3.623, max 5.019)
- cnt_unique_actors: mean 51.500 (min 43.000, max 64.000)
- cnt_unique_ids: mean 67.833 (min 55.000, max 88.000)
- cnt_unmatched_per_frame: mean 0.526 (min 0.390, max 0.837)
- det_amb_cls_frames: mean 0.000 (min 0.000, max 0.000)
- det_amb_emerg_frames: mean 0.000 (min 0.000, max 0.000)
- det_amb_found_frames: mean 0.000 (min 0.000, max 0.000)
- det_amb_vis_frames: mean 0.000 (min 0.000, max 0.000)
- det_ambig_emerg_n: mean 25.000 (min 13.000, max 47.000)
- det_car_as_emerg_n: mean 62.833 (min 40.000, max 112.000)
- det_conf_thr: mean 0.500 (min 0.500, max 0.500)
- det_fp_emerg_frames: mean 2.667 (min 0.000, max 7.000)
- det_fp_emerg_n: mean 2.667 (min 0.000, max 7.000)
- det_frames: mean 1280.833 (min 1230.000, max 1345.000)
- det_lag_max: mean 0.000 (min 0.000, max 0.000)
- det_ms_mean: mean 67.864 (min 65.193, max 69.824)
- qattr: {"m3_l5_t1_w7": {"steps": 225, "tp": 21, "dup": 0, "fp_slow": 3, "fp_other_app": 0, "fp_outside": 213, "fp_unmatched": 0, "fn": 31}, "m3_l5_t1_w3.5": {"steps": 225, "tp": 21, "dup": 0, "fp_slow": 3, "
- trk_fp_frames: mean 2.667 (min 0.000, max 7.000)
- trk_fp_max_age_s: mean 4.433 (min 0.000, max 26.600)
- trk_fp_tracks: mean 2.500 (min 0.000, max 6.000)
- trk_frames: mean 1280.833 (min 1230.000, max 1345.000)
- trk_id_switches_all: mean 24.667 (min 21.000, max 28.000)
- trk_id_switches_emerg: mean 0.000 (min 0.000, max 0.000)
- trk_stale_steps: mean 1.000 (min 1.000, max 1.000)

## light / Fog (n=6)
- delay_ng mean 2.12, lock runs 0, wall mean 217 s
- latency of the tracker call (ms): p99 165.82 / max 223.9 ms (mean p50 98.95); decision: p99 0.06 / max 1.5 ms (mean p50 0.03); read_obs: p99 3.30 / max 4.8 ms (mean p50 2.37)
- cnt_actor_mean: mean 3.840 (min 3.262, max 4.426)
- cnt_bias: mean 0.221 (min -0.405, max 1.548)
- cnt_frames: mean 1131.833 (min 1081.000, max 1196.000)
- cnt_id_ratio: mean 1.859 (min 1.764, max 1.932)
- cnt_ids_per_tracked_actor: mean 1.651 (min 1.556, max 1.765)
- cnt_mae: mean 0.757 (min 0.409, max 1.603)
- cnt_recall: mean 0.832 (min 0.733, max 0.874)
- cnt_reported_mean: mean 4.061 (min 3.083, max 5.120)
- cnt_unique_actors: mean 51.500 (min 43.000, max 64.000)
- cnt_unique_ids: mean 95.333 (min 83.000, max 114.000)
- cnt_unmatched_per_frame: mean 0.865 (min 0.272, max 2.103)
- det_amb_cls_frames: mean 0.000 (min 0.000, max 0.000)
- det_amb_emerg_frames: mean 0.000 (min 0.000, max 0.000)
- det_amb_found_frames: mean 0.000 (min 0.000, max 0.000)
- det_amb_vis_frames: mean 0.000 (min 0.000, max 0.000)
- det_ambig_emerg_n: mean 36.833 (min 20.000, max 70.000)
- det_car_as_emerg_n: mean 132.500 (min 90.000, max 202.000)
- det_conf_thr: mean 0.500 (min 0.500, max 0.500)
- det_fp_emerg_frames: mean 3.500 (min 1.000, max 7.000)
- det_fp_emerg_n: mean 3.500 (min 1.000, max 7.000)
- det_frames: mean 1280.833 (min 1230.000, max 1345.000)
- det_lag_max: mean 0.000 (min 0.000, max 0.000)
- det_ms_mean: mean 66.796 (min 64.827, max 68.343)
- qattr: {"m3_l5_t1_w7": {"steps": 225, "tp": 19, "dup": 0, "fp_slow": 2, "fp_other_app": 0, "fp_outside": 213, "fp_unmatched": 419, "fn": 33}, "m3_l5_t1_w3.5": {"steps": 225, "tp": 19, "dup": 0, "fp_slow": 2,
- trk_fp_frames: mean 3.500 (min 1.000, max 7.000)
- trk_fp_max_age_s: mean 0.000 (min 0.000, max 0.000)
- trk_fp_tracks: mean 3.500 (min 1.000, max 7.000)
- trk_frames: mean 1280.833 (min 1230.000, max 1345.000)
- trk_id_switches_all: mean 69.500 (min 66.000, max 72.000)
- trk_id_switches_emerg: mean 0.000 (min 0.000, max 0.000)
- trk_stale_steps: mean 1.000 (min 1.000, max 1.000)

## busy / ClearNoon (n=6)
- delay_ng mean 11.01, lock runs 1, wall mean 317 s
- latency of the tracker call (ms): p99 174.44 / max 624.6 ms (mean p50 108.82); decision: p99 0.06 / max 0.1 ms (mean p50 0.03); read_obs: p99 4.87 / max 7.3 ms (mean p50 2.65)
- cnt_actor_mean: mean 8.748 (min 6.044, max 14.402)
- cnt_bias: mean 0.728 (min 0.049, max 1.455)
- cnt_frames: mean 1385.167 (min 1141.000, max 1501.000)
- cnt_id_ratio: mean 1.536 (min 1.430, max 1.780)
- cnt_ids_per_tracked_actor: mean 1.352 (min 1.215, max 1.598)
- cnt_mae: mean 1.057 (min 0.786, max 1.482)
- cnt_recall: mean 0.938 (min 0.897, max 0.977)
- cnt_reported_mean: mean 9.476 (min 6.714, max 14.628)
- cnt_unique_actors: mean 82.333 (min 74.000, max 90.000)
- cnt_unique_ids: mean 126.667 (min 107.000, max 146.000)
- cnt_unmatched_per_frame: mean 1.333 (min 0.720, max 1.953)
- det_amb_cls_frames: mean 0.000 (min 0.000, max 0.000)
- det_amb_emerg_frames: mean 0.000 (min 0.000, max 0.000)
- det_amb_found_frames: mean 0.000 (min 0.000, max 0.000)
- det_amb_vis_frames: mean 0.000 (min 0.000, max 0.000)
- det_ambig_emerg_n: mean 105.167 (min 30.000, max 222.000)
- det_car_as_emerg_n: mean 277.000 (min 123.000, max 762.000)
- det_conf_thr: mean 0.500 (min 0.500, max 0.500)
- det_fp_emerg_frames: mean 7.500 (min 3.000, max 14.000)
- det_fp_emerg_n: mean 7.667 (min 3.000, max 14.000)
- det_frames: mean 1534.167 (min 1290.000, max 1650.000)
- det_lag_max: mean 0.000 (min 0.000, max 0.000)
- det_ms_mean: mean 67.572 (min 66.497, max 68.981)
- qattr: {"m3_l5_t1_w7": {"steps": 300, "tp": 285, "dup": 0, "fp_slow": 22, "fp_other_app": 0, "fp_outside": 374, "fp_unmatched": 4, "fn": 173}, "m3_l5_t1_w3.5": {"steps": 300, "tp": 285, "dup": 0, "fp_slow": 
- trk_fp_frames: mean 7.500 (min 3.000, max 14.000)
- trk_fp_max_age_s: mean 3.867 (min 0.000, max 21.600)
- trk_fp_tracks: mean 5.333 (min 3.000, max 7.000)
- trk_frames: mean 1534.167 (min 1290.000, max 1650.000)
- trk_id_switches_all: mean 132.833 (min 59.000, max 398.000)
- trk_id_switches_emerg: mean 0.000 (min 0.000, max 0.000)
- trk_stale_steps: mean 1.000 (min 1.000, max 1.000)

## busy / Fog (n=6)
- delay_ng mean 11.01, lock runs 1, wall mean 313 s
- latency of the tracker call (ms): p99 170.40 / max 205.4 ms (mean p50 106.04); decision: p99 0.06 / max 0.1 ms (mean p50 0.03); read_obs: p99 5.17 / max 19.4 ms (mean p50 2.58)
- cnt_actor_mean: mean 8.748 (min 6.044, max 14.402)
- cnt_bias: mean -0.930 (min -3.573, max 1.036)
- cnt_frames: mean 1385.167 (min 1141.000, max 1501.000)
- cnt_id_ratio: mean 1.995 (min 1.854, max 2.171)
- cnt_ids_per_tracked_actor: mean 1.837 (min 1.730, max 1.988)
- cnt_mae: mean 1.787 (min 1.227, max 3.618)
- cnt_recall: mean 0.722 (min 0.654, max 0.757)
- cnt_reported_mean: mean 7.818 (min 5.733, max 10.829)
- cnt_unique_actors: mean 82.333 (min 74.000, max 90.000)
- cnt_unique_ids: mean 164.333 (min 140.000, max 178.000)
- cnt_unmatched_per_frame: mean 1.565 (min 0.710, max 2.850)
- det_amb_cls_frames: mean 0.000 (min 0.000, max 0.000)
- det_amb_emerg_frames: mean 0.000 (min 0.000, max 0.000)
- det_amb_found_frames: mean 0.000 (min 0.000, max 0.000)
- det_amb_vis_frames: mean 0.000 (min 0.000, max 0.000)
- det_ambig_emerg_n: mean 182.167 (min 62.000, max 474.000)
- det_car_as_emerg_n: mean 214.167 (min 166.000, max 239.000)
- det_conf_thr: mean 0.500 (min 0.500, max 0.500)
- det_fp_emerg_frames: mean 5.500 (min 1.000, max 10.000)
- det_fp_emerg_n: mean 5.500 (min 1.000, max 10.000)
- det_frames: mean 1534.167 (min 1290.000, max 1650.000)
- det_lag_max: mean 0.000 (min 0.000, max 0.000)
- det_ms_mean: mean 67.211 (min 65.555, max 68.190)
- qattr: {"m3_l5_t1_w7": {"steps": 300, "tp": 177, "dup": 0, "fp_slow": 9, "fp_other_app": 0, "fp_outside": 282, "fp_unmatched": 402, "fn": 281}, "m3_l5_t1_w3.5": {"steps": 300, "tp": 177, "dup": 0, "fp_slow":
- trk_fp_frames: mean 5.500 (min 1.000, max 10.000)
- trk_fp_max_age_s: mean 1.233 (min 0.000, max 7.400)
- trk_fp_tracks: mean 5.167 (min 1.000, max 10.000)
- trk_frames: mean 1534.167 (min 1290.000, max 1650.000)
- trk_id_switches_all: mean 206.333 (min 145.000, max 298.000)
- trk_id_switches_emerg: mean 0.000 (min 0.000, max 0.000)
- trk_stale_steps: mean 1.000 (min 1.000, max 1.000)



