# Round 4

3648 runs. Each controller got one setting, picked on 8 tuning seeds, then tested on 24 other seeds. All values are pooled over the four cities.

| Controller | Chosen setting |
| :--- | :--- |
| actuated | `act_max_gap=2.0` |
| fixed | `fixed_green_s=18` |
| fuzzy_down | `fz_lo=1, fz_span=6` |
| fuzzy_sugeno | `fz_lo=1, fz_span=6` |
| maxpressure | `switch_margin=6.0` |
| va_g | `passage_s=2.0` |

| Controller | Cameras | Loops elsewhere | Delay (s) | p95 (s) | Stops per vehicle | CO2 per vehicle (kg) | Teleports |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| actuated | 100% | no | 88.6 | 201.3 | 3.04 | 0.472 | 0.00 |
| fixed | 100% | no | 237.4 | 647.8 | 7.25 | 0.663 | 0.01 |
| fuzzy_down | 30% | no | 210.4 | 563.9 | 5.72 | 0.622 | 0.05 |
| fuzzy_down | 30% | yes | 118.8 | 282.7 | 4.09 | 0.514 | 0.00 |
| fuzzy_down | 100% | no | 125.4 | 296.7 | 3.99 | 0.513 | 0.00 |
| fuzzy_sugeno | 30% | no | 220.9 | 590.4 | 5.93 | 0.639 | 0.05 |
| fuzzy_sugeno | 30% | yes | 118.8 | 282.7 | 4.09 | 0.514 | 0.00 |
| fuzzy_sugeno | 100% | no | 125.2 | 296.4 | 3.98 | 0.513 | 0.00 |
| maxpressure | 30% | no | 464.5 | 1224.6 | 10.48 | 0.972 | 1.59 |
| maxpressure | 30% | yes | 98.4 | 227.5 | 3.38 | 0.485 | 0.01 |
| maxpressure | 100% | no | 112.4 | 262.6 | 3.41 | 0.494 | 0.01 |
| va_g | 30% | no | 288.4 | 786.7 | 5.69 | 0.729 | 0.20 |
| va_g | 30% | yes | 127.9 | 309.9 | 3.97 | 0.530 | 0.00 |
| va_g | 100% | no | 126.5 | 306.7 | 3.58 | 0.516 | 0.01 |

| Contrast (delay, s) | Difference, 95% BCa | Holm p | Verdict |
| :--- | :--- | :--- | :--- |
| fixed tuned minus default | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| actuated tuned minus default | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| va_g tuned minus default | `-28.4 [-36.9, -22.4]` | 0.0010 | supported |
| maxpressure tuned minus default | `-21.6 [-29.9, -14.7]` | 0.0010 | supported |
| fuzzy_sugeno tuned minus default | `-2.3 [-6.2, +1.7]` | 1.0000 | non-inferior |
| fuzzy_down tuned minus default | `-3.0 [-7.0, +1.0]` | 0.6912 | non-inferior |
| fuzzy_down minus fuzzy_sugeno, 30% cameras | `-10.5 [-17.6, -5.0]` | 0.0039 | supported |
| fuzzy_down minus fuzzy_sugeno, 100% cameras | `+0.1 [-0.4, +0.7]` | 1.0000 | non-inferior |
| hybrid minus camera only, va_g, 30% cameras | `-160.5 [-186.9, -136.4]` | 0.0010 | supported |
| hybrid va_g at 30% cameras minus tuned actuated everywhere | `+39.3 [+31.7, +47.2]` | 0.0010 | harmful |
| va_g at 100% cameras minus tuned actuated | `+37.9 [+31.1, +45.3]` | 0.0010 | harmful |
| hybrid minus camera only, maxpressure, 30% cameras | `-366.0 [-464.9, -286.3]` | 0.0010 | supported |
| hybrid maxpressure at 30% cameras minus tuned actuated everywhere | `+9.8 [+6.8, +13.9]` | 0.0010 | harmful |
| maxpressure at 100% cameras minus tuned actuated | `+23.8 [+17.7, +31.3]` | 0.0010 | harmful |
| hybrid minus camera only, fuzzy_sugeno, 30% cameras | `-102.0 [-118.3, -86.4]` | 0.0010 | supported |
| hybrid fuzzy_sugeno at 30% cameras minus tuned actuated everywhere | `+30.2 [+23.9, +37.1]` | 0.0010 | harmful |
| fuzzy_sugeno at 100% cameras minus tuned actuated | `+36.6 [+30.6, +43.5]` | 0.0010 | harmful |
| hybrid minus camera only, fuzzy_down, 30% cameras | `-91.5 [-106.8, -77.5]` | 0.0010 | supported |
| hybrid fuzzy_down at 30% cameras minus tuned actuated everywhere | `+30.2 [+23.9, +37.1]` | 0.0010 | harmful |
| fuzzy_down at 100% cameras minus tuned actuated | `+36.7 [+30.7, +43.6]` | 0.0010 | harmful |

**Calibrated per city.** Max-Pressure and both fuzzy controllers each got their own setting for each city, chosen on the tuning seeds. Negative favours fuzzy.

| Contrast (delay, s) | Difference, 95% BCa | Holm p | Verdict |
| :--- | :--- | :--- | :--- |
| Amsterdam, 30%, fuzzy_sugeno minus maxpressure | `+11.9 [+9.9, +13.2]` | 0.0008 | harmful |
| Amsterdam, 30%, fuzzy_down minus maxpressure | `+11.9 [+9.9, +13.2]` | 0.0008 | harmful |
| Amsterdam, 100%, fuzzy_sugeno minus maxpressure | `+13.5 [+11.5, +15.3]` | 0.0008 | harmful |
| Amsterdam, 100%, fuzzy_down minus maxpressure | `+13.5 [+11.5, +15.3]` | 0.0008 | harmful |
| Barcelona, 30%, fuzzy_sugeno minus maxpressure | `-447.4 [-471.2, -424.4]` | 0.0008 | supported |
| Barcelona, 30%, fuzzy_down minus maxpressure | `-486.8 [-504.4, -472.5]` | 0.0008 | supported |
| Barcelona, 100%, fuzzy_sugeno minus maxpressure | `+12.8 [+11.4, +14.6]` | 0.0008 | harmful |
| Barcelona, 100%, fuzzy_down minus maxpressure | `+13.4 [+12.0, +15.2]` | 0.0008 | harmful |
| Manhattan, 30%, fuzzy_sugeno minus maxpressure | `-78.6 [-88.2, -68.4]` | 0.0008 | supported |
| Manhattan, 30%, fuzzy_down minus maxpressure | `-78.6 [-88.2, -68.4]` | 0.0008 | supported |
| Manhattan, 100%, fuzzy_sugeno minus maxpressure | `+6.6 [+5.0, +8.7]` | 0.0008 | harmful |
| Manhattan, 100%, fuzzy_down minus maxpressure | `+6.6 [+5.0, +8.7]` | 0.0008 | harmful |
| Yazd, 30%, fuzzy_sugeno minus maxpressure | `-877.6 [-906.3, -846.9]` | 0.0008 | supported |
| Yazd, 30%, fuzzy_down minus maxpressure | `-880.2 [-912.4, -846.4]` | 0.0008 | supported |
| Yazd, 100%, fuzzy_sugeno minus maxpressure | `+3.5 [-7.0, +14.2]` | 1.0000 | inconclusive |
| Yazd, 100%, fuzzy_down minus maxpressure | `+3.5 [-6.7, +14.3]` | 1.0000 | inconclusive |
