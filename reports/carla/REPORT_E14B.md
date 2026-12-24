# E14b - straight-only flows, levels from the outcome of the reference controller, drained measurement, non-ghost delay (CARLA, API vehicle lists = upper bound)

Generated 2026-12-17 14:48. protocol_e14b.json sha256 44257a158039... Seeds 6000-6023 (all cells complete). Emergency overlay OFF, no ambulance. **FINAL: decision rule applies**

Calibration flags: ['sat_locky']

## Levels (from calibration seeds, act_sb)

- light: rung S3 (inflow 0.4, n_traffic 30): act_sb delay 3.35 s, undrained share 0.00, lock share 0.00, served 12.8 veh/min
- busy: rung S5 (inflow 0.7, n_traffic 36): act_sb delay 13.15 s, undrained share 0.50, lock share 0.00, served 21.7 veh/min
- sat: rung S6 (inflow 0.9, n_traffic 36): act_sb delay 25.62 s, undrained share 1.00, lock share 0.75, served 23.7 veh/min

## Cells (means over seeds)

| level | arm | runs | delay_ng (primary) | p95_ng | delay_ns (stuck excl.) | stuck veh/run | served/min | undrained runs | lock runs | box_jam_s | switches/h | ghosts |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| light | va_g | 24 | 3.45 | 16.8 | 3.45 | 0.00 | 12.19 | 0 | 0 | 0.0 | 252 | 3.4 |
| light | act_sb | 24 | 3.83 | 18.8 | 3.83 | 0.00 | 12.19 | 0 | 0 | 0.0 | 208 | 3.4 |
| light | v4 | 24 | 4.57 | 19.2 | 4.57 | 0.00 | 12.19 | 0 | 0 | 0.0 | 233 | 3.3 |
| light | webster | 24 | 5.15 | 23.3 | 5.15 | 0.00 | 12.18 | 1 | 0 | 0.0 | 263 | 3.4 |
| busy | va_g | 24 | 8.25 | 40.9 | 6.44 | 2.25 | 20.17 | 14 | 2 | 6.5 | 198 | 4.7 |
| busy | act_sb | 24 | 9.43 | 42.9 | 8.02 | 1.71 | 20.15 | 9 | 2 | 4.4 | 173 | 4.8 |
| busy | v4 | 24 | 9.59 | 37.5 | 8.00 | 1.79 | 20.10 | 15 | 2 | 2.6 | 247 | 4.6 |
| busy | webster | 24 | 7.76 | 36.4 | 7.50 | 0.29 | 20.14 | 11 | 1 | 3.3 | 238 | 4.7 |
| sat | va_g | 24 | 21.55 | 93.6 | 18.61 | 4.00 | 23.17 | 23 | 10 | 26.0 | 164 | 5.3 |
| sat | act_sb | 24 | 22.83 | 97.7 | 19.35 | 4.42 | 23.24 | 22 | 14 | 25.0 | 114 | 5.5 |
| sat | v4 | 24 | 22.75 | 95.5 | 19.19 | 4.58 | 23.12 | 23 | 8 | 23.7 | 241 | 5.3 |
| sat | webster | 24 | 19.86 | 91.2 | 18.05 | 1.79 | 23.38 | 23 | 7 | 30.5 | 216 | 5.4 |

## Primary: va_g - X on delay_ng_mean (paired by seed; mean [95% bootstrap]; Holm over the 9 tests)

- **light: va_g - act_sb**: -0.383 [-0.981, +0.588] (n=24), p=0.2552, Holm p=0.8826 -> **not shown**
- **light: va_g - v4**: -1.122 [-1.475, -0.719] (n=24), p=0.0001, Holm p=0.0013 -> **X beaten**
- **light: va_g - webster**: -1.708 [-2.433, -0.726] (n=24), p=0.0006, Holm p=0.0048 -> **X beaten**
- **busy: va_g - act_sb**: -1.176 [-2.148, -0.069] (n=24), p=0.0202, Holm p=0.1400 -> **not shown**
- **busy: va_g - v4**: -1.339 [-2.470, -0.121] (n=24), p=0.0200, Holm p=0.1400 -> **not shown**
- **busy: va_g - webster**: +0.491 [-0.446, +1.475] (n=24), p=0.8314, Holm p=1.0000 -> **not shown**
- **sat: va_g - act_sb**: -1.282 [-3.693, +0.993] (n=24), p=0.1521, Holm p=0.7605 -> **not shown**
- **sat: va_g - v4**: -1.197 [-4.127, +1.619] (n=24), p=0.2206, Holm p=0.8826 -> **not shown**
- **sat: va_g - webster**: +1.692 [-1.335, +4.900] (n=24), p=0.8491, Holm p=1.0000 -> **not shown**

## Secondary paired differences (mean [95% bootstrap]; descriptive)

