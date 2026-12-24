# Stage Cam4 - 100% ZERO-API 4-camera ByteTrack closed-loop (device=0, A0-A3 arr/queue/wait_s from cameras)

| level | weather | n | delay_ng API | delay_ng 4-CAM | 4-CAM - API (mean [CI]) | q_MAE | arr_MAE | stop_recall | trk_4cam p99 ms | lock API/CAM |
|---|---|---|---|---|---|---|---|---|---|---|
| light | ClearNoon | 4 | 2.41 | 2.97 | +0.56 [+0.28, +0.87] | 0.10 | 0.21 | 0.44 | 349 | 0 / 0 |
| light | Fog | 4 | 2.41 | 3.79 | +1.38 [+0.58, +2.04] | 0.16 | 0.37 | 0.26 | 341 | 0 / 0 |
| busy | ClearNoon | 4 | 6.16 | 6.42 | +0.27 [-1.53, +2.32] | 0.22 | 0.34 | 0.54 | 406 | 0 / 1 |
| busy | Fog | 4 | 6.16 | 7.65 | +1.49 [-0.74, +3.72] | 0.33 | 0.58 | 0.44 | 384 | 0 / 1 |

Pooled over all cells (n=16): 4-CAM - API mean +0.93 [+0.12, +1.72] | median +0.68 [+0.06, +1.71] | first better in 25% (n=16)
