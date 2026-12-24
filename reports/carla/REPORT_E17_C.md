# Stage C - camera lists in the control loop (va_g mg20 {"max_green": 20.0}; camera approach A0 from ByteTrack ground-plane tracks, other approaches API; straight-only)

| level | weather | n | delay_ng API | delay_ng camera | camera - API (mean [CI] / median) | listed vehicles A0 cam / API | count MAE | stopped count equal | tracker p99 ms | lock runs API / cam |
|---|---|---|---|---|---|---|---|---|---|---|
| light | ClearNoon | 6 | 2.74 | 2.87 | +0.13 [-0.02, +0.29] / +0.03 | 1.61 / 1.76 | 0.33 | 0.80 | 161 | 0 / 0 |
| light | Fog | 6 | 2.74 | 2.90 | +0.16 [-0.05, +0.34] / +0.20 | 1.20 / 1.84 | 0.78 | 0.71 | 162 | 0 / 0 |
| busy | ClearNoon | 6 | 5.23 | 5.71 | +0.48 [-0.09, +1.06] / +0.19 | 2.66 / 2.94 | 0.49 | 0.64 | 204 | 1 / 1 |
| busy | Fog | 6 | 5.23 | 7.81 | +2.58 [+0.68, +5.99] / +1.07 | 2.03 / 3.35 | 1.45 | 0.58 | 165 | 1 / 0 |

Pooled over all cells (paired, n=24): camera - API mean +0.84 [+0.24, +1.82] | median +0.26 [+0.10, +0.72] | first better in 21% (n=24)

(descriptive; the camera sees only A0; ground-plane tracks from the simulator camera, detector fine-tuned on CARLA images)
