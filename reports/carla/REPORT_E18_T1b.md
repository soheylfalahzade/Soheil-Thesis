# Stage T1b - full-approach blackout TrustVA (min_d=0.0, busy, seeds 8100-8111)

| arm | n | delay_ng mean | median | p95_ng | lock | trust_mean | fallback_share |
|---|---|---|---|---|---|---|---|
| va_g | 11 | 9.02 | 8.56 | 41.8 | 0 | - | - |
| va_t | 12 | 7.15 | 6.46 | 33.2 | 0 | 0.63 | 0.37 |
| va_s | 12 | 7.07 | 6.21 | 32.3 | 0 | 0.66 | 0.34 |
| act_sb | 12 | 12.33 | 11.35 | 53.2 | 1 | - | - |

- va_s - va_g: mean -2.01 [-2.75, -1.30] | median -2.22 [-2.53, -0.54] | first better in 100% (n=11)
- va_s - va_t: mean -0.08 [-0.31, +0.14] | median +0.00 [-0.30, +0.12] | first better in 42% (n=12)
- va_t - va_g: mean -1.90 [-2.50, -1.30] | median -2.12 [-2.60, -1.17] | first better in 100% (n=11)
- va_s - act_sb: mean -5.26 [-6.40, -4.28] | median -4.85 [-5.97, -3.68] | first better in 100% (n=12)
