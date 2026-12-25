# Full SUMO study

10880 runs. Each run simulates 900 s with 720 s of demand, then continues until the network is empty (cap 5,400 s). City cells use 32 seeds, averaged over three perception modes. The cost is time loss plus departure delay over all trips:

The Python hash seed is fixed at 0. Some controllers depend on set iteration order, so another seed shifts individual runs.

```math
D = \frac{1}{N}\sum_{i=1}^{N} (L_i + W_i)
```

| City | Cameras | actuated | fuzzy_sugeno | maxpressure | va_g | fixed |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Amsterdam | 30% | 65.1 | 79.6 | 70.9 | 132.4 | 190.8 |
| Amsterdam | 100% | 65.1 | 79.2 | 69.6 | 130.4 | 190.8 |
| Barcelona | 30% | 35.4 | 225.7 | 636.7 | 231.5 | 168.0 |
| Barcelona | 100% | 35.4 | 69.3 | 37.7 | 43.5 | 168.0 |
| Manhattan | 30% | 35.9 | 134.8 | 196.8 | 178.6 | 133.4 |
| Manhattan | 100% | 35.9 | 53.4 | 43.7 | 63.2 | 133.4 |
| Yazd | 30% | 217.1 | 528.6 | 1238.3 | 615.2 | 472.3 |
| Yazd | 100% | 217.1 | 298.2 | 373.0 | 334.0 | 472.3 |

- Fuzzy against `maxpressure`: lower delay with support in 4 of 8 cells, higher delay with support in 4.

- Fuzzy against `fixed`: lower delay with support in 5 of 8 cells, higher delay with support in 2.

- Fuzzy against `va_g`: lower delay with support in 6 of 8 cells, higher delay with support in 1.

- Fuzzy against `actuated`: lower delay with support in 0 of 8 cells, higher delay with support in 8.


`actuated` is SUMO's built-in controller. It senses every approach directly and bypasses the safety shell, so it is not a like-for-like camera baseline.

Mean teleports per city run: `0.35`. Runs with unfinished vehicles at the cap: `0`. A teleport marks a jam that SUMO removed, so cells with many teleports understate delay.

<details><summary>All primary contrasts (one Holm family)</summary>

