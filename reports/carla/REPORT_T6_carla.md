# T6 - heavy traffic (n-traffic 40, inflow 0.5), API perception, CARLA

Generated 2026-12-09 16:31. protocol_t6.json sha256 76630e3a72a8... Seeds 3200-3219. Gridlock run = box_jam_s > 0. Absolute gridlock rates may reflect CARLA Traffic Manager box blocking; compare policies.

## Policies (means over runs)

| policy | runs | amb crossed | gridlock runs | amb_stopped median (s) | norm_stopped_s_per_veh | max_wait_s | norm_crossed_per_min | box_jam_s | amb_stopped_s | switches_per_h | false_preempt_s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| maxpressure | 20 | 16 | 5 | 7.0 | 7.518 | 35.100 | 12.879 | 25.450 | 22.400 | 208.286 | 0.000 |
| fuzzy | 20 | 17 | 3 | 2.0 | 6.822 | 39.400 | 13.093 | 16.600 | 15.450 | 156.857 | 0.000 |
| fixed | 20 | 15 | 6 | 16.0 | 11.028 | 50.900 | 14.014 | 18.200 | 31.700 | 102.857 | 0.000 |
| v4_mp_tuned | 20 | 13 | 7 | 9.0 | 11.877 | 48.700 | 12.193 | 26.000 | 23.700 | 204.429 | 0.000 |
| v3_fuzzy_tuned | 20 | 15 | 4 | 2.0 | 9.717 | 39.500 | 12.814 | 21.250 | 24.100 | 223.714 | 0.000 |
| v1_mp_ev | 20 | 16 | 5 | 2.0 | 7.701 | 35.950 | 12.857 | 25.450 | 19.150 | 209.571 | 0.000 |
| preempt | 20 | 15 | 3 | 2.0 | 11.888 | 51.250 | 13.779 | 13.650 | 24.300 | 95.143 | 0.000 |

## Paired differences a - b (mean [95% bootstrap]; an interval containing 0 is 'difference not detected', not 'equal')

- **fuzzy - maxpressure** (n=20): norm_stopped_s_per_veh -0.696 [-2.001, +0.428]; max_wait_s +4.300 [-1.750, +10.150]; norm_crossed_per_min +0.214 [-0.493, +0.964]; box_jam_s -8.850 [-22.200, +0.000]; amb_stopped_s -6.950 [-15.350, -1.600]; switches_per_h -51.429 [-68.143, -34.714]; false_preempt_s +0.000 [+0.000, +0.000]
- **fixed - maxpressure** (n=20): norm_stopped_s_per_veh +3.510 [+0.605, +6.207]; max_wait_s +15.800 [+2.850, +27.400]; norm_crossed_per_min +1.136 [+0.043, +2.229]; box_jam_s -7.250 [-21.450, +4.750]; amb_stopped_s +9.300 [-8.350, +27.300]; switches_per_h -105.429 [-124.714, -86.143]; false_preempt_s +0.000 [+0.000, +0.000]
- **v4_mp_tuned - maxpressure** (n=20): norm_stopped_s_per_veh +4.359 [-2.201, +11.695]; max_wait_s +13.600 [-10.000, +37.900]; norm_crossed_per_min -0.686 [-2.507, +1.136]; box_jam_s +0.550 [-22.450, +23.050]; amb_stopped_s +1.300 [-16.600, +18.550]; switches_per_h -3.857 [-38.571, +29.571]; false_preempt_s +0.000 [+0.000, +0.000]
- **v3_fuzzy_tuned - maxpressure** (n=20): norm_stopped_s_per_veh +2.199 [-0.505, +6.007]; max_wait_s +4.400 [-2.200, +13.950]; norm_crossed_per_min -0.064 [-1.179, +0.964]; box_jam_s -4.200 [-18.500, +4.950]; amb_stopped_s +1.700 [-4.750, +12.200]; switches_per_h +15.429 [-3.857, +34.714]; false_preempt_s +0.000 [+0.000, +0.000]
- **v1_mp_ev - maxpressure** (n=20): norm_stopped_s_per_veh +0.183 [-0.101, +0.551]; max_wait_s +0.850 [+0.100, +1.850]; norm_crossed_per_min -0.021 [-0.236, +0.171]; box_jam_s +0.000 [+0.000, +0.000]; amb_stopped_s -3.250 [-5.500, -1.350]; switches_per_h +1.286 [-6.429, +9.000]; false_preempt_s +0.000 [+0.000, +0.000]
- **preempt - maxpressure** (n=20): norm_stopped_s_per_veh +4.370 [+1.559, +7.382]; max_wait_s +16.150 [+2.900, +28.150]; norm_crossed_per_min +0.900 [-0.407, +2.100]; box_jam_s -11.800 [-25.200, -1.300]; amb_stopped_s +1.900 [-14.750, +19.550]; switches_per_h -113.143 [-129.857, -95.143]; false_preempt_s +0.000 [+0.000, +0.000]
- **maxpressure - fixed** (n=20): norm_stopped_s_per_veh -3.510 [-6.206, -0.599]; max_wait_s -15.800 [-27.350, -2.800]; norm_crossed_per_min -1.136 [-2.229, -0.043]; box_jam_s +7.250 [-4.700, +21.500]; amb_stopped_s -9.300 [-27.300, +8.350]; switches_per_h +105.429 [+86.143, +124.714]; false_preempt_s +0.000 [+0.000, +0.000]
- **fuzzy - fixed** (n=20): norm_stopped_s_per_veh -4.206 [-6.938, -1.600]; max_wait_s -11.500 [-24.000, +1.750]; norm_crossed_per_min -0.921 [-1.950, +0.236]; box_jam_s -1.600 [-16.650, +15.200]; amb_stopped_s -16.250 [-34.550, +2.750]; switches_per_h +54.000 [+38.571, +68.143]; false_preempt_s +0.000 [+0.000, +0.000]
- **v4_mp_tuned - fixed** (n=20): norm_stopped_s_per_veh +0.849 [-5.263, +8.183]; max_wait_s -2.200 [-25.750, +23.400]; norm_crossed_per_min -1.821 [-3.814, -0.043]; box_jam_s +7.800 [-15.300, +31.700]; amb_stopped_s -8.000 [-26.200, +11.000]; switches_per_h +101.571 [+69.429, +132.429]; false_preempt_s +0.000 [+0.000, +0.000]

## Gridlock seeds (box_jam_s > 0) per policy

- maxpressure: [3200, 3205, 3212, 3213, 3215]
- fuzzy: [3200, 3205, 3213]
- fixed: [3205, 3212, 3213, 3214, 3215, 3218]
- v4_mp_tuned: [3200, 3208, 3209, 3211, 3212, 3213, 3214]
- v3_fuzzy_tuned: [3200, 3205, 3212, 3213]
- v1_mp_ev: [3200, 3205, 3212, 3213, 3215]
- preempt: [3205, 3213, 3215]

