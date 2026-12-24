# E17 summary (stages A tuning, B confirmation, C camera lists)

Stage status: {"A": "done", "B": "done", "C": "done"}

# Stage A - tuning of va_g on dev seeds 7500-7507 (level busy, straight-only)

| config | override | mean delay_ng (both scenarios) | stat | nsd | lock runs (stat / nsd) | p95_ng (stat / nsd) |
|---|---|---|---|---|---|---|
| base | {} | 11.37 | 8.90 | 13.85 | 0 / 3 | 39.2 / 50.4 |
| mg45 | {"max_green": 45.0} | 10.79 | 8.66 | 12.92 | 0 / 3 | 38.2 / 39.6 |
| mg30 | {"max_green": 30.0} | 9.12 | 6.72 | 11.52 | 1 / 0 | 28.9 / 36.9 |
| mg20 | {"max_green": 20.0} | 8.25 | 5.40 | 11.10 | 0 / 0 | 19.6 / 37.0 |
| mg30p2 | {"max_green": 30.0, "passage": 2.0} | 8.74 | 5.71 | 11.76 | 0 / 1 | 23.1 / 42.2 |

**Chosen (lowest mean delay_ng): mg20 {"max_green": 20.0}**



# Stage B - confirmation on fresh seeds 7600-7615; tuned va_g = mg20 {"max_green": 20.0}

## stationary busy

| arm | runs | delay_ng mean | median | p90 | p95_ng | stuck/run | lock runs | undrained | switches/h |
|---|---|---|---|---|---|---|---|---|---|
| tuned | 16 | 5.07 | 4.62 | 6.7 | 18.0 | 0.50 | 2 | 3 | 212 |
| base | 16 | 6.60 | 6.25 | 9.9 | 29.9 | 1.25 | 1 | 9 | 201 |
| act_sb | 16 | 9.53 | 9.05 | 13.9 | 44.9 | 1.88 | 3 | 8 | 172 |
| v4 | 16 | 7.01 | 6.25 | 10.7 | 21.0 | 0.75 | 2 | 7 | 261 |
| webster_avg | 16 | 6.75 | 6.32 | 8.3 | 21.1 | 0.12 | 1 | 10 | 238 |

## non-stationary demand

| arm | runs | delay_ng mean | median | p90 | p95_ng | stuck/run | lock runs | undrained | switches/h |
|---|---|---|---|---|---|---|---|---|---|
| tuned | 16 | 10.67 | 10.84 | 13.4 | 39.8 | 1.00 | 3 | 3 | 167 |
| base | 16 | 12.21 | 12.33 | 15.0 | 41.9 | 1.12 | 6 | 4 | 105 |
| act_sb | 16 | 13.19 | 13.04 | 17.5 | 45.9 | 1.06 | 5 | 3 | 86 |
| v4 | 16 | 12.66 | 12.67 | 14.3 | 37.4 | 1.19 | 3 | 8 | 196 |
| webster_avg | 16 | 11.46 | 11.00 | 13.8 | 33.8 | 0.00 | 1 | 4 | 241 |

## Pre-declared primary contrasts (delay_ng_mean, paired; Holm over 4; X better when mean < 0 and Holm p < 0.05)

- **tuned - webster_avg (nsd)**: mean -0.78 [-1.57, +0.11] | median -0.78 [-1.93, -0.01] | first better in 75% (n=16), p=0.0475, Holm p=0.0475 -> **supported**
- **tuned - act_sb (stat)**: mean -4.46 [-7.44, -2.22] | median -2.88 [-6.27, -1.04] | first better in 88% (n=16), p=0.0001, Holm p=0.0004 -> **supported**
- **tuned - v4 (nsd)**: mean -1.99 [-3.03, -0.93] | median -2.33 [-3.70, +0.48] | first better in 69% (n=16), p=0.0015, Holm p=0.0030 -> **supported**
- **tuned - v4 (stat)**: mean -1.93 [-2.95, -1.00] | median -1.53 [-2.69, -1.08] | first better in 81% (n=16), p=0.0006, Holm p=0.0019 -> **supported**

## Descriptive

- tuned - base (stat): mean -1.53 [-2.62, -0.58] | median -0.61 [-2.63, +0.00] | first better in 69% (n=16)
- tuned - base (nsd): mean -1.54 [-2.51, -0.53] | median -1.82 [-2.57, -0.13] | first better in 75% (n=16)
- tuned - webster_avg (stat): mean -1.68 [-2.13, -1.16] | median -1.94 [-2.31, -1.33] | first better in 88% (n=16)
- tuned - act_sb (nsd): mean -2.52 [-3.82, -1.36] | median -1.95 [-3.83, -0.59] | first better in 94% (n=16)


# Stage C - camera lists in the control loop (va_g mg20 {"max_green": 20.0}; camera approach A0 from ByteTrack ground-plane tracks, other approaches API; straight-only)

| level | weather | n | delay_ng API | delay_ng camera | camera - API (mean [CI] / median) | listed vehicles A0 cam / API | count MAE | stopped count equal | tracker p99 ms | lock runs API / cam |
|---|---|---|---|---|---|---|---|---|---|---|
| light | ClearNoon | 6 | 2.74 | 2.87 | +0.13 [-0.02, +0.29] / +0.03 | 1.61 / 1.76 | 0.33 | 0.80 | 161 | 0 / 0 |
| light | Fog | 6 | 2.74 | 2.90 | +0.16 [-0.05, +0.34] / +0.20 | 1.20 / 1.84 | 0.78 | 0.71 | 162 | 0 / 0 |
| busy | ClearNoon | 6 | 5.23 | 5.71 | +0.48 [-0.09, +1.06] / +0.19 | 2.66 / 2.94 | 0.49 | 0.64 | 204 | 1 / 1 |
| busy | Fog | 6 | 5.23 | 7.81 | +2.58 [+0.68, +5.99] / +1.07 | 2.03 / 3.35 | 1.45 | 0.58 | 165 | 1 / 0 |

Pooled over all cells (paired, n=24): camera - API mean +0.84 [+0.24, +1.82] | median +0.26 [+0.10, +0.72] | first better in 21% (n=24)

(descriptive; the camera sees only A0; ground-plane tracks from the simulator camera, detector fine-tuned on CARLA images)