| Contrast | Difference (s), 95% BCa | Holm p | Verdict |
| :--- | :--- | :--- | :--- |
| Amsterdam, 30% cameras, fuzzy minus maxpressure | `+8.73 [+7.18, +10.44]` | 0.0016 | harmful |
| Amsterdam, 30% cameras, fuzzy minus fixed | `-111.14 [-115.05, -107.47]` | 0.0016 | supported |
| Amsterdam, 30% cameras, fuzzy minus va_g | `-52.76 [-55.26, -50.44]` | 0.0016 | supported |
| Amsterdam, 30% cameras, fuzzy minus actuated | `+14.55 [+12.74, +16.66]` | 0.0016 | harmful |
| Amsterdam, 100% cameras, fuzzy minus maxpressure | `+9.55 [+8.01, +11.27]` | 0.0016 | harmful |
| Amsterdam, 100% cameras, fuzzy minus fixed | `-111.56 [-115.63, -107.62]` | 0.0016 | supported |
| Amsterdam, 100% cameras, fuzzy minus va_g | `-51.17 [-53.48, -48.44]` | 0.0016 | supported |
| Amsterdam, 100% cameras, fuzzy minus actuated | `+14.13 [+12.19, +16.23]` | 0.0016 | harmful |
| Barcelona, 30% cameras, fuzzy minus maxpressure | `-410.98 [-421.20, -400.63]` | 0.0016 | supported |
| Barcelona, 30% cameras, fuzzy minus fixed | `+57.73 [+49.88, +64.20]` | 0.0016 | harmful |
| Barcelona, 30% cameras, fuzzy minus va_g | `-5.72 [-19.10, +6.10]` | 0.3901 | inconclusive |
| Barcelona, 30% cameras, fuzzy minus actuated | `+190.31 [+184.94, +195.74]` | 0.0016 | harmful |
| Barcelona, 100% cameras, fuzzy minus maxpressure | `+31.62 [+29.38, +34.03]` | 0.0016 | harmful |
| Barcelona, 100% cameras, fuzzy minus fixed | `-98.68 [-106.16, -92.94]` | 0.0016 | supported |
| Barcelona, 100% cameras, fuzzy minus va_g | `+25.87 [+23.53, +28.41]` | 0.0016 | harmful |
| Barcelona, 100% cameras, fuzzy minus actuated | `+33.90 [+31.39, +36.59]` | 0.0016 | harmful |
| Manhattan, 30% cameras, fuzzy minus maxpressure | `-61.96 [-70.90, -54.50]` | 0.0016 | supported |
| Manhattan, 30% cameras, fuzzy minus fixed | `+1.42 [+0.10, +2.80]` | 0.1083 | inconclusive |
| Manhattan, 30% cameras, fuzzy minus va_g | `-43.75 [-51.89, -37.16]` | 0.0016 | supported |
| Manhattan, 30% cameras, fuzzy minus actuated | `+98.90 [+96.41, +102.62]` | 0.0016 | harmful |
| Manhattan, 100% cameras, fuzzy minus maxpressure | `+9.66 [+8.50, +10.96]` | 0.0016 | harmful |
| Manhattan, 100% cameras, fuzzy minus fixed | `-80.02 [-82.13, -77.78]` | 0.0016 | supported |
| Manhattan, 100% cameras, fuzzy minus va_g | `-9.83 [-13.75, -7.00]` | 0.0016 | supported |
| Manhattan, 100% cameras, fuzzy minus actuated | `+17.46 [+15.97, +19.55]` | 0.0016 | harmful |
| Yazd, 30% cameras, fuzzy minus maxpressure | `-709.65 [-728.39, -690.06]` | 0.0016 | supported |
| Yazd, 30% cameras, fuzzy minus fixed | `+56.32 [+45.35, +66.78]` | 0.0016 | harmful |
| Yazd, 30% cameras, fuzzy minus va_g | `-86.63 [-103.29, -67.61]` | 0.0016 | supported |
| Yazd, 30% cameras, fuzzy minus actuated | `+311.50 [+301.17, +323.70]` | 0.0016 | harmful |
| Yazd, 100% cameras, fuzzy minus maxpressure | `-74.74 [-80.39, -69.08]` | 0.0016 | supported |
| Yazd, 100% cameras, fuzzy minus fixed | `-174.08 [-180.43, -165.72]` | 0.0016 | supported |
| Yazd, 100% cameras, fuzzy minus va_g | `-35.81 [-43.03, -28.35]` | 0.0016 | supported |
| Yazd, 100% cameras, fuzzy minus actuated | `+81.11 [+74.66, +86.29]` | 0.0016 | harmful |

</details>

**Emergency vehicle travel time.** Arrival share: `1.000`.

| Contrast | Difference (s), 95% BCa | Holm p | Verdict |
| :--- | :--- | :--- | :--- |
| Amsterdam, gated minus none | `+0.88 [-4.62, +8.31]` | 0.8024 | inconclusive |
| Amsterdam, gated minus hard_preempt | `+5.91 [+0.25, +12.84]` | 0.2972 | inconclusive |
| Barcelona, gated minus none | `-83.34 [-96.93, -71.16]` | 0.0004 | supported |
| Barcelona, gated minus hard_preempt | `+13.91 [+4.43, +23.78]` | 0.0382 | harmful |
| Manhattan, gated minus none | `-23.03 [-31.94, -15.35]` | 0.0007 | supported |
| Manhattan, gated minus hard_preempt | `+16.16 [-14.92, +39.45]` | 0.4978 | inconclusive |
| Yazd, gated minus none | `-49.06 [-65.53, -31.38]` | 0.0007 | supported |
| Yazd, gated minus hard_preempt | `+24.69 [-9.13, +58.94]` | 0.4908 | inconclusive |

**Demand sensitivity** (mean delay, s):

| Demand | actuated | fixed | fuzzy_sugeno | maxpressure |
| :--- | :--- | :--- | :--- | :--- |
| high | 100.0 | 248.6 | 256.8 | 543.9 |
| low | 85.3 | 237.1 | 227.3 | 513.8 |

**Estimators under mixed camera faults:**

| Estimator | Delay (s) | MAPE |
| :--- | :--- | :--- |
| blind_prior | 54.10 | 0.024 |
| laplacian_tomography | 66.69 | 0.190 |
| neighbor_interp | 87.30 | 0.305 |
| reliability_tomography | 65.52 | 0.184 |

**Safety shell.** Violations with the strict shell: `0`. Without it: `80063`.
