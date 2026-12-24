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
