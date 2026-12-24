# Stage Fb - clean emergency scenarios (probe distances: {'A0': 45, 'A1': 60})

## Fb1: Single EV (busy, seeds 8200-8209)

| arm | n | crossed | EV stop mean/med | EV cross s | delay_ng mean | lock |
|---|---|---|---|---|---|---|
| va_g_em | 10 | 10/10 | 2.20 / 2.0 | 11.6 | 9.67 | 1 |
| va_g_fe | 10 | 10/10 | 2.20 / 2.0 | 11.7 | 9.73 | 1 |
| fva_fe | 10 | 10/10 | 2.30 / 2.0 | 11.9 | 9.25 | 0 |
| act_sb_em | 10 | 10/10 | 2.20 / 2.0 | 12.3 | 11.48 | 0 |
| preempt | 10 | 10/10 | 3.50 / 2.0 | 13.9 | 13.62 | 1 |

- va_g_fe - va_g_em (delay): mean +0.06 [-0.05, +0.21] | median +0.00 [+0.00, +0.01] | first better in 10% (n=10) | (EV stop): mean +0.00 [+0.00, +0.00] | median +0.00 [+0.00, +0.00] | first better in 0% (n=10)
- fva_fe - va_g_em (delay): mean -0.42 [-2.40, +1.32] | median +0.04 [-1.76, +1.85] | first better in 40% (n=10) | (EV stop): mean +0.10 [+0.00, +0.30] | median +0.00 [+0.00, +0.00] | first better in 0% (n=10)
- fva_fe - preempt (delay): mean -4.37 [-7.23, -1.84] | median -4.33 [-6.18, -1.69] | first better in 90% (n=10) | (EV stop): mean -1.20 [-2.70, +0.10] | median +0.00 [-2.50, +0.00] | first better in 30% (n=10)

## Fb2: Two opposing EVs (A0+A1 simultaneously, light, seeds 8250-8257)

| arm | n | both crossed | EV sum stop | EV gap | delay_ng mean |
|---|---|---|---|---|---|
| fuzzy | 8 | 8/8 | 10.38 | 6.38 | 4.81 |
| va_g_em | 8 | 8/8 | 10.38 | 5.12 | 2.69 |
| va_g_fe | 8 | 8/8 | 10.38 | 5.12 | 2.69 |
| fva_fe | 8 | 8/8 | 10.75 | 5.50 | 2.50 |
| preempt | 8 | 8/8 | 11.88 | 6.62 | 8.01 |
