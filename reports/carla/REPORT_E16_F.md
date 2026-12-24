# Stage F - emergency vehicle at level busy (ambulance from 60 m at t=70 s, alternating A0 / A1; detection from the API; non-ambulance traffic is what delay_ng measures)

| arm | runs | delay_ng mean | median | p90 | p95_ng | stuck/run | lock runs | undrained | switches/h | EV crossed | EV stopped s (mean / median / max) | EV time to cross s | false preempt s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| va_g_em | 16 | 9.52 | 6.29 | 16.9 | 43.8 | 1.94 | 4 | 9 | 203 | 8/16 | 108.06 / 93.50 / 231.0 | 12.8 | 0.0 |
| va_g_fe | 16 | 9.87 | 5.61 | 19.4 | 44.9 | 2.06 | 4 | 8 | 200 | 8/16 | 108.19 / 93.50 / 231.0 | 13.4 | 0.0 |
| fva_fe | 16 | 8.93 | 6.29 | 14.2 | 42.6 | 1.88 | 2 | 9 | 202 | 8/16 | 107.88 / 92.00 / 231.0 | 12.2 | 0.0 |
| act_sb_em | 16 | 10.40 | 7.12 | 23.2 | 45.2 | 2.00 | 3 | 8 | 166 | 8/16 | 106.94 / 92.00 / 231.0 | 13.0 | 0.0 |
| fuzzy | 16 | 10.27 | 8.63 | 19.4 | 47.1 | 1.69 | 4 | 9 | 175 | 8/16 | 109.19 / 98.50 / 231.0 | 12.2 | 0.0 |
| preempt | 16 | 15.48 | 13.60 | 20.5 | 57.6 | 1.81 | 2 | 8 | 108 | 8/16 | 111.25 / 99.00 / 231.0 | 12.8 | 0.0 |

## Pre-declared primary contrasts (paired by seed)

- **va_g_fe - va_g_em, normal-traffic delay**: mean +0.34 [-0.26, +1.33] | median +0.00 [+0.00, +0.00] | first better in 19% (n=16), one-sided p=0.5583 -> benefit not shown
- **va_g_fe - va_g_em, ambulance stopped time**: mean +0.12 [+0.00, +0.38] | median +0.00 [+0.00, +0.00] | first better in 0% (n=16); non-inferiority margin +1.0 s -> non-inferior
- **fva_fe - va_g_em, normal-traffic delay**: mean -0.59 [-1.93, +0.34] | median -0.03 [-0.54, +0.25] | first better in 50% (n=16), one-sided p=0.2384 -> benefit not shown
- **fva_fe - va_g_em, ambulance stopped time**: mean -0.19 [-0.50, +0.00] | median +0.00 [+0.00, +0.00] | first better in 12% (n=16); non-inferiority margin +1.0 s -> non-inferior

(two benefit tests: Bonferroni alpha 0.025 each)

## Descriptive

- act_sb_em - va_g_em: delay mean +0.87 [-1.03, +2.69] | median +0.57 [-0.11, +1.94] | first better in 38% (n=16) | EV stopped mean -1.12 [-4.12, +0.88] | median +0.00 [+0.00, +0.00] | first better in 19% (n=16)
- fuzzy - va_g_em: delay mean +0.75 [-0.89, +2.31] | median +0.91 [-0.05, +2.54] | first better in 31% (n=16) | EV stopped mean +1.12 [-2.00, +4.75] | median +0.00 [+0.00, +0.00] | first better in 12% (n=16)
- preempt - va_g_em: delay mean +5.96 [+3.24, +8.33] | median +7.48 [+4.00, +9.02] | first better in 12% (n=16) | EV stopped mean +3.19 [-0.38, +9.38] | median +0.00 [+0.00, +0.00] | first better in 12% (n=16)
