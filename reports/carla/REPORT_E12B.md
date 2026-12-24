# E12b - tracker-based queue estimate of A0: lateral-tolerance fix and attribution (CARLA)

Generated 2026-12-14 14:11. protocol_e12b.json sha256 83f2998518af... Development seeds 3800-3809 (mod and heavy, ClearNoon, estimates recorded, not fed). Chosen variant **m3_l5_t1_w3.5**. Gate (MAE <= 0.50, |bias| <= 0.25, r >= 0.70): **PASSED**.

## Development: variants (A0 queue, estimate - API, vehicles; pooled over mod and heavy)

| variant | steps | MAE | bias | RMSE | Pearson r | mean API | mean estimate |
|---|---|---|---|---|---|---|---|
| m3_l5_t1_w7 | 2800 | 1.434 | +1.157 | 1.651 | 0.778 | 0.89 | 2.05 |
| m3_l5_t1_w3.5 (chosen) | 2800 | 0.300 | -0.160 | 0.664 | 0.936 | 0.89 | 0.73 |
| m3_l5_t1_w2.5 | 2800 | 0.300 | -0.160 | 0.664 | 0.936 | 0.89 | 0.73 |
| m5_l10_t1_w7 | 2800 | 1.408 | +1.080 | 1.628 | 0.759 | 0.89 | 1.97 |
| m5_l10_t1_w3.5 | 2800 | 0.322 | -0.211 | 0.719 | 0.927 | 0.89 | 0.68 |
| m5_l10_t1_w2.5 | 2800 | 0.322 | -0.211 | 0.719 | 0.927 | 0.89 | 0.68 |
| m5_l10_t0.6_w7 | 2800 | 1.384 | +1.050 | 1.605 | 0.760 | 0.89 | 1.94 |
| m5_l10_t0.6_w3.5 | 2800 | 0.322 | -0.219 | 0.723 | 0.927 | 0.89 | 0.67 |
| m5_l10_t0.6_w2.5 | 2800 | 0.322 | -0.219 | 0.723 | 0.927 | 0.89 | 0.67 |

## Chosen variant by level

| level | steps | MAE | bias | RMSE | Pearson r | mean API | mean estimate |
|---|---|---|---|---|---|---|---|
| mod | 1400 | 0.199 | -0.112 | 0.518 | 0.920 | 0.61 | 0.50 |
| heavy | 1400 | 0.401 | -0.209 | 0.783 | 0.940 | 1.18 | 0.97 |

## Attribution of counted tracks (per control step, pooled over development runs; bias = dup + fp_* - fn)

| variant | steps | tp | dup | fp_slow (A0, moving) | fp_other_app | fp_outside (not on an approach) | fp_unmatched (ghost) | fn (queue actor not counted) |
|---|---|---|---|---|---|---|---|---|
| m5_l10_t1_w7 | 2800 | 0.635 | 0.000 | 0.019 | 0.000 | 1.275 | 0.045 | 0.407 |
| m3_l5_t1_w3.5 | 2800 | 0.672 | 0.000 | 0.029 | 0.000 | 0.000 | 0.033 | 0.370 |

## Test cells (means over runs; fresh seeds 3900-3929)

| cell | arm | runs | J | norm_stopped | max_wait | crossed/min | box_jam_s | gridlock runs | amb crossed | ID switches (all) |
|---|---|---|---|---|---|---|---|---|---|---|
| mod/ClearNoon | api | 30 | 4.07 | 2.74 | 13.3 | 7.16 | 0.0 | 0 | 30 | - |
| mod/ClearNoon | trkq | 30 | 5.67 | 3.44 | 22.2 | 6.99 | 0.0 | 0 | 29 | 15.8 |
| heavy/ClearNoon | api | 30 | 11.85 | 8.00 | 38.5 | 12.59 | 23.3 | 8 | 24 | - |
| heavy/ClearNoon | trkq | 30 | 11.89 | 7.81 | 40.8 | 12.46 | 20.5 | 8 | 24 | 52.2 |
| mod/Fog | api | 30 | 4.07 | 2.74 | 13.3 | 7.16 | 0.0 | 0 | 30 | - |
| mod/Fog | trkq | 30 | 6.80 | 4.12 | 26.8 | 6.94 | 0.0 | 0 | 30 | 55.5 |

## Queue accuracy of the chosen variant in the test cells

| cell | steps | MAE | bias | RMSE | Pearson r | mean API | mean estimate |
|---|---|---|---|---|---|---|---|
| mod/ClearNoon | 4200 | 0.256 | -0.200 | 0.571 | 0.662 | 0.37 | 0.17 |
| heavy/ClearNoon | 4200 | 0.467 | -0.311 | 0.876 | 0.933 | 1.38 | 1.07 |
| mod/Fog | 4200 | 0.395 | -0.353 | 0.799 | 0.500 | 0.48 | 0.12 |

## Paired trkq - api (mean [95% bootstrap])

- **mod/ClearNoon**: J +1.598 [+0.749, +2.535]; norm_stopped_s_per_veh +0.702 [+0.281, +1.181]; max_wait_s +8.967 [+4.333, +14.167]; norm_crossed_per_min -0.171 [-0.429, +0.071]; box_jam_s +0.000 [+0.000, +0.000]
- **heavy/ClearNoon**: J +0.040 [-0.585, +0.676]; norm_stopped_s_per_veh -0.190 [-0.703, +0.286]; max_wait_s +2.300 [+0.267, +4.733]; norm_crossed_per_min -0.129 [-0.443, +0.171]; box_jam_s -2.833 [-10.267, +3.867]
- **mod/Fog**: J +2.735 [+1.714, +3.909]; norm_stopped_s_per_veh +1.385 [+0.782, +2.058]; max_wait_s +13.500 [+8.467, +18.933]; norm_crossed_per_min -0.214 [-0.471, +0.057]; box_jam_s +0.000 [+0.000, +0.000]

## Pre-registered no-harm criterion

- mod/ClearNoon: upper bound of J (trkq - api) <= +0.5: **NOT met** (upper bound +2.535)

