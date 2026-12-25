# E19: added seeds

Fresh seeds: 20 per camera cell and 30 per emergency arm. One Holm family of 7 contrasts.

| Contrast | Difference (s), 95% BCa | Holm p | Verdict |
| :--- | :--- | :--- | :--- |
| cameras minus simulator state, light ClearNoon | `+0.10 [-0.31, +0.49]` | 1.0000 | non-inferior |
| cameras minus simulator state, light Fog | `+0.18 [-0.22, +0.49]` | 1.0000 | non-inferior |
| cameras minus simulator state, busy ClearNoon | `+0.02 [-0.73, +0.77]` | 1.0000 | non-inferior |
| cameras minus simulator state, busy Fog | `-0.07 [-0.76, +0.73]` | 1.0000 | non-inferior |
| fva_fe minus preempt | `-5.42 [-6.81, -3.77]` | 0.0003 | supported |
| fva_fe minus va_g_em | `+0.27 [-0.33, +1.50]` | 1.0000 | non-inferior |
| fva_fe minus va_g_fe | `+0.27 [-0.32, +1.52]` | 1.0000 | non-inferior |

Pooled over 80 camera runs: `+0.06 s [-0.24, +0.37]` (cells share traffic seeds, so this interval is descriptive).

Emergency vehicles that crossed: `120` of `120`.
