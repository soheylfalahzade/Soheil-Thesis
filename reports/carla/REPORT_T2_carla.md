# T2 - two same-priority ambulances in opposite phases (CARLA, ground-truth perception)

Generated 2026-12-06 02:49. protocol_t2.json sha256 fa84880bb105... Seeds 2000-2019. Valid run = both ambulances spawned and crossed.

## scenario: equal (second ambulance spawn distance 30 m)

| policy | runs | valid | A stop | B stop | gap (abs A-B) | sum A+B | norm stop/veh | switches/h | A first |
|---|---|---|---|---|---|---|---|---|---|
| fuzzy | 20 | 19 | 4.74 | 5.68 | 6.42 | 10.42 | 4.45 | 112.33 | 57.9% |
| fuzzy_fair | 20 | 19 | 4.74 | 5.68 | 6.42 | 10.42 | 4.45 | 112.33 | 57.9% |
| fuzzy_credit | 20 | 19 | 4.74 | 5.68 | 6.42 | 10.42 | 4.45 | 112.33 | 57.9% |
| preempt | 20 | 19 | 2.32 | 12.63 | 10.32 | 14.95 | 7.06 | 125.86 | 100.0% |

Paired difference (policy - fuzzy), mean [95% bootstrap], seeds valid for both:

| policy | n | gap | sum | norm stop/veh |
|---|---|---|---|---|
| fuzzy_fair | 19 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| fuzzy_credit | 19 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| preempt | 19 | +3.89 [+0.32, +10.42] | +4.53 [+0.63, +11.26] | +2.61 [+1.73, +3.65] |

Paired difference (policy - preempt), mean [95% bootstrap], seeds valid for both:

| policy | n | gap | sum | norm stop/veh |
|---|---|---|---|---|
| fuzzy | 19 | -3.89 [-10.37, -0.32] | -4.53 [-11.26, -0.63] | -2.61 [-3.64, -1.73] |
| fuzzy_fair | 19 | -3.89 [-10.37, -0.32] | -4.53 [-11.26, -0.63] | -2.61 [-3.64, -1.73] |
| fuzzy_credit | 19 | -3.89 [-10.37, -0.32] | -4.53 [-11.26, -0.63] | -2.61 [-3.64, -1.73] |

## scenario: second_closer (second ambulance spawn distance 20 m)

| policy | runs | valid | A stop | B stop | gap (abs A-B) | sum A+B | norm stop/veh | switches/h | A first |
|---|---|---|---|---|---|---|---|---|---|
| fuzzy | 20 | 19 | 4.58 | 5.89 | 6.47 | 10.47 | 4.45 | 110.98 | 52.6% |
| fuzzy_fair | 20 | 19 | 4.58 | 5.89 | 6.47 | 10.47 | 4.45 | 110.98 | 52.6% |
| fuzzy_credit | 20 | 19 | 4.58 | 5.89 | 6.47 | 10.47 | 4.45 | 110.98 | 52.6% |
| preempt | 20 | 19 | 2.32 | 14.00 | 11.68 | 16.32 | 6.85 | 125.86 | 100.0% |

Paired difference (policy - fuzzy), mean [95% bootstrap], seeds valid for both:

| policy | n | gap | sum | norm stop/veh |
|---|---|---|---|---|
| fuzzy_fair | 19 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| fuzzy_credit | 19 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| preempt | 19 | +5.21 [+1.42, +11.84] | +5.84 [+1.89, +12.53] | +2.40 [+1.59, +3.30] |

Paired difference (policy - preempt), mean [95% bootstrap], seeds valid for both:

| policy | n | gap | sum | norm stop/veh |
|---|---|---|---|---|
| fuzzy | 19 | -5.21 [-11.84, -1.42] | -5.84 [-12.53, -1.89] | -2.40 [-3.30, -1.58] |
| fuzzy_fair | 19 | -5.21 [-11.84, -1.42] | -5.84 [-12.53, -1.89] | -2.40 [-3.30, -1.58] |
| fuzzy_credit | 19 | -5.21 [-11.84, -1.42] | -5.84 [-12.53, -1.89] | -2.40 [-3.30, -1.58] |

## scenario: second_farther (second ambulance spawn distance 40 m)

| policy | runs | valid | A stop | B stop | gap (abs A-B) | sum A+B | norm stop/veh | switches/h | A first |
|---|---|---|---|---|---|---|---|---|---|
| fuzzy | 20 | 19 | 5.53 | 4.84 | 6.37 | 10.37 | 4.29 | 109.62 | 52.6% |
| fuzzy_fair | 20 | 19 | 5.53 | 4.84 | 6.37 | 10.37 | 4.29 | 109.62 | 52.6% |
| fuzzy_credit | 20 | 19 | 5.53 | 4.84 | 6.37 | 10.37 | 4.29 | 109.62 | 52.6% |
| preempt | 20 | 19 | 2.32 | 11.68 | 9.37 | 14.00 | 6.84 | 125.86 | 100.0% |

Paired difference (policy - fuzzy), mean [95% bootstrap], seeds valid for both:

| policy | n | gap | sum | norm stop/veh |
|---|---|---|---|---|
| fuzzy_fair | 19 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| fuzzy_credit | 19 | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| preempt | 19 | +3.00 [-0.68, +9.63] | +3.63 [-0.37, +10.47] | +2.56 [+1.69, +3.71] |

Paired difference (policy - preempt), mean [95% bootstrap], seeds valid for both:

| policy | n | gap | sum | norm stop/veh |
|---|---|---|---|---|
| fuzzy | 19 | -3.00 [-9.63, +0.68] | -3.63 [-10.47, +0.37] | -2.56 [-3.71, -1.69] |
| fuzzy_fair | 19 | -3.00 [-9.63, +0.68] | -3.63 [-10.47, +0.37] | -2.56 [-3.71, -1.69] |
| fuzzy_credit | 19 | -3.00 [-9.63, +0.68] | -3.63 [-10.47, +0.37] | -2.56 [-3.71, -1.69] |

