# E15 - va_g under injected sensing errors, level busy (CARLA, straight-only; descriptive)

Generated 2026-12-18 23:16. protocol_e15.json sha256 cce54f5eaada... Seeds 6000-6023. **all variants complete**

## Distribution of delay_ng_mean (s)

| variant | runs | mean | median | p90 | stuck veh/run | lock runs | undrained runs | switches/h |
|---|---|---|---|---|---|---|---|---|
| clean | 24 | 8.25 | 7.41 | 13.0 | 2.25 | 2 | 14 | 198 |
| sd3 | 24 | 8.17 | 5.93 | 14.6 | 2.04 | 3 | 12 | 203 |
| sd8 | 24 | 7.83 | 6.02 | 13.7 | 1.67 | 3 | 15 | 220 |
| miss20 | 24 | 7.48 | 5.44 | 12.9 | 1.88 | 3 | 12 | 229 |
| miss50 | 24 | 8.02 | 5.71 | 13.6 | 1.58 | 3 | 12 | 247 |
| delay2 | 24 | 8.75 | 8.35 | 11.4 | 1.62 | 3 | 9 | 187 |
| act_sb (E14b/c) | 24 | 9.43 | 8.88 | 14.4 | 1.71 | 2 | 9 | 173 |
| v4 (E14b/c) | 24 | 9.59 | 8.55 | 14.2 | 1.79 | 2 | 15 | 247 |

## Paired differences (negative = first is better)

- **sd3 - clean**: mean -0.08 [-1.14, +0.92] | median +0.00 [-0.29, +0.52] | first better in 38% (n=24)
- **sd3 - act_sb**: mean -1.26 [-2.25, -0.26] | median -1.12 [-2.51, +0.01] | first better in 71% (n=24)
- **sd3 - v4**: mean -1.42 [-2.38, -0.45] | median -1.75 [-2.54, -0.55] | first better in 79% (n=24)
- **sd8 - clean**: mean -0.42 [-1.58, +0.64] | median +0.17 [-0.78, +0.60] | first better in 38% (n=24)
- **sd8 - act_sb**: mean -1.60 [-2.73, -0.65] | median -0.90 [-1.54, -0.28] | first better in 75% (n=24)
- **sd8 - v4**: mean -1.76 [-2.66, -0.89] | median -1.68 [-2.43, -0.86] | first better in 83% (n=24)
- **miss20 - clean**: mean -0.77 [-1.82, +0.21] | median +0.09 [-1.45, +0.68] | first better in 46% (n=24)
- **miss20 - act_sb**: mean -1.94 [-3.12, -0.83] | median -1.07 [-2.92, -0.37] | first better in 75% (n=24)
- **miss20 - v4**: mean -2.11 [-3.20, -1.05] | median -1.93 [-3.13, -0.61] | first better in 83% (n=24)
- **miss50 - clean**: mean -0.24 [-1.37, +0.91] | median -0.06 [-0.57, +0.59] | first better in 50% (n=24)
- **miss50 - act_sb**: mean -1.41 [-2.50, -0.33] | median -1.01 [-2.38, -0.27] | first better in 79% (n=24)
- **miss50 - v4**: mean -1.58 [-2.36, -0.73] | median -1.61 [-2.32, -0.74] | first better in 83% (n=24)
- **delay2 - clean**: mean +0.50 [-0.30, +1.26] | median +0.73 [-0.21, +1.18] | first better in 33% (n=24)
- **delay2 - act_sb**: mean -0.68 [-1.29, -0.09] | median -0.52 [-1.35, +0.09] | first better in 67% (n=24)
- **delay2 - v4**: mean -0.84 [-1.92, +0.24] | median -0.84 [-1.86, +0.29] | first better in 62% (n=24)
- **clean - act_sb**: mean -1.18 [-2.15, -0.07] | median -0.91 [-2.25, -0.23] | first better in 71% (n=24)
- **clean - v4**: mean -1.34 [-2.47, -0.12] | median -1.80 [-2.49, -0.59] | first better in 79% (n=24)

## Determinism check: clean va_g (v13) vs stored va_g (E14b/E14c, v12)

- 24 seeds: 23 identical (|diff| < 1e-6), max |diff| 0.024 s, mean |diff| 0.001 s

