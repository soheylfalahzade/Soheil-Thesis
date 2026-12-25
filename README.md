<div align="center">

<img src="assets/banner.svg" width="100%" alt="Traffic signal control with camera perception"/>

</div>

# Perception-driven traffic signal control with emergency priority

Three connected stages: vehicle detection, single-intersection control in CARLA 0.9.16, and sparse-camera network control in SUMO 1.27.1. All results come from simulation or public and collected image data. Nothing here has been tested on a real road.

## Main results

| Result | Value | Limit |
| :--- | :--- | :--- |
| Detector cascade, mean latency | `27.05` to `12.84-13.08 ms` | `p95` rises from `28.56` to `33.70-34.22 ms` |
| Detector fine-tuned on CARLA frames | mAP50 `0.940`, mAP50-95 `0.852` | simulator images, validation split |
| Actuated control `va_g` (CARLA) | 4 of 4 planned contrasts pass Holm correction | straight-only traffic, one intersection |
| Four cameras instead of simulator state | E18 median `+0.68 s`, E19 mean `+0.06 s`, E18 `p99` `341-406 ms` | 16 and 80 paired runs |
| Safety shell under injected faults | `0` violations | simulation only |
| Fuzzy Sugeno against Max-Pressure, city networks | supported in 4 of 8 cells, worse in 4 | full runs, simulation |

## Contents

