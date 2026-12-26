# Stress study

## demand

Demand was raised step by step. With cameras or detectors on every signal: `actuated` stays below 5% jammed runs down to 1.5 s; `fixed` stays below 5% jammed runs down to 1.5 s; `fuzzy_sugeno` stays below 5% jammed runs down to 1.5 s; `maxpressure` first jams in more than 5% of runs at one departure every 2.5 s.

| Seconds between departures | actuated, 100% | fixed, 100% | fuzzy_sugeno, 30% | fuzzy_sugeno, 100% | maxpressure, 30% | maxpressure, 100% |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 6.0 | 79 (0%) | 232 (0%) | 219 (3%) | 113 (0%) | 499 (25%) | 118 (2%) |
| 5.0 | 81 (0%) | 231 (0%) | 224 (2%) | 117 (0%) | 500 (27%) | 122 (2%) |
| 4.0 | 86 (0%) | 233 (0%) | 235 (5%) | 124 (0%) | 514 (31%) | 132 (2%) |
| 3.5 | 92 (0%) | 242 (0%) | 243 (8%) | 133 (2%) | 528 (30%) | 140 (5%) |
| 3.0 | 98 (2%) | 250 (2%) | 257 (5%) | 142 (2%) | 547 (34%) | 154 (5%) |
| 2.5 | 110 (0%) | 268 (2%) | 277 (14%) | 156 (0%) | 573 (38%) | 171 (6%) |
| 2.0 | 134 (3%) | 294 (3%) | 304 (17%) | 181 (0%) | 626 (41%) | 202 (8%) |
| 1.5 | 155 (3%) | 331 (0%) | 343 (23%) | 211 (3%) | 681 (48%) | 241 (11%) |

Cells show mean delay in seconds and, in brackets, the share of runs where SUMO had to remove a jam.

## latency

For `fuzzy_sugeno`, a delay of up to 5 s changes mean delay by `+1.2 [-1.7, +4.2]` s without smoothing and `-4.5 [-7.8, -1.0]` s with a smoothing weight of 0.2.

| Controller | Max sensor delay (s) | Smoothing weight | Delay (s) | Change from no delay, no smoothing |
| :--- | :--- | :--- | :--- | :--- |
| fuzzy_sugeno | 0.0 | 0.2 | 119.4 | `-7.8 [-10.3, -5.5]` |
| fuzzy_sugeno | 0.0 | 0.5 | 119.4 | `-7.9 [-10.8, -5.2]` |
| fuzzy_sugeno | 0.0 | 1.0 | 127.3 | `+0.0 [+0.0, +0.0]` |
| fuzzy_sugeno | 1.0 | 0.2 | 121.9 | `-5.4 [-9.0, -1.5]` |
| fuzzy_sugeno | 1.0 | 0.5 | 120.1 | `-7.2 [-9.8, -4.6]` |
| fuzzy_sugeno | 1.0 | 1.0 | 127.4 | `+0.1 [-2.9, +2.9]` |
| fuzzy_sugeno | 2.0 | 0.2 | 120.4 | `-6.9 [-10.2, -3.5]` |
| fuzzy_sugeno | 2.0 | 0.5 | 120.6 | `-6.7 [-9.6, -3.7]` |
| fuzzy_sugeno | 2.0 | 1.0 | 126.7 | `-0.6 [-2.9, +1.8]` |
| fuzzy_sugeno | 5.0 | 0.2 | 122.8 | `-4.5 [-7.8, -1.0]` |
| fuzzy_sugeno | 5.0 | 0.5 | 121.8 | `-5.5 [-8.1, -2.5]` |
| fuzzy_sugeno | 5.0 | 1.0 | 128.5 | `+1.2 [-1.7, +4.2]` |
| maxpressure | 0.0 | 0.2 | 108.5 | `-27.5 [-36.2, -19.6]` |
| maxpressure | 0.0 | 0.5 | 120.2 | `-15.8 [-20.6, -11.6]` |
| maxpressure | 0.0 | 1.0 | 136.0 | `+0.0 [+0.0, +0.0]` |
| maxpressure | 1.0 | 0.2 | 107.7 | `-28.4 [-38.0, -20.1]` |
| maxpressure | 1.0 | 0.5 | 118.0 | `-18.0 [-23.7, -13.1]` |
| maxpressure | 1.0 | 1.0 | 131.3 | `-4.7 [-7.5, -2.0]` |
| maxpressure | 2.0 | 0.2 | 108.4 | `-27.7 [-36.7, -19.6]` |
| maxpressure | 2.0 | 0.5 | 117.5 | `-18.6 [-24.0, -13.6]` |
| maxpressure | 2.0 | 1.0 | 129.3 | `-6.7 [-10.6, -3.5]` |
| maxpressure | 5.0 | 0.2 | 109.6 | `-26.4 [-35.5, -18.3]` |
| maxpressure | 5.0 | 0.5 | 113.1 | `-22.9 [-30.8, -15.9]` |
| maxpressure | 5.0 | 1.0 | 124.6 | `-11.4 [-15.9, -7.2]` |

