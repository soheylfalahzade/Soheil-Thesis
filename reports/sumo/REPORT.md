# Benchmark Evaluation Report

Total completed episodes: **1082**

Profile: quick (360 s simulated time, 2 or 3 seeds). Rankings are indicative.

## Frozen Stage 1 Selection

- Selected controller: `actuated`
- Selected placement: `greedy_coverage`
- Selected estimator: `blind_prior`
- Selected EV pipeline: `ev_fused_hmm` + `confidence_gated_preempt`

## Stage 1: Multi-Topology Controller Summary (K/N = 30%)

| controller | network_loss_s | corridor_loss_s | p95_s | spillback_rate | ev_time_s |
|---|---|---|---|---|---|
| actuated | 39.74 | 81.01 | 100.61 | 0.001 | 180.88 |
| fuzzy_sugeno | 48.69 | 85.25 | 120.32 | 0.000 | 194.17 |
| maxpressure | 51.44 | 101.63 | 131.68 | 0.000 | 208.40 |
| mp_tomo_aware | 53.11 | 100.79 | 130.50 | 0.000 | 208.56 |
| mp_oaqe_aware | 53.49 | 100.38 | 130.40 | 0.000 | 208.81 |
| mp_aware | 53.70 | 102.30 | 133.54 | 0.000 | 208.85 |
| mp_bias_aware | 53.84 | 102.65 | 134.90 | 0.000 | 206.83 |
| va_g | 56.24 | 101.75 | 135.00 | 0.001 | 207.19 |
| fixed | 57.72 | 126.58 | 148.23 | 0.005 | 228.38 |

### Paired Contrasts (BCa 95% CI, Sign-Flip + Holm Correction)

| contrast | n | mean_diff [s] | BCa 95% CI | p_holm | dz | win_rate | verdict |
|---|---|---|---|---|---|---|---|
| mp_tomo_aware - actuated | 48 | +13.37 | [+9.97, +16.44] | 0.0004 | +1.14 | 0.17 | **harmful** |
| mp_tomo_aware - fixed | 48 | -4.61 | [-7.62, -1.58] | 0.0318 | -0.42 | 0.58 | **supported** |
| mp_tomo_aware - fuzzy_sugeno | 48 | +4.42 | [+2.06, +7.00] | 0.0070 | +0.50 | 0.38 | **harmful** |
| mp_tomo_aware - maxpressure | 48 | +1.67 | [+0.63, +2.90] | 0.0318 | +0.41 | 0.40 | **harmful** |
| mp_tomo_aware - mp_aware | 48 | -0.59 | [-1.61, +0.32] | 0.4970 | -0.17 | 0.56 | **non-inferior** |
| mp_tomo_aware - mp_bias_aware | 48 | -0.73 | [-1.63, +0.06] | 0.4104 | -0.24 | 0.54 | **non-inferior** |
| mp_tomo_aware - mp_oaqe_aware | 48 | -0.38 | [-1.07, +0.43] | 0.4970 | -0.14 | 0.58 | **non-inferior** |
| mp_tomo_aware - va_g | 48 | -3.13 | [-6.53, +0.99] | 0.4104 | -0.23 | 0.69 | **non-inferior** |

## Stage 2: Out-of-Sample Multi-City Generalization

| city | controller | network_loss_s | corridor_loss_s | ev_time_s | spillback_rate |
|---|---|---|---|---|---|
| Amsterdam | fuzzy_sugeno | 26.70 | 60.74 | 250.00 | 0.000 |
| Amsterdam | mp_tomo_aware | 28.33 | 54.72 | 250.00 | 0.001 |
| Amsterdam | mp_bias_aware | 28.35 | 54.51 | 250.00 | 0.001 |
| Amsterdam | mp_aware | 28.50 | 55.95 | 250.00 | 0.000 |
| Amsterdam | maxpressure | 28.81 | 56.99 | 250.00 | 0.000 |
| Amsterdam | actuated | 29.13 | 66.74 | 250.00 | 0.001 |
| Amsterdam | fixed | 30.75 | 46.35 | 250.00 | 0.001 |
| Amsterdam | va_g | 32.70 | 65.63 | 250.00 | 0.005 |
| Barcelona | actuated | 32.52 | 46.69 | 112.78 | 0.002 |
| Barcelona | mp_bias_aware | 53.89 | 144.55 | 250.00 | 0.067 |
| Barcelona | mp_aware | 55.95 | 155.90 | 250.00 | 0.066 |
| Barcelona | maxpressure | 56.02 | 153.24 | 250.00 | 0.066 |
| Barcelona | mp_tomo_aware | 57.58 | 157.37 | 250.00 | 0.065 |
| Barcelona | va_g | 58.47 | 144.61 | 234.11 | 0.050 |
| Barcelona | fuzzy_sugeno | 59.94 | 129.96 | 243.00 | 0.042 |
| Barcelona | fixed | 63.81 | 146.67 | 240.56 | 0.040 |
| Manhattan | actuated | 30.69 | 43.67 | 174.33 | 0.000 |
| Manhattan | mp_tomo_aware | 50.50 | 136.22 | 250.00 | 0.009 |
| Manhattan | fuzzy_sugeno | 53.29 | 95.99 | 247.00 | 0.004 |
| Manhattan | fixed | 54.91 | 111.90 | 248.89 | 0.003 |
| Manhattan | va_g | 56.09 | 97.29 | 249.22 | 0.011 |
| Manhattan | maxpressure | 60.39 | 119.07 | 250.00 | 0.010 |
| Manhattan | mp_bias_aware | 60.67 | 118.51 | 250.00 | 0.010 |
| Manhattan | mp_aware | 61.10 | 118.10 | 250.00 | 0.010 |
| Yazd | actuated | 33.81 | 55.74 | 250.00 | 0.022 |
| Yazd | fuzzy_sugeno | 41.99 | 60.89 | 250.00 | 0.048 |
| Yazd | fixed | 42.22 | 56.04 | 250.00 | 0.042 |
| Yazd | mp_tomo_aware | 42.68 | 48.01 | 250.00 | 0.079 |
| Yazd | va_g | 44.12 | 53.98 | 250.00 | 0.057 |
| Yazd | maxpressure | 45.32 | 60.44 | 250.00 | 0.084 |
| Yazd | mp_bias_aware | 45.85 | 58.20 | 250.00 | 0.088 |
| Yazd | mp_aware | 47.42 | 62.40 | 250.00 | 0.088 |

## Component Audit, Negative Results & Scope Limits

- **Tomography under heterogeneous camera faults:** `blind_prior` loss=45.01s (MAPE=0.024), `laplacian_tomography` loss=51.74s (MAPE=0.204), `neighbor_interp` loss=46.79s (MAPE=0.273), `reliability_tomography` loss=52.45s (MAPE=0.198)
- **Fuzzy Sugeno comparator:** mean network loss 48.69s vs actuated 39.74s (below actuated; lower loss than max-pressure on the synthetic grids).
- **SafetyShell fault injection:** strict shell total violations = **0** vs non-strict = **2699**.
- **Boundary conditions:** microscopic traffic uses SUMO car-following with empirical error interfaces; real-time video tracker latency (~104-174 ms p50-p99 from CARLA ByteTrack) exceeds 150 ms tail budgets under heavy fog unless decoupled asynchronously.

