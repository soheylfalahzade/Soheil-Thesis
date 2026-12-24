# E12 - queue of approach A0 from ByteTrack output, fed to the controller (CARLA)

Generated 2026-12-13 08:01. protocol_e12.json sha256 eca07f0e73e7... selected variant **m5_l10_t1** (development seeds 3700-3709, pooled MAE vs API queue). Test seeds 3600-3629. Only A0 is estimated; other approaches come from the API.

## Development: estimator variants (A0 queue, estimate - API; both in vehicles)

| variant | steps | MAE | bias | RMSE | Pearson r | mean API | mean estimate |
|---|---|---|---|---|---|---|---|
| m3_l5_t1 | 2800 | 1.097 | +0.907 | 1.406 | 0.742 | 0.67 | 1.58 |
| m3_l5_t1.5 | 2800 | 1.110 | +0.926 | 1.420 | 0.743 | 0.67 | 1.60 |
| m3_l5_t2.5 | 2800 | 1.141 | +0.973 | 1.456 | 0.744 | 0.67 | 1.65 |
| m5_l10_t1 (selected) | 2800 | 1.066 | +0.833 | 1.375 | 0.720 | 0.67 | 1.51 |
| m5_l10_t1.5 | 2800 | 1.073 | +0.847 | 1.380 | 0.722 | 0.67 | 1.52 |
| m5_l10_t2.5 | 2800 | 1.082 | +0.866 | 1.388 | 0.727 | 0.67 | 1.54 |

## Test cells (means over runs)

| cell | arm | runs | J | norm_stopped | max_wait | crossed/min | box_jam_s | gridlock runs | amb crossed | ID switches (all) | steps with replaced queue |
|---|---|---|---|---|---|---|---|---|---|---|---|
| mod/ClearNoon | api | 30 | 4.28 | 2.92 | 13.7 | 7.01 | 0.0 | 0 | 30 | - | - |
| mod/ClearNoon | trkq | 30 | 7.46 | 4.57 | 28.9 | 7.14 | 0.0 | 0 | 30 | 11.5 | 159 |
| heavy/ClearNoon | api | 30 | 8.01 | 4.95 | 30.6 | 13.50 | 15.1 | 5 | 26 | - | - |
| heavy/ClearNoon | trkq | 30 | 10.07 | 5.90 | 41.7 | 12.84 | 15.6 | 6 | 25 | 40.2 | 159 |
| mod/Fog | api | 30 | 4.28 | 2.92 | 13.7 | 7.01 | 0.0 | 0 | 30 | - | - |
| mod/Fog | trkq | 30 | 7.49 | 4.53 | 29.6 | 7.11 | 0.0 | 0 | 30 | 49.8 | 159 |

## Queue accuracy of the selected variant in the test cells (A0, estimate - API)

| cell | steps | MAE | bias | RMSE | Pearson r | mean API | mean estimate |
|---|---|---|---|---|---|---|---|
| mod/ClearNoon | 4200 | 1.003 | +0.755 | 1.212 | 0.058 | 0.29 | 1.04 |
| heavy/ClearNoon | 4200 | 1.475 | +1.279 | 1.789 | 0.497 | 0.67 | 1.95 |
| mod/Fog | 4200 | 0.954 | +0.605 | 1.171 | -0.065 | 0.31 | 0.91 |

## Paired trkq - api (mean [95% bootstrap])

- **mod/ClearNoon**: J +3.173 [+2.406, +3.944]; norm_stopped_s_per_veh +1.653 [+1.155, +2.137]; max_wait_s +15.200 [+11.233, +19.433]; norm_crossed_per_min +0.129 [-0.200, +0.429]; box_jam_s +0.000 [+0.000, +0.000]
- **heavy/ClearNoon**: J +2.051 [+1.083, +2.858]; norm_stopped_s_per_veh +0.944 [+0.248, +1.539]; max_wait_s +11.067 [+7.233, +14.700]; norm_crossed_per_min -0.657 [-1.029, -0.286]; box_jam_s +0.433 [-2.433, +3.233]
- **mod/Fog**: J +3.208 [+2.427, +4.032]; norm_stopped_s_per_veh +1.618 [+1.138, +2.116]; max_wait_s +15.900 [+11.633, +20.200]; norm_crossed_per_min +0.100 [-0.257, +0.443]; box_jam_s +0.000 [+0.000, +0.000]

## Pre-registered no-harm criterion

- mod/ClearNoon: upper bound of J (trkq - api) <= +0.5: **NOT met** (upper bound +3.944)

