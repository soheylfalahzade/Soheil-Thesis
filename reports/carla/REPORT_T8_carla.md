# T8 - confirmation: v4 timing parameters vs default, 30 fresh paired seeds (CARLA)

Generated 2026-12-12 03:24. protocol_t8.json sha256 b98082de2c2e... Seeds 3400-3429. PRIMARY: v4 - ref, norm_crossed_per_min, level mod. Others secondary.

## Level: mod

| config | runs | norm_crossed_per_min | norm_stopped_s_per_veh | max_wait_s | J_normal | norm_n_veh | switches_per_h | box_jam_s | gridlock runs | amb crossed |
|---|---|---|---|---|---|---|---|---|---|---|
| ref | 30 | 7.07 | 3.04 | 15.03 | 4.54 | 21.93 | 170.57 | 3.73 | 3 | 28 |
| v4 | 30 | 7.24 | 2.15 | 10.43 | 3.19 | 22.73 | 167.14 | 0.00 | 0 | 30 |

Paired v4 - ref (n=30 seeds):

- norm_crossed_per_min (PRIMARY): +0.171 [-0.157, +0.500]
- norm_stopped_s_per_veh: -0.886 [-1.165, -0.601]
- max_wait_s: -4.600 [-7.000, -2.767]
- J_normal: -1.346 [-1.822, -0.921]
- norm_n_veh: +0.800 [+0.233, +1.400]
- switches_per_h: -3.429 [-18.000, +11.143]
- box_jam_s: -3.733 [-8.567, +0.000]
- gridlock-free seeds (exploratory, chosen by outcome): 27
  - norm_crossed_per_min on those seeds: +0.016 [-0.302, +0.349]
  - J_normal on those seeds: -1.311 [-1.669, -0.954]

## Level: heavy

| config | runs | norm_crossed_per_min | norm_stopped_s_per_veh | max_wait_s | J_normal | norm_n_veh | switches_per_h | box_jam_s | gridlock runs | amb crossed |
|---|---|---|---|---|---|---|---|---|---|---|
| ref | 30 | 13.83 | 4.98 | 22.80 | 7.26 | 43.03 | 227.14 | 6.37 | 2 | 28 |
| v4 | 30 | 12.86 | 8.50 | 40.60 | 12.56 | 44.27 | 227.14 | 19.67 | 6 | 23 |

Paired v4 - ref (n=30 seeds):

- norm_crossed_per_min: -0.971 [-2.286, +0.214]
- norm_stopped_s_per_veh: +3.516 [+0.346, +7.315]
- max_wait_s: +17.800 [+2.700, +35.133]
- J_normal: +5.296 [+0.618, +10.748]
- norm_n_veh: +1.233 [+0.533, +1.933]
- switches_per_h: +0.000 [-24.857, +22.286]
- box_jam_s: +13.300 [-0.700, +29.233]
- gridlock-free seeds (exploratory, chosen by outcome): 23
  - norm_crossed_per_min on those seeds: -0.317 [-1.416, +0.596]
  - J_normal on those seeds: +1.522 [-0.767, +5.443]

