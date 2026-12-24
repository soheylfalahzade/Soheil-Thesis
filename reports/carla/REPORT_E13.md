# E13 - information and predictive control vs the best simple baseline (CARLA, API vehicle lists = upper bound)

Generated 2026-12-15 00:08. protocol_e13.json sha256 d425943b6dd2... Seeds 4000-4029 (fresh). J_normal = norm_stopped + 0.1 * max_wait. All arms: emergency overlay OFF (normal-traffic comparison).

## Cells (means)

| level | arm | runs | J | norm_stopped | max_wait | stopped_veh_mean | crossed/min | box_jam_s | gridlock runs | switches/h | il_ext_steps |
|---|---|---|---|---|---|---|---|---|---|---|---|
| mod | mpc | 30 | 2.88 | 1.77 | 11.1 | 0.27 | 7.20 | 0.0 | 0 | 171 | 0.0 |
| mod | va | 30 | 2.81 | 1.78 | 10.3 | 0.27 | 7.00 | 0.0 | 0 | 206 | 0.0 |
| mod | mp_arr | 30 | 3.07 | 1.79 | 12.8 | 0.28 | 7.29 | 1.5 | 1 | 173 | 0.0 |
| mod | v4 | 30 | 3.69 | 2.42 | 12.7 | 0.39 | 7.10 | 0.1 | 1 | 161 | 0.0 |
| mod | ref | 30 | 4.30 | 2.98 | 13.2 | 0.46 | 6.84 | 0.0 | 0 | 171 | 0.0 |
| hi2 | mpc | 30 | 4.30 | 2.42 | 18.7 | 0.60 | 10.79 | 2.8 | 1 | 196 | 0.0 |
| hi2 | va | 30 | 3.64 | 2.34 | 13.0 | 0.57 | 10.77 | 0.0 | 0 | 261 | 0.0 |
| hi2 | mp_arr | 30 | 3.87 | 2.31 | 15.6 | 0.59 | 11.47 | 2.1 | 1 | 215 | 0.0 |
| hi2 | v4 | 30 | 4.86 | 3.25 | 16.2 | 0.81 | 11.23 | 3.4 | 1 | 213 | 0.0 |
| hi2 | ref | 30 | 5.84 | 3.67 | 21.7 | 0.91 | 10.53 | 7.2 | 3 | 207 | 0.0 |
| hi2 | v4_il | 30 | 5.50 | 3.94 | 15.6 | 1.00 | 11.36 | 0.0 | 0 | 218 | 3.4 |
| heavy | mpc | 30 | 5.79 | 3.53 | 22.6 | 1.13 | 14.27 | 6.4 | 2 | 201 | 0.0 |
| heavy | va | 30 | 5.21 | 3.29 | 19.3 | 1.06 | 14.16 | 6.2 | 2 | 262 | 0.0 |
| heavy | mp_arr | 30 | 8.41 | 5.44 | 29.7 | 1.75 | 13.79 | 12.5 | 4 | 228 | 0.0 |
| heavy | v4 | 30 | 8.93 | 6.10 | 28.3 | 1.90 | 13.51 | 11.2 | 4 | 239 | 0.0 |
| heavy | ref | 30 | 8.46 | 5.73 | 27.3 | 1.77 | 12.91 | 8.9 | 4 | 216 | 0.0 |
| heavy | v4_il | 30 | 9.29 | 6.96 | 23.4 | 2.17 | 13.54 | 10.4 | 3 | 243 | 4.9 |

## Paired differences a - b (mean [95% bootstrap])

