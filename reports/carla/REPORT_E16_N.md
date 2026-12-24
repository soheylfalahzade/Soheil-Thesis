# Stage N - non-stationary demand (level busy, straight-only; mix shifts A0-heavy -> A1/A3-heavy at t=110 s; same total inflow)

Webster plans: average {'g0': 12.8, 'g1': 9.5}, time-of-day [[0.0, 24.1, 6.7], [110.0, 6.7, 16.0]]

| arm | runs | delay_ng mean | median | p90 | p95_ng | stuck/run | lock runs | undrained | switches/h | g_mean(fva) |
|---|---|---|---|---|---|---|---|---|---|---|
| va_g | 16 | 12.03 | 11.69 | 14.8 | 42.1 | 0.44 | 8 | 1 | 125 | - |
| fva | 16 | 11.90 | 11.15 | 14.5 | 44.1 | 0.56 | 6 | 3 | 128 | 0.96 |
| act_sb | 16 | 13.44 | 12.25 | 17.1 | 46.6 | 0.25 | 8 | 0 | 103 | - |
| v4 | 16 | 11.28 | 10.17 | 13.3 | 32.3 | 0.31 | 3 | 3 | 217 | - |
| webster_avg | 16 | 11.21 | 11.20 | 12.7 | 30.9 | 0.00 | 0 | 0 | 245 | - |
| webster_tod | 16 | 17.20 | 16.84 | 21.8 | 70.4 | 0.56 | 0 | 1 | 227 | - |

## Pre-declared primary contrasts (delay_ng_mean, paired; Holm over 3; X better when mean < 0 and Holm p < 0.05)

- **va_g - webster_avg**: mean +0.82 [-0.33, +1.88] | median +1.37 [-1.31, +2.16] | first better in 31% (n=16), p=0.9113, Holm p=0.9113 -> **not shown**
- **va_g - webster_tod**: mean -5.18 [-6.57, -3.94] | median -4.77 [-5.77, -3.20] | first better in 100% (n=16), p=0.0001, Holm p=0.0003 -> **supported**
- **fva - va_g**: mean -0.13 [-1.54, +1.61] | median -0.14 [-1.01, +0.00] | first better in 62% (n=16), p=0.4308, Holm p=0.8617 -> **not shown**

## Descriptive paired differences

- va_g - act_sb: mean -1.42 [-2.58, -0.34] | median -0.92 [-2.69, +0.32] | first better in 62% (n=16)
- va_g - v4: mean +0.75 [-0.36, +1.92] | median +1.05 [-0.89, +2.08] | first better in 38% (n=16)
- fva - act_sb: mean -1.54 [-2.92, -0.09] | median -1.30 [-3.64, +0.31] | first better in 69% (n=16)
- fva - webster_tod: mean -5.31 [-7.34, -2.83] | median -5.45 [-7.58, -3.54] | first better in 94% (n=16)
- webster_tod - webster_avg: mean +6.00 [+4.56, +7.64] | median +5.29 [+3.97, +7.03] | first better in 0% (n=16)