- **light: va_g - act_sb**: delay_ns_mean -0.383 [-0.981, +0.588]; stuck_n +0.000 [+0.000, +0.000]; stopped_p95_ng -1.958 [-2.667, -1.250]; arr_served_rate_main_per_min +0.000 [+0.000, +0.000]; box_jam_s +0.000 [+0.000, +0.000]; n_left +0.000 [+0.000, +0.000]
- **light: va_g - v4**: delay_ns_mean -1.122 [-1.475, -0.719]; stuck_n +0.000 [+0.000, +0.000]; stopped_p95_ng -2.417 [-3.667, -1.292]; arr_served_rate_main_per_min +0.000 [+0.000, +0.000]; box_jam_s +0.000 [+0.000, +0.000]; n_left +0.000 [+0.000, +0.000]
- **light: va_g - webster**: delay_ns_mean -1.708 [-2.433, -0.726]; stuck_n +0.000 [+0.000, +0.000]; stopped_p95_ng -6.500 [-7.542, -5.458]; arr_served_rate_main_per_min +0.012 [+0.000, +0.036]; box_jam_s +0.000 [+0.000, +0.000]; n_left -0.042 [-0.125, +0.000]
- **light: act_sb - v4**: delay_ns_mean -0.738 [-1.467, -0.284]; stuck_n +0.000 [+0.000, +0.000]; stopped_p95_ng -0.458 [-1.875, +0.708]; arr_served_rate_main_per_min +0.000 [+0.000, +0.000]; box_jam_s +0.000 [+0.000, +0.000]; n_left +0.000 [+0.000, +0.000]
- **busy: va_g - act_sb**: delay_ns_mean -1.573 [-2.394, -0.695]; stuck_n +0.542 [+0.042, +1.042]; stopped_p95_ng -2.042 [-9.542, +5.292]; arr_served_rate_main_per_min +0.012 [-0.143, +0.202]; box_jam_s +2.042 [+0.000, +5.667]; n_left +0.000 [-0.750, +0.625]
- **busy: va_g - v4**: delay_ns_mean -1.559 [-2.558, -0.531]; stuck_n +0.458 [-0.083, +1.000]; stopped_p95_ng +3.333 [-3.667, +10.500]; arr_served_rate_main_per_min +0.071 [-0.167, +0.310]; box_jam_s +3.875 [+0.000, +10.250]; n_left -0.208 [-0.917, +0.458]
- **busy: va_g - webster**: delay_ns_mean -1.059 [-1.987, -0.159]; stuck_n +1.958 [+1.292, +2.667]; stopped_p95_ng +4.500 [-3.500, +12.792]; arr_served_rate_main_per_min +0.024 [-0.143, +0.190]; box_jam_s +3.167 [+0.000, +8.875]; n_left +0.042 [-0.583, +0.625]
- **busy: act_sb - v4**: delay_ns_mean +0.014 [-1.147, +1.187]; stuck_n -0.083 [-0.625, +0.458]; stopped_p95_ng +5.375 [-4.500, +14.375]; arr_served_rate_main_per_min +0.060 [-0.214, +0.345]; box_jam_s +1.833 [-0.625, +6.125]; n_left -0.208 [-1.167, +0.625]
- **sat: va_g - act_sb**: delay_ns_mean -0.735 [-2.931, +1.453]; stuck_n -0.417 [-1.208, +0.458]; stopped_p95_ng -4.042 [-14.625, +5.417]; arr_served_rate_main_per_min -0.071 [-0.798, +0.655]; box_jam_s +1.000 [-22.708, +22.583]; n_left +1.458 [-1.042, +3.917]
- **sat: va_g - v4**: delay_ns_mean -0.580 [-3.414, +2.120]; stuck_n -0.583 [-1.583, +0.417]; stopped_p95_ng -1.917 [-15.292, +11.917]; arr_served_rate_main_per_min +0.048 [-0.893, +0.929]; box_jam_s +2.292 [-23.125, +26.708]; n_left +0.458 [-2.333, +3.500]
- **sat: va_g - webster**: delay_ns_mean +0.565 [-1.932, +3.194]; stuck_n +2.208 [+1.125, +3.250]; stopped_p95_ng +2.417 [-8.875, +12.958]; arr_served_rate_main_per_min -0.214 [-1.024, +0.607]; box_jam_s -4.500 [-21.333, +10.542]; n_left +1.625 [-1.042, +4.292]
- **sat: act_sb - v4**: delay_ns_mean +0.154 [-1.908, +2.146]; stuck_n -0.167 [-0.917, +0.542]; stopped_p95_ng +2.125 [-8.583, +12.458]; arr_served_rate_main_per_min +0.119 [-0.667, +0.929]; box_jam_s +1.292 [-23.292, +26.333]; n_left -1.000 [-3.667, +1.500]

## Lock and turning composition

- light va_g: lock runs 0/24 (seeds []); turning share 0.000
- light act_sb: lock runs 0/24 (seeds []); turning share 0.000
- light v4: lock runs 0/24 (seeds []); turning share 0.000
- light webster: lock runs 0/24 (seeds []); turning share 0.000
- busy va_g: lock runs 2/24 (seeds [6010, 6022]); turning share 0.000
- busy act_sb: lock runs 2/24 (seeds [6010, 6022]); turning share 0.000
- busy v4: lock runs 2/24 (seeds [6010, 6022]); turning share 0.000
- busy webster: lock runs 1/24 (seeds [6010]); turning share 0.000
- sat va_g: lock runs 10/24 (seeds [6003, 6004, 6005, 6009, 6011, 6013, 6015, 6021, 6022, 6023]); turning share 0.000
- sat act_sb: lock runs 14/24 (seeds [6001, 6002, 6005, 6007, 6009, 6010, 6011, 6012, 6013, 6014, 6017, 6019, 6021, 6023]); turning share 0.000
- sat v4: lock runs 8/24 (seeds [6000, 6006, 6008, 6010, 6014, 6015, 6019, 6021]); turning share 0.000
- sat webster: lock runs 7/24 (seeds [6005, 6009, 6011, 6015, 6019, 6022, 6023]); turning share 0.000

## Robustness: turning mix vs straight-only (level sat, same seeds; descriptive)

- va_g (n=12): straight-only lock runs 5 (mean box_jam_s 29.2, delay_ng 23.79, undrained 12) vs turning mix lock runs 5 (70.7, 36.75, 12); turning share in the mix 0.422
- act_sb (n=12): straight-only lock runs 7 (mean box_jam_s 32.5, delay_ng 25.19, undrained 11) vs turning mix lock runs 5 (65.0, 43.40, 12); turning share in the mix 0.413
- first-jam snapshots in the straight-only runs: 46 jammed runs (should be rare)

