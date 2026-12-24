# Stage B - confirmation on fresh seeds 7600-7615; tuned va_g = mg20 {"max_green": 20.0}

## stationary busy

| arm | runs | delay_ng mean | median | p90 | p95_ng | stuck/run | lock runs | undrained | switches/h |
|---|---|---|---|---|---|---|---|---|---|
| tuned | 16 | 5.07 | 4.62 | 6.7 | 18.0 | 0.50 | 2 | 3 | 212 |
| base | 16 | 6.60 | 6.25 | 9.9 | 29.9 | 1.25 | 1 | 9 | 201 |
| act_sb | 16 | 9.53 | 9.05 | 13.9 | 44.9 | 1.88 | 3 | 8 | 172 |
| v4 | 16 | 7.01 | 6.25 | 10.7 | 21.0 | 0.75 | 2 | 7 | 261 |
| webster_avg | 16 | 6.75 | 6.32 | 8.3 | 21.1 | 0.12 | 1 | 10 | 238 |

## non-stationary demand

| arm | runs | delay_ng mean | median | p90 | p95_ng | stuck/run | lock runs | undrained | switches/h |
|---|---|---|---|---|---|---|---|---|---|
| tuned | 16 | 10.67 | 10.84 | 13.4 | 39.8 | 1.00 | 3 | 3 | 167 |
| base | 16 | 12.21 | 12.33 | 15.0 | 41.9 | 1.12 | 6 | 4 | 105 |
| act_sb | 16 | 13.19 | 13.04 | 17.5 | 45.9 | 1.06 | 5 | 3 | 86 |
| v4 | 16 | 12.66 | 12.67 | 14.3 | 37.4 | 1.19 | 3 | 8 | 196 |
| webster_avg | 16 | 11.46 | 11.00 | 13.8 | 33.8 | 0.00 | 1 | 4 | 241 |

## Pre-declared primary contrasts (delay_ng_mean, paired; Holm over 4; X better when mean < 0 and Holm p < 0.05)

- **tuned - webster_avg (nsd)**: mean -0.78 [-1.57, +0.11] | median -0.78 [-1.93, -0.01] | first better in 75% (n=16), p=0.0475, Holm p=0.0475 -> **supported**
- **tuned - act_sb (stat)**: mean -4.46 [-7.44, -2.22] | median -2.88 [-6.27, -1.04] | first better in 88% (n=16), p=0.0001, Holm p=0.0004 -> **supported**
- **tuned - v4 (nsd)**: mean -1.99 [-3.03, -0.93] | median -2.33 [-3.70, +0.48] | first better in 69% (n=16), p=0.0015, Holm p=0.0030 -> **supported**
- **tuned - v4 (stat)**: mean -1.93 [-2.95, -1.00] | median -1.53 [-2.69, -1.08] | first better in 81% (n=16), p=0.0006, Holm p=0.0019 -> **supported**

## Descriptive

- tuned - base (stat): mean -1.53 [-2.62, -0.58] | median -0.61 [-2.63, +0.00] | first better in 69% (n=16)
- tuned - base (nsd): mean -1.54 [-2.51, -0.53] | median -1.82 [-2.57, -0.13] | first better in 75% (n=16)
- tuned - webster_avg (stat): mean -1.68 [-2.13, -1.16] | median -1.94 [-2.31, -1.33] | first better in 88% (n=16)
- tuned - act_sb (nsd): mean -2.52 [-3.82, -1.36] | median -1.95 [-3.83, -0.59] | first better in 94% (n=16)
