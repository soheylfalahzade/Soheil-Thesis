# T4b - occlusion by a heavy vehicle and tracker counting diagnostics (CARLA)

Generated 2026-12-09 14:13. protocol_t4b.json sha256 6fd8d69b6b06... Seeds 3100-3119, ClearNoon, policy fuzzy. Counting numbers are diagnostics: the controller still gets non-emergency vehicles from the CARLA API. 'In view' has no occlusion test.

## Cells (means over runs)

| cell | runs | amb spawned | blocker spawned | amb crossed | amb_stopped_s | amb_time_to_cross_s | amb_recall | detect_delay_s | cnt_actor_mean | cnt_recall | cnt_mae | cnt_bias | cnt_id_ratio | cnt_ids_per_tracked_actor | trk_id_switches_emerg | trk_id_switches_all | trk_fp_tracks | false_preempt_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| trk5_blk | 20 | 20 | 19 | 20 | 3.150 | 10.950 | 0.961 | 0.420 | 3.911 | 0.952 | 0.990 | 0.913 | 1.523 | 1.244 | 1.100 | 13.400 | 2.450 | 2.150 |
| orc_blk | 20 | 20 | 19 | 20 | 3.050 | 10.800 | 0.943 | 0.800 | - | - | - | - | - | - | - | - | - | 2.300 |
| api_blk | 20 | 20 | 19 | 20 | 2.800 | 10.600 | - | - | - | - | - | - | - | - | - | - | - | 0.000 |
| trk5_off | 20 | 20 | 0 | 20 | 2.650 | 9.050 | 0.985 | 0.190 | 3.647 | 0.959 | 0.951 | 0.910 | 1.499 | 1.224 | 0.000 | 13.800 | 1.300 | 1.500 |
| orc_off | 20 | 20 | 0 | 20 | 2.650 | 9.050 | 1.000 | 0.000 | - | - | - | - | - | - | - | - | - | 1.900 |
| trk5_heavy | 20 | 20 | 0 | 15 | 24.150 | 9.067 | 0.985 | 0.180 | 10.807 | 0.916 | 1.420 | 1.138 | 1.608 | 1.281 | 0.500 | 51.700 | 2.000 | 4.900 |

## Paired differences a - b (mean [95% bootstrap]; an interval containing 0 is 'difference not detected', not 'equal')

- **orc_blk - api_blk** (seeds used 19): amb_stopped_s +0.263 [-0.316, +1.105] (n=19); amb_time_to_cross_s +0.211 [-0.789, +1.421] (n=19)
- **orc_blk - orc_off** (seeds used 19): amb_recall -0.060 [-0.071, -0.046] (n=19); detect_delay_s +0.842 [+0.684, +1.000] (n=19); amb_stopped_s +0.421 [+0.105, +0.789] (n=19); amb_time_to_cross_s +1.842 [+1.368, +2.368] (n=19)
- **trk5_blk - orc_blk** (seeds used 19): amb_recall +0.019 [+0.004, +0.034] (n=19); detect_delay_s -0.411 [-0.600, -0.211] (n=19); amb_stopped_s +0.105 [+0.000, +0.316] (n=19); amb_time_to_cross_s +0.158 [+0.000, +0.474] (n=19)
- **trk5_blk - trk5_off** (seeds used 19): amb_recall -0.025 [-0.038, -0.013] (n=19); detect_delay_s +0.242 [+0.095, +0.411] (n=19); amb_stopped_s +0.526 [+0.158, +0.895] (n=19); cnt_recall -0.007 [-0.028, +0.009] (n=19); cnt_mae +0.041 [-0.044, +0.142] (n=19); cnt_bias +0.003 [-0.091, +0.111] (n=19); cnt_id_ratio +0.025 [-0.033, +0.080] (n=19); trk_id_switches_emerg +1.158 [+0.526, +1.895] (n=19)
- **trk5_heavy - trk5_off** (seeds used 20): cnt_actor_mean +7.160 [+4.533, +9.903] (n=20); cnt_recall -0.043 [-0.069, -0.021] (n=20); cnt_mae +0.468 [+0.098, +0.871] (n=20); cnt_bias +0.228 [-0.209, +0.704] (n=20); cnt_id_ratio +0.110 [-0.014, +0.237] (n=20); cnt_ids_per_tracked_actor +0.057 [-0.031, +0.142] (n=20); trk_id_switches_all +37.900 [+17.200, +62.350] (n=20)

