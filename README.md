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
| Four cameras instead of simulator state | median `+0.68 s` delay, `p99` `341-406 ms` | 16 paired runs |
| Safety shell under injected faults | `0` violations | simulation only |
| Fuzzy Sugeno on 4 OSM city networks | lower mean loss than Max-Pressure in 3 of 4 | short runs, 3 seeds, see 2.3 |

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

### 2.3 Network study (SUMO)

The 1,082 published episodes are the **quick profile**: 360 s simulated time and 2 or 3 seeds. Treat the rankings as indicative. Raw rows are in [all_runs.csv](phase3_sumo_corridor/results/all_runs.csv).

<p align="center"><img src="assets/figures/phase3/fig_p3_city_maps.png" width="98%" alt="Four city networks"/></p>

Synthetic grids ([report](reports/sumo/REPORT.md)):

| Controller | Network loss (s) | Corridor loss (s) | p95 (s) | Spillback |
| :--- | :---: | :---: | :---: | :---: |
| actuated | 39.74 | 81.01 | 100.61 | 0.001 |
| fuzzy_sugeno | 48.69 | 85.25 | 120.32 | 0.000 |
| maxpressure | 51.44 | 101.63 | 131.68 | 0.000 |
| va_g | 56.24 | 101.75 | 135.00 | 0.001 |
| fixed | 57.72 | 126.58 | 148.23 | 0.005 |

City networks, mean network loss in seconds and spillback rate (9 runs per cell):

| City | actuated | fuzzy_sugeno | maxpressure | fixed |
| :--- | :---: | :---: | :---: | :---: |
| Amsterdam | 29.13 / 0.001 | 26.70 / 0.000 | 28.81 / 0.000 | 30.75 / 0.001 |
| Barcelona | 32.52 / 0.002 | 59.94 / 0.042 | 56.02 / 0.066 | 63.81 / 0.040 |
| Manhattan | 30.69 / 0.000 | 53.29 / 0.004 | 60.39 / 0.010 | 54.91 / 0.003 |
| Yazd | 33.81 / 0.022 | 41.99 / 0.048 | 45.32 / 0.084 | 42.22 / 0.042 |

`actuated` has the lowest loss in three cities. `fuzzy_sugeno` is first only in Amsterdam. It has less spillback than Max-Pressure in Barcelona, Manhattan and Yazd, but not less than fixed timing in Barcelona, Manhattan or Yazd. Many vehicles had not finished when the runs ended, and the emergency vehicle often did not arrive, so city-level emergency times are not reported here.

The safety shell test recorded `0` violations with the strict shell and `2,699` without it.

<p align="center">
<img src="assets/figures/phase3/fig1_budget_pareto.png" width="49%" alt="Camera budget"/>
<img src="assets/figures/phase3/fig4_multicity_oos.png" width="49%" alt="City comparison"/>
</p>
<p align="center">
<img src="assets/figures/phase3/fig2_perception_robustness.png" width="49%" alt="Perception error modes"/>
<img src="assets/figures/phase3/fig6_safety_and_latency.png" width="49%" alt="Safety and latency"/>
</p>
<p align="center">
<img src="assets/figures/phase3/fig3_ablation_forest.png" width="49%" alt="Ablation intervals"/>
<img src="assets/figures/phase3/fig5_ev_tradeoff.png" width="49%" alt="Emergency and traffic trade-off"/>
</p>

## 3. Claims and evidence

| Claim | Status | Source |
| :--- | :--- | :--- |
| Cascade halves mean latency | supported, with worse p95 | [latency JSON](phase1_perception/results_json/latency/image_cascade_bench2.json) |
| Stacking beats the best detector on emergency images | not supported | [COCO and holdout results](phase1_perception/results_json/results_coco/coco_final.json) |
| Tuned `va_g` beats three baselines | supported on straight-only traffic | [E17-B](reports/carla/REPORT_E17_B.md) |
| Safety shell blocks unsafe transitions | supported in simulation | [T3b](reports/carla/REPORT_E18_T3b.md) |
| Trust supervisor reduces blackout delay | supported, no gain from fuzziness | [T1b](reports/carla/REPORT_E18_T1b.md) |
| `fva_fe` beats plain preemption | supported | [Fb](reports/carla/REPORT_E18_Fb.md) |
| `fva_fe` beats non-fuzzy priority | not supported | [Fb](reports/carla/REPORT_E18_Fb.md) |
| Four-camera control runs under 1 s per step | supported, with higher delay | [Cam4](reports/carla/REPORT_E18_Cam4.md) |
| `fuzzy_sugeno` beats Max-Pressure on city networks | partial: 3 of 4, short runs | [SUMO](reports/sumo/REPORT.md) |
| Laplacian tomography helps under camera faults | not supported | [SUMO](reports/sumo/REPORT.md) |

## 4. Limits

- One CARLA intersection, straight-only traffic in the confirmation runs, no pedestrians and no protected turns.
- One image group accounts for 67.2% of the emergency holdout.
- Four-camera cells have 4 seeds each.
- The longer SUMO profile (900 s, up to 16 seeds) is not complete.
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