## fog

At strength 1.0, `fuzzy_sugeno` under correlated fog differs from independent noise by `+0.5 [-2.0, +3.0]` s.

| Controller | Fog strength | Independent noise vs clear | Correlated fog vs clear | Correlated minus independent |
| :--- | :--- | :--- | :--- | :--- |
| fuzzy_sugeno | 0.5 | `+6.9 [+3.8, +10.0]` | `+7.1 [+4.0, +10.5]` | `+0.2 [-2.4, +3.0]` |
| fuzzy_sugeno | 1.0 | `+13.9 [+10.0, +17.9]` | `+14.3 [+10.3, +18.3]` | `+0.5 [-2.0, +3.0]` |
| maxpressure | 0.5 | `-5.1 [-8.4, -2.1]` | `-4.5 [-7.7, -1.8]` | `+0.6 [-2.1, +3.2]` |
| maxpressure | 1.0 | `-2.1 [-7.4, +2.8]` | `-3.0 [-8.1, +1.4]` | `-0.8 [-4.4, +2.4]` |

## inject

With a quarter of the cameras attacked, `fuzzy_sugeno` delay changes by `+10.5 [+7.6, +13.6]` s without the check and `+8.7 [+5.8, +11.8]` s with it.

| Controller | Cameras attacked | Speed check | Delay change (s) |
| :--- | :--- | :--- | :--- |
| fuzzy_sugeno | 0% | off | `-0.5 [-2.1, +0.9]` |
| fuzzy_sugeno | 0% | on | `+0.5 [-0.9, +2.0]` |
| fuzzy_sugeno | 10% | off | `+5.6 [+2.5, +9.0]` |
| fuzzy_sugeno | 10% | on | `+5.0 [+2.7, +7.6]` |
| fuzzy_sugeno | 25% | off | `+12.3 [+9.1, +15.8]` |
| fuzzy_sugeno | 25% | on | `+8.7 [+5.8, +11.8]` |
| maxpressure | 0% | off | `+8.1 [+4.3, +12.4]` |
| maxpressure | 0% | on | `-8.1 [-12.3, -4.3]` |
| maxpressure | 10% | off | `+11.7 [+6.0, +17.8]` |
| maxpressure | 10% | on | `-7.0 [-12.2, -2.4]` |
| maxpressure | 25% | off | `+22.0 [+14.8, +29.2]` |
| maxpressure | 25% | on | `-6.4 [-12.2, -0.9]` |

## fake_ev

At the highest false alarm rate, going from 2 to 8 confirmations changes wrong priority time from `2987` to `1075 s` and ambulance time from `788.7` to `855.4 s`.

| False alarms per signal per second | Confirmations needed | Ordinary delay (s) | Wrong priority time (s) | Ambulance time (s) |
| :--- | :--- | :--- | :--- | :--- |
| 0.0 | 2.0 | 497.9 | 0 | 847.8 |
| 0.0 | 5.0 | 502.5 | 0 | 868.7 |
| 0.0 | 8.0 | 507.8 | 0 | 884.6 |
| 0.002 | 2.0 | 486.0 | 662 | 833.7 |
| 0.002 | 5.0 | 493.4 | 428 | 848.5 |
| 0.002 | 8.0 | 504.0 | 238 | 878.9 |
| 0.01 | 2.0 | 455.9 | 2987 | 788.7 |
| 0.01 | 5.0 | 474.0 | 1927 | 820.6 |
| 0.01 | 8.0 | 486.7 | 1075 | 855.4 |

## pareto

A grid of 27 priority settings was searched instead of one chosen by hand. 1 are not beaten on both measures; they span ambulance times of `832.3` to `832.3 s` and ordinary delay of `488.4` to `488.4 s`.

| Confidence threshold | Confirmations | Downstream block level | Ambulance time (s) | Ordinary delay (s) |
| :--- | :--- | :--- | :--- | :--- |
| 0.6 | 1.0 | 0.7 | 832.3 | 488.4 |
