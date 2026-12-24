# E18 summary (T3b strict shell, T1b full blackout, Fb clean EV & 2-EV, Cam4 ZERO-API 4-camera)

Status: {"T3b": {"state": "done", "at": "2026-12-23 00:10:57"}, "T1b": {"state": "done", "at": "2026-12-23 08:12:42"}, "Fb": {"state": "done", "at": "2026-12-23 10:42:11"}, "Cam4": {"state": "done", "at": "2026-12-23 15:56:24"}}

# Stage T3b - strict SafetyShell (rollback + independent L0 gate, busy, seeds 8000-8009)

| variant | n | delay_ng mean | failovers/run | exc | dl_miss | violations (jump/short_y/short_g) |
|---|---|---|---|---|---|---|
| shell0 | 10 | 4.55 | 0.0 | 0 | 0 | 0 / 0 / 0 |
| shell2 | 10 | 4.71 | 10.7 | 56 | 51 | 0 / 0 / 0 |
| shell10 | 10 | 4.65 | 53.0 | 289 | 241 | 0 / 0 / 0 |


# Stage T1b - full-approach blackout TrustVA (min_d=0.0, busy, seeds 8100-8111)

| arm | n | delay_ng mean | median | p95_ng | lock | trust_mean | fallback_share |
|---|---|---|---|---|---|---|---|
| va_g | 11 | 9.02 | 8.56 | 41.8 | 0 | - | - |
| va_t | 12 | 7.15 | 6.46 | 33.2 | 0 | 0.63 | 0.37 |
| va_s | 12 | 7.07 | 6.21 | 32.3 | 0 | 0.66 | 0.34 |
| act_sb | 12 | 12.33 | 11.35 | 53.2 | 1 | - | - |

- va_s - va_g: mean -2.01 [-2.75, -1.30] | median -2.22 [-2.53, -0.54] | first better in 100% (n=11)
- va_s - va_t: mean -0.08 [-0.31, +0.14] | median +0.00 [-0.30, +0.12] | first better in 42% (n=12)
- va_t - va_g: mean -1.90 [-2.50, -1.30] | median -2.12 [-2.60, -1.17] | first better in 100% (n=11)
- va_s - act_sb: mean -5.26 [-6.40, -4.28] | median -4.85 [-5.97, -3.68] | first better in 100% (n=12)


# Stage Fb - clean emergency scenarios (probe distances: {'A0': 45, 'A1': 60})

## Fb1: Single EV (busy, seeds 8200-8209)

| arm | n | crossed | EV stop mean/med | EV cross s | delay_ng mean | lock |
|---|---|---|---|---|---|---|
| va_g_em | 10 | 10/10 | 2.20 / 2.0 | 11.6 | 9.67 | 1 |
| va_g_fe | 10 | 10/10 | 2.20 / 2.0 | 11.7 | 9.73 | 1 |
| fva_fe | 10 | 10/10 | 2.30 / 2.0 | 11.9 | 9.25 | 0 |
| act_sb_em | 10 | 10/10 | 2.20 / 2.0 | 12.3 | 11.48 | 0 |
| preempt | 10 | 10/10 | 3.50 / 2.0 | 13.9 | 13.62 | 1 |

- va_g_fe - va_g_em (delay): mean +0.06 [-0.05, +0.21] | median +0.00 [+0.00, +0.01] | first better in 10% (n=10) | (EV stop): mean +0.00 [+0.00, +0.00] | median +0.00 [+0.00, +0.00] | first better in 0% (n=10)
- fva_fe - va_g_em (delay): mean -0.42 [-2.40, +1.32] | median +0.04 [-1.76, +1.85] | first better in 40% (n=10) | (EV stop): mean +0.10 [+0.00, +0.30] | median +0.00 [+0.00, +0.00] | first better in 0% (n=10)
- fva_fe - preempt (delay): mean -4.37 [-7.23, -1.84] | median -4.33 [-6.18, -1.69] | first better in 90% (n=10) | (EV stop): mean -1.20 [-2.70, +0.10] | median +0.00 [-2.50, +0.00] | first better in 30% (n=10)

## Fb2: Two opposing EVs (A0+A1 simultaneously, light, seeds 8250-8257)

| arm | n | both crossed | EV sum stop | EV gap | delay_ng mean |
|---|---|---|---|---|---|
| fuzzy | 8 | 8/8 | 10.38 | 6.38 | 4.81 |
| va_g_em | 8 | 8/8 | 10.38 | 5.12 | 2.69 |
| va_g_fe | 8 | 8/8 | 10.38 | 5.12 | 2.69 |
| fva_fe | 8 | 8/8 | 10.75 | 5.50 | 2.50 |
| preempt | 8 | 8/8 | 11.88 | 6.62 | 8.01 |


# Stage Cam4 - 100% ZERO-API 4-camera ByteTrack closed-loop (device=0, A0-A3 arr/queue/wait_s from cameras)

| level | weather | n | delay_ng API | delay_ng 4-CAM | 4-CAM - API (mean [CI]) | q_MAE | arr_MAE | stop_recall | trk_4cam p99 ms | lock API/CAM |
|---|---|---|---|---|---|---|---|---|---|---|
| light | ClearNoon | 4 | 2.41 | 2.97 | +0.56 [+0.28, +0.87] | 0.10 | 0.21 | 0.44 | 349 | 0 / 0 |
| light | Fog | 4 | 2.41 | 3.79 | +1.38 [+0.58, +2.04] | 0.16 | 0.37 | 0.26 | 341 | 0 / 0 |
| busy | ClearNoon | 4 | 6.16 | 6.42 | +0.27 [-1.53, +2.32] | 0.22 | 0.34 | 0.54 | 406 | 0 / 1 |
| busy | Fog | 4 | 6.16 | 7.65 | +1.49 [-0.74, +3.72] | 0.33 | 0.58 | 0.44 | 384 | 0 / 1 |

Pooled over all cells (n=16): 4-CAM - API mean +0.93 [+0.12, +1.72] | median +0.68 [+0.06, +1.71] | first better in 25% (n=16)


