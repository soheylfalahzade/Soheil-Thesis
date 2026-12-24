# T4 - real tracker (ByteTrack) in the CARLA hybrid loop

Generated 2026-12-09 01:44. protocol_t4.json sha256 3a780e244fac... Seeds 3000-3019. Oracle parts: lane/distance/speed from the overlapping actor; camera on approach A0 only.

## ClearNoon

| mode | runs | emergency ever reported | amb_stopped_s | amb_time_to_cross_s | det_first_vis_t | det_first_emerg_t | detect_delay_s | trk_emerg_age_at_first_s | trk_id_switches_emerg | trk_id_switches_all | trk_fp_tracks | trk_fp_max_age_s | det_fp_emerg_frames | det_ms_mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| oracle | 20 | 20 | 2.40 | 8.75 | 72.55 | 72.55 | 0.00 | - | - | - | - | - | 0.20 | 61.06 |
| trk5 | 20 | 20 | 2.45 | 8.85 | 72.75 | 72.95 | 0.20 | 0.00 | 0.00 | 12.25 | 1.15 | 0.11 | 1.65 | 62.24 |
| trk10 | 20 | 20 | 2.45 | 8.85 | 72.65 | 72.75 | 0.09 | 0.10 | 0.10 | 18.55 | 1.85 | 0.29 | 4.05 | 61.54 |

Paired difference trk5 - oracle: amb_stopped_s +0.05 [+0.00, +0.15] (n=20); amb_time_to_cross_s +0.10 [+0.00, +0.30] (n=20); detect_delay_s +0.20 [+0.20, +0.20] (n=20)

Paired difference trk10 - oracle: amb_stopped_s +0.05 [+0.00, +0.15] (n=20); amb_time_to_cross_s +0.10 [+0.00, +0.30] (n=20); detect_delay_s +0.09 [+0.08, +0.10] (n=20)

## Fog

| mode | runs | emergency ever reported | amb_stopped_s | amb_time_to_cross_s | det_first_vis_t | det_first_emerg_t | detect_delay_s | trk_emerg_age_at_first_s | trk_id_switches_emerg | trk_id_switches_all | trk_fp_tracks | trk_fp_max_age_s | det_fp_emerg_frames | det_ms_mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| oracle | 20 | 20 | 2.50 | 9.10 | 72.60 | 72.65 | 0.05 | - | - | - | - | - | 0.10 | 59.66 |
| trk5 | 20 | 20 | 2.55 | 9.20 | 72.75 | 72.93 | 0.18 | 0.38 | 0.10 | 49.95 | 0.25 | 0.00 | 0.25 | 60.28 |
| trk10 | 20 | 20 | 2.55 | 9.25 | 72.65 | 72.74 | 0.09 | 0.18 | 0.65 | 97.50 | 0.60 | 0.01 | 0.65 | 59.98 |

Paired difference trk5 - oracle: amb_stopped_s +0.05 [-0.25, +0.35] (n=20); amb_time_to_cross_s +0.10 [-0.55, +0.70] (n=20); detect_delay_s +0.13 [+0.02, +0.20] (n=20)

Paired difference trk10 - oracle: amb_stopped_s +0.05 [-0.30, +0.40] (n=20); amb_time_to_cross_s +0.15 [-0.65, +0.95] (n=20); detect_delay_s +0.04 [-0.07, +0.10] (n=20)