- [1. Method](#1-method)
- [2. Results](#2-results)
- [3. Claims and evidence](#3-claims-and-evidence)
- [4. Limits](#4-limits)
- [5. Layout and quick start](#5-layout-and-quick-start)

## 1. Method

```mermaid
flowchart LR
    D["Grouped image data"] --> Y["YOLOv8n"]
    Y -->|uncertain frames| R["RT-DETR-l"]
    Y -->|fine-tune on CARLA frames| C["CARLA detector"]
    C --> T["4 camera ByteTrack"]
    T --> S["L3 sensor trust"] --> A["L1 actuated control"] --> Z["L0 safety shell"]
    T --> E["L2 emergency priority"] --> Z
    C -.->|error profile| N["SUMO network study"]
```

### 1.1 Detection

Images are grouped by 64-bit difference hash and sequence key so that near-duplicates do not cross data splits. The cascade sends an image to the heavy detector when the light detector reports any box with a score inside a band:

```math
E(x) = \mathbb{1}\left[\exists b \in B_L(x): lo \le s(b) < hi\right]
```

Two rules are used. The accuracy contrasts in 2.1 use a frozen band. The latency figures use bands chosen with a Clopper-Pearson risk bound at three tolerance levels. A frame with no light-detector box is never escalated.

<p align="center"><img src="assets/figures/phase1/fig_pipeline.png" width="95%" alt="Detection pipeline"/></p>

### 1.2 Intersection control

| Layer | Role |
| :--- | :--- |
| L0 `SafetyShell` | rolls back failed or late decisions and enforces minimum green, yellow and all-red |
| L1 `va_g` | extends green by arrival time, with 3 s gap-out and 20 s maximum green |
| L2 `fva_fe` | fuzzy arbitration for one or two emergency vehicles |
| L3 `va_s` | fuzzy trust score that falls back to queue pressure when the camera goes quiet |

### 1.3 Network study

Error profiles measured in CARLA are injected into SUMO on four synthetic grids and four OpenStreetMap areas (Amsterdam, Barcelona, Manhattan, Yazd), with cameras on 30% of signals unless a budget sweep says otherwise.

## 2. Results

### 2.1 Detection

| Method | 5-fold mAP50 | mAP50-95 | Params (M) | GFLOPs | Mean ms | p95 ms |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| YOLOv8n | `0.8815 ± 0.0203` | `0.7593 ± 0.0155` | 3.0 | 8.1 | 5.73 | 6.58 |
| RT-DETR-l | `0.9078 ± 0.0172` | `0.7923 ± 0.0173` | 32.8 | 109.2 | 27.05 | 28.56 |
| Faster R-CNN, 60 epochs | `0.8508 ± 0.0278` | `0.7035 ± 0.0236` | 43.3 | 559.9 | 71.40 | n/a |
| Cascade, α = 0.03 (25.3% escalated) | n/a | n/a | n/a | n/a | 12.84 | 34.22 |
| Cascade, α = 0.02 (26.3% escalated) | n/a | n/a | n/a | n/a | 13.07 | 34.18 |
| Cascade, α = 0.015 (26.7% escalated) | n/a | n/a | n/a | n/a | 13.08 | 33.70 |
| Stacking (LR), all three detectors | `0.9076 ± 0.0186` | `0.7453 ± 0.0166` | 79.1 | 677.2 | 103.90 | n/a |

Latency is the median over 5 rounds of 300 validation images on a laptop RTX 5060. GPU clocks varied between rounds.

| Paired contrast (95% CI) | Emergency holdout, 381 images | COCO val2017 subset, 2,500 images |
| :--- | :---: | :---: |
| Stacking minus RT-DETR-l | `+0.0003 [-0.0088, +0.0081]` | `+0.0197 [+0.0061, +0.0311]` |
| Soft average minus RT-DETR-l | `-0.0072 [-0.0311, +0.0032]` | `+0.0289 [+0.0141, +0.0423]` |
| WBF minus RT-DETR-l | `-0.0091 [-0.0296, +0.0019]` | `+0.0021 [-0.0175, +0.0182]` |
| Frozen cascade minus YOLOv8n | `+0.0299 [+0.0096, +0.0708]` | n/a |
| Frozen cascade minus RT-DETR-l | `-0.0291 [-0.0539, -0.0086]` | `-0.0449 [-0.0643, -0.0310]` |

Combining models helps on COCO, where two base detectors are close in accuracy. It does not help on the emergency holdout, where one detector dominates.

<p align="center">
<img src="assets/figures/phase1/fig_training_curves.png" width="49%" alt="Training curves"/>
<img src="assets/figures/phase1/fig_latency_tradeoff.png" width="49%" alt="Latency trade-off"/>
</p>
<p align="center">
<img src="assets/figures/phase1/fig_holdout_map50.png" width="49%" alt="Holdout mAP50"/>
<img src="assets/figures/phase1/fig_holdout_paired.png" width="49%" alt="Holdout contrasts"/>
</p>
<p align="center">
<img src="assets/figures/phase1/fig_failure_cases.png" width="49%" alt="Failure cases"/>
<img src="assets/figures/phase1/fig_gradcam.png" width="49%" alt="Grad-CAM maps"/>
</p>
<p align="center">
<img src="assets/figures/phase1/fig_confusion_methods.png" width="49%" alt="Confusion matrices"/>
<img src="assets/figures/phase1/fig_similarity.png" width="49%" alt="Hash similarity audit"/>
</p>

For CARLA, a YOLOv8n fold model was fine-tuned for 40 epochs at 960 px. Validation mAP50 went from `0.701` after epoch 1 to `0.940` (mAP50-95 `0.852`, precision `0.947`, recall `0.895`).

### 2.2 Intersection control (CARLA)

<p align="center"><img src="assets/figures/phase2/carla_scene_demo.gif" width="88%" alt="CARLA scene"/></p>

16 fresh seeds per arm, mean delay of ordinary vehicles in seconds ([report](reports/carla/REPORT_E17_B.md)):

| Arm | Stationary mean | p95 | Locked runs | Varying demand mean | p95 | Locked runs |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `va_g`, max green 20 s | 5.07 | 18.0 | 2 | 10.67 | 39.8 | 3 |
| `va_g`, max green 72 s | 6.60 | 29.9 | 1 | 12.21 | 41.9 | 6 |
| Webster average | 6.75 | 21.1 | 1 | 11.46 | 33.8 | 1 |
| `v4` queue pressure | 7.01 | 21.0 | 2 | 12.66 | 37.4 | 3 |
| Stop-bar actuated | 9.53 | 44.9 | 3 | 13.19 | 45.9 | 5 |

The tuned arm beats stop-bar actuated by `4.46 s` (stationary), `v4` by `1.93 s` and `1.99 s`, and Webster by `0.78 s` (varying). The last one is marginal (Holm p = `0.0475`, interval of the mean includes zero).

<p align="center"><img src="assets/figures/phase2/fig_p2_e17b_controllers.png" width="95%" alt="Controller comparison"/></p>

A gap-out of 5 s is worse than 3 s under load (`+1.03 s [+0.18, +2.02]`). Gaps of 2 to 4 s are not separable on mean delay ([report](reports/carla/REPORT_E17_GAP.md)).

<p align="center"><img src="assets/figures/phase2/fig_p2_gap_sensitivity.png" width="93%" alt="Gap sensitivity"/></p>

**Safety shell.** With 2% and 10% injected faults there were no phase jumps, short yellows or short greens ([report](reports/carla/REPORT_E18_T3b.md)).

**Camera blackout.** `va_s` changes delay by `-2.01 s [-2.75, -1.30]` against `va_g`, and performs the same as a non-fuzzy threshold version ([report](reports/carla/REPORT_E18_T1b.md)).

**Emergency priority.** Every arm got all emergency vehicles through (10/10 single, 8/8 opposing). `fva_fe` changes ordinary-vehicle delay by `-4.37 s [-7.23, -1.84]` against plain preemption. Against the non-fuzzy `va_g_em` the difference is `-0.42 s [-2.40, +1.32]`, so the gain comes mostly from arrival-time scheduling and is not evidence for the fuzzy part. These runs take vehicle positions from the simulator, not from cameras ([report](reports/carla/REPORT_E18_Fb.md)).

<p align="center"><img src="assets/figures/phase2/fig_p2_e18_safety_trust_ev.png" width="97%" alt="Safety, trust and priority"/></p>

**Four cameras.** All approach inputs come from four YOLOv8n and ByteTrack streams ([report](reports/carla/REPORT_E18_Cam4.md)):

| Load | Weather | Runs | Simulator state (s) | Cameras (s) | Difference (s) | p99 ms |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| light | clear | 4 | 2.41 | 2.97 | `+0.56 [+0.28, +0.87]` | 349 |
| light | fog | 4 | 2.41 | 3.79 | `+1.38 [+0.58, +2.04]` | 341 |
| busy | clear | 4 | 6.16 | 6.42 | `+0.27 [-1.53, +2.32]` | 406 |
| busy | fog | 4 | 6.16 | 7.65 | `+1.49 [-0.74, +3.72]` | 384 |

Over all 16 runs the mean difference is `+0.93 s [+0.12, +1.72]`. Recall of stopped vehicles is only `0.26-0.54`.

<p align="center"><img src="assets/figures/phase2/fig_p2_cam4_zero_api.png" width="95%" alt="Four-camera results"/></p>
<p align="center"><img src="assets/figures/phase2/fig_p2_mechanism_window.png" width="96%" alt="Signal behaviour over a time window"/></p>

<!--E19-->
#### Added seeds (E19)

<p align="center"><img src="assets/figures/phase2/carla_cam4.gif" width="95%" alt="Four-camera control, oblique and top views"/></p>
<p align="center"><img src="assets/figures/phase2/carla_ev.gif" width="95%" alt="Emergency priority run"/></p>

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
<!--/E19-->

### 2.3 Network study (SUMO)

<!--SUMO-->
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

<p align="center"><img src="assets/figures/phase3/fig_p3_city_maps.png" width="95%" alt="Four city networks"/></p>
<p align="center"><img src="assets/figures/phase3/sumo_yazd.gif" width="95%" alt="Yazd traffic under two controllers"/></p>
<p align="center"><img src="assets/figures/phase3/sumo_amsterdam.gif" width="95%" alt="Amsterdam traffic under two controllers"/></p>
<p align="center"><img src="assets/figures/phase3/full_city_delay.png" width="95%" alt="Delay by city"/></p>
<p align="center"><img src="assets/figures/phase3/full_forest.png" width="95%" alt="Paired contrasts"/></p>
<!--/SUMO-->

## 3. Claims and evidence

| Claim | Status | Source |
| :--- | :--- | :--- |
| Cascade halves mean latency | supported, with worse p95 | [latency JSON](phase1_perception/results_json/latency/image_cascade_bench2.json) |
| Stacking beats the best detector on emergency images | not supported | [COCO and holdout results](phase1_perception/results_json/results_coco/coco_final.json) |
| Tuned `va_g` beats three baselines | supported on straight-only traffic | [E17-B](reports/carla/REPORT_E17_B.md) |
| Safety shell blocks unsafe transitions | supported in simulation | [T3b](reports/carla/REPORT_E18_T3b.md) |
| Trust supervisor reduces blackout delay | supported, no gain from fuzziness | [T1b](reports/carla/REPORT_E18_T1b.md) |
| `fva_fe` beats plain preemption | supported | [Fb](reports/carla/REPORT_E18_Fb.md) |
| `fva_fe` beats non-fuzzy priority | not supported (30 new seeds) | [E19](reports/carla/REPORT_E19.md) |
| Four-camera control runs under 1 s per step | supported; E19 delay gap stays within the 2 s margin | [Cam4](reports/carla/REPORT_E18_Cam4.md) |
| `fuzzy_sugeno` beats Max-Pressure on city networks | partial: 4 of 8 cells | [full SUMO study](reports/sumo/REPORT_FULL.md) |
| Laplacian tomography helps under camera faults | not supported | [SUMO](reports/sumo/REPORT.md) |

## 4. Limits

- One CARLA intersection, straight-only traffic in the confirmation runs, no pedestrians and no protected turns.
- One image group accounts for 67.2% of the emergency holdout.
- The four-camera test has 4 seeds per cell in E18 and 20 new seeds per cell in E19.
- SUMO demand is synthetic, not measured counts, and each city is a compact district.
- Field use would need local data, night and glare tests, and certified conflict monitoring.

## 5. Layout and quick start

```text
assets/                  figures
phase1_perception/       dataset audit, training, cascade, result JSON
phase2_carla_control/    CARLA runners, controllers, offline tests, protocols
phase3_sumo_corridor/    rcc package, tests, run table
reports/                 CARLA and SUMO reports
tests/                   README consistency checks
```

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python tests/test_readme.py
(cd phase2_carla_control/code && python test_e18_offline.py)
(cd phase3_sumo_corridor && pip install -e . && python -m pytest)
```

SUMO integration tests are skipped when SUMO is not installed. Training and CARLA runs need the datasets, weights and simulator, which are not included.