- **mod: ref - v4**: J +0.607 [-0.118, +1.167]; norm_stopped_s_per_veh +0.561 [+0.116, +0.949]; max_wait_s +0.467 [-2.633, +2.700]; norm_stopped_veh_mean +0.070 [-0.005, +0.135]; norm_crossed_per_min -0.257 [-0.643, +0.129]; box_jam_s -0.133 [-0.400, +0.000]
- **mod: mp_arr - v4**: J -0.620 [-1.245, +0.268]; norm_stopped_s_per_veh -0.633 [-0.953, -0.235]; max_wait_s +0.133 [-3.400, +5.500]; norm_stopped_veh_mean -0.105 [-0.153, -0.049]; norm_crossed_per_min +0.186 [-0.086, +0.443]; box_jam_s +1.400 [+0.000, +4.200]
- **mod: va - v4**: J -0.881 [-1.652, -0.308]; norm_stopped_s_per_veh -0.641 [-1.104, -0.276]; max_wait_s -2.400 [-5.633, +0.033]; norm_stopped_veh_mean -0.116 [-0.196, -0.052]; norm_crossed_per_min -0.100 [-0.429, +0.229]; box_jam_s -0.133 [-0.400, +0.000]
- **mod: mpc - v4**: J -0.810 [-1.604, -0.137]; norm_stopped_s_per_veh -0.653 [-1.114, -0.256]; max_wait_s -1.567 [-5.233, +1.633]; norm_stopped_veh_mean -0.117 [-0.193, -0.054]; norm_crossed_per_min +0.100 [-0.286, +0.457]; box_jam_s -0.133 [-0.400, +0.000]
- **mod: mpc - mp_arr**: J -0.190 [-1.223, +0.673]; norm_stopped_s_per_veh -0.020 [-0.553, +0.454]; max_wait_s -1.700 [-7.233, +2.367]; norm_stopped_veh_mean -0.013 [-0.094, +0.059]; norm_crossed_per_min -0.086 [-0.471, +0.257]; box_jam_s -1.533 [-4.600, +0.000]
- **mod: mpc - va**: J +0.071 [-0.372, +0.560]; norm_stopped_s_per_veh -0.012 [-0.274, +0.271]; max_wait_s +0.833 [-1.233, +3.167]; norm_stopped_veh_mean -0.002 [-0.040, +0.039]; norm_crossed_per_min +0.200 [-0.071, +0.471]; box_jam_s +0.000 [+0.000, +0.000]
- **hi2: ref - v4**: J +0.979 [-2.162, +3.723]; norm_stopped_s_per_veh +0.423 [-1.666, +2.067]; max_wait_s +5.567 [-5.800, +17.067]; norm_stopped_veh_mean +0.100 [-0.419, +0.511]; norm_crossed_per_min -0.700 [-1.200, -0.186]; box_jam_s +3.867 [-6.733, +14.667]
- **hi2: mp_arr - v4**: J -0.997 [-4.183, +1.787]; norm_stopped_s_per_veh -0.940 [-3.049, +0.799]; max_wait_s -0.567 [-11.300, +9.833]; norm_stopped_veh_mean -0.227 [-0.750, +0.201]; norm_crossed_per_min +0.243 [-0.171, +0.686]; box_jam_s -1.267 [-10.100, +6.300]
- **hi2: va - v4**: J -1.228 [-4.102, +0.834]; norm_stopped_s_per_veh -0.908 [-2.805, +0.420]; max_wait_s -3.200 [-12.900, +4.233]; norm_stopped_veh_mean -0.242 [-0.718, +0.086]; norm_crossed_per_min -0.457 [-1.029, +0.186]; box_jam_s -3.367 [-10.100, +0.000]
- **hi2: mpc - v4**: J -0.567 [-3.435, +1.564]; norm_stopped_s_per_veh -0.824 [-2.787, +0.604]; max_wait_s +2.567 [-6.667, +9.900]; norm_stopped_veh_mean -0.210 [-0.696, +0.146]; norm_crossed_per_min -0.443 [-0.986, +0.143]; box_jam_s -0.533 [-10.100, +8.500]
- **hi2: mpc - mp_arr**: J +0.430 [-0.407, +1.113]; norm_stopped_s_per_veh +0.117 [-0.304, +0.461]; max_wait_s +3.133 [-1.400, +6.867]; norm_stopped_veh_mean +0.017 [-0.087, +0.105]; norm_crossed_per_min -0.686 [-1.171, -0.200]; box_jam_s +0.733 [+0.000, +2.200]
- **hi2: mpc - va**: J +0.661 [+0.130, +1.201]; norm_stopped_s_per_veh +0.084 [-0.231, +0.411]; max_wait_s +5.767 [+3.033, +8.600]; norm_stopped_veh_mean +0.033 [-0.045, +0.115]; norm_crossed_per_min +0.014 [-0.371, +0.400]; box_jam_s +2.833 [+0.000, +8.500]
- **hi2: v4_il - v4**: J +0.637 [+0.091, +1.606]; norm_stopped_s_per_veh +0.693 [+0.073, +1.835]; max_wait_s -0.567 [-2.600, +0.667]; norm_stopped_veh_mean +0.189 [+0.021, +0.496]; norm_crossed_per_min +0.129 [-0.114, +0.386]; box_jam_s -3.367 [-10.100, +0.000]
- **heavy: ref - v4**: J -0.470 [-5.703, +4.960]; norm_stopped_s_per_veh -0.367 [-4.155, +3.594]; max_wait_s -1.033 [-16.900, +14.733]; norm_stopped_veh_mean -0.126 [-1.228, +1.064]; norm_crossed_per_min -0.600 [-1.886, +0.600]; box_jam_s -2.300 [-14.233, +8.433]
- **heavy: mp_arr - v4**: J -0.517 [-4.809, +2.719]; norm_stopped_s_per_veh -0.654 [-3.910, +1.755]; max_wait_s +1.367 [-9.433, +10.133]; norm_stopped_veh_mean -0.148 [-1.001, +0.582]; norm_crossed_per_min +0.271 [-0.557, +1.286]; box_jam_s +1.333 [-11.167, +13.033]
- **heavy: va - v4**: J -3.716 [-8.850, +0.712]; norm_stopped_s_per_veh -2.813 [-6.437, +0.189]; max_wait_s -9.033 [-24.867, +5.533]; norm_stopped_veh_mean -0.840 [-1.935, +0.096]; norm_crossed_per_min +0.643 [-0.571, +2.029]; box_jam_s -4.967 [-20.933, +9.667]
- **heavy: mpc - v4**: J -3.136 [-8.276, +1.405]; norm_stopped_s_per_veh -2.570 [-6.311, +0.676]; max_wait_s -5.667 [-20.533, +8.033]; norm_stopped_veh_mean -0.765 [-1.895, +0.254]; norm_crossed_per_min +0.757 [-0.400, +2.114]; box_jam_s -4.733 [-20.767, +10.200]
- **heavy: mpc - mp_arr**: J -2.619 [-6.851, +0.756]; norm_stopped_s_per_veh -1.916 [-4.974, +0.462]; max_wait_s -7.033 [-19.167, +3.333]; norm_stopped_veh_mean -0.617 [-1.594, +0.141]; norm_crossed_per_min +0.486 [-0.371, +1.543]; box_jam_s -6.067 [-19.367, +5.833]
- **heavy: mpc - va**: J +0.580 [-0.183, +1.403]; norm_stopped_s_per_veh +0.243 [-0.339, +0.924]; max_wait_s +3.367 [+0.167, +6.300]; norm_stopped_veh_mean +0.076 [-0.103, +0.275]; norm_crossed_per_min +0.114 [-0.329, +0.543]; box_jam_s +0.233 [-0.400, +1.100]
- **heavy: v4_il - v4**: J +0.367 [-1.471, +1.903]; norm_stopped_s_per_veh +0.860 [-0.515, +2.348]; max_wait_s -4.933 [-12.567, -0.333]; norm_stopped_veh_mean +0.268 [-0.129, +0.738]; norm_crossed_per_min +0.029 [-0.343, +0.471]; box_jam_s -0.800 [-5.467, +4.133]

## Pre-registered criteria

- mp_arr vs v4 (superiority at mod/hi2, non-inferiority <= +2.0 at heavy): mod: upper +0.268 -> **NOT met**; hi2: upper +1.787 -> **NOT met**; heavy: upper +2.719 -> **NOT met**
- va vs v4 (superiority at mod/hi2, non-inferiority <= +2.0 at heavy): mod: upper -0.308 -> **met**; hi2: upper +0.834 -> **NOT met**; heavy: upper +0.712 -> **met**
- mpc vs v4 (superiority at mod/hi2, non-inferiority <= +2.0 at heavy): mod: upper -0.137 -> **met**; hi2: upper +1.564 -> **NOT met**; heavy: upper +1.405 -> **met**
- v4_il vs v4 at heavy (upper bound < 0): upper +1.903 -> **NOT met**

