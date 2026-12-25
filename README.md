<div align="center">

<img src="assets/banner.svg" width="100%" alt="Perception-driven traffic signal control banner"/>

<h1>Can Ordinary Cameras Run a City's Traffic Lights?</h1>

<p><strong>A three-stage engineering story: from catching a data leak in emergency-vehicle detection, to running an intersection from four live cameras with zero simulator shortcuts, to stress-testing 10,880 full multi-city episodes.</strong></p>

<img src="https://img.shields.io/badge/CARLA-0.9.16-00A8E8" alt="CARLA"/>
<img src="https://img.shields.io/badge/SUMO-1.27.1-2E8B57" alt="SUMO"/>
<img src="https://img.shields.io/badge/SUMO%20Full%20Runs-10%2C880%20%7C%200%20undrained-blue" alt="SUMO runs"/>
<img src="https://img.shields.io/badge/Zero--API%204--Cam%20Gap-%2B0.06%20s-brightgreen" alt="4-cam gap"/>
<img src="https://img.shields.io/badge/SafetyShell%20Violations-0%20vs.%2080%2C063-success" alt="SafetyShell"/>

</div>

---

### The Short Version

Imagine upgrading traffic lights without digging up asphalt for loop detectors or installing radio beacons on every ambulance. Ordinary intersection cameras already exist, and city budgets rarely cover every junction. This repository asks one practical question from end to end: **what actually breaks when cameras drive traffic lights, and how much of it can we fix?**

<p align="center">
  <img src="assets/figures/phase2/carla_cam4.gif" width="96%" alt="Four live GPU cameras controlling a CARLA intersection"/>
</p>
<p align="center"><strong>Figure 1 — Zero-API Live Control in CARLA 0.9.16.</strong> Four concurrent GPU ByteTrack cameras monitor all incoming approaches (A0-A3) and feed vehicle positions and speeds directly to the signal controller with zero simulator state API. <em>All simulation results come from CARLA/SUMO and collected datasets; nothing here has been tested on a real road.</em></p>

| Stage | Core Question | Verified Headline | Honest Limit |
| :--- | :--- | :--- | :--- |
| **1. Vision** | Can a fast detector call a heavy model only when unsure? | Mean GPU latency cut **52%** (`27.05` to `12.84-13.08 ms`); CARLA fine-tune **mAP50 `0.940`** | `p95` rises (`28.56` to `33.70-34.22 ms`); stacking gave no gain over RT-DETR-l on emergency data |
| **2. Single Junction** | Can a camera-driven controller beat industrial baselines safely? | `va_g` (`max_green=20 s`) passed **4/4 Holm tests**; 4 live cameras matched oracle API (**`+0.06 s`** pooled, `p99 = 341-406 ms`) | Confirmation runs are straight-only on one intersection; `fva_fe` tied non-fuzzy `va_g_em` |
| **3. City Networks** | What happens when only **30%** of intersections get cameras? | Across **10,880** drained SUMO runs (`0` unfinished), `SafetyShell` logged **`0` violations** vs. `80,063`; `fuzzy_sugeno` beat Max-Pressure in **4 of 8** city-budget cells | Max-Pressure beat `fuzzy_sugeno` in the other 4 cells; SUMO's built-in `actuated` bypassed the shell |

---

### Follow the Story

- [Chapter 1. Learning to See Fast Enough (and Catching Our Own Leak)](#chapter-1-learning-to-see-fast-enough-and-catching-our-own-leak)
- [Chapter 2. Why Our First Controllers Failed at a Live Intersection](#chapter-2-why-our-first-controllers-failed-at-a-live-intersection)
- [Chapter 3. Adding Brakes, Sirens, and a Watchdog](#chapter-3-adding-brakes-sirens-and-a-watchdog)
- [Chapter 4. Cutting the Oracle Wire: Four Live Cameras on One GPU](#chapter-4-cutting-the-oracle-wire-four-live-cameras-on-one-gpu)
- [Chapter 5. Scaling Out to Four Real Cities (10,880 Full Runs)](#chapter-5-scaling-out-to-four-real-cities-10880-full-runs)
- [Chapter 6. Honest Ledger: Claims, Limits, and Quick Start](#chapter-6-honest-ledger-claims-limits-and-quick-start)

---

## Chapter 1. Learning to See Fast Enough (and Catching Our Own Leak)

Every smart intersection starts with perception: spot ordinary cars, spot ambulances, police cars, and firetrucks, and do it fast enough to fit inside a one-second signal cycle.

We trained and audited three distinct detectors on a grouped dataset of **13,161** images (`YOLOv8n`, `RT-DETR-l`, and `Faster R-CNN`). Before looking at a single accuracy score, we ran a 64-bit difference-hash (`dHash`) duplicate audit. That audit caught our first surprise: video-derived frames were silently leaking across random splits, and a single image cluster (**Group 731**) made up **67.2%** of the emergency holdout while linking to `143` training-only images. We grouped connected components strictly before cross-validation and kept a non-Group-731 breakdown alongside every holdout table.

Our second surprise came from model combination. Running all three detectors sequentially (`79.1 M` parameters, `677.2 GFLOPs`, `103.90 ms/img`) and stacking them helped on balanced **`COCO val2017`** (`+0.0197` for LR stacking, `+0.0289` for soft score averaging over `RT-DETR-l`), where the top two detectors had similar strength (`0.7584` vs. `0.7635`). On the emergency dataset, where `RT-DETR-l` (`0.9078`) already outclassed `Faster R-CNN` (`0.8508`), stacking gave **`+0.0003 [-0.0088, +0.0081]`**, no real gain for triple the compute.

Instead of paying for all three models on every frame, we built a **light-to-heavy cascade**: run `YOLOv8n` (`5.73 ms`) on every image, and escalate to `RT-DETR-l` (`27.05 ms`) only when at least one detection lands in an uncertain confidence band:

```math
E(x; \mathrm{lo}, \mathrm{hi}) = \mathbf{1}\!\left[\exists\, b \in B_L(x) : \mathrm{lo} \le s(b) < \mathrm{hi}\right]
```

<p align="center">
  <img src="assets/figures/phase1/fig_pipeline.png" width="96%" alt="Stage 1 detection cascade and leakage audit pipeline"/>
</p>
<p align="center"><strong>Figure 2 — Leakage-Audited Cascade &amp; Evaluation Pipeline.</strong> Connected-component grouping (`dHash`) isolates near-duplicate video frames before comparing single detectors, full-cost combinations, and light-to-heavy cascade routing.</p>

About **25 to 27%** of frames needed the heavy model. That cut mean live GPU latency from **`27.05 ms`** down to **`12.84-13.08 ms`** (a **52%** drop), while raising `p95` tail latency from `28.56 ms` to `33.70-34.22 ms` when heavy calls hit. One honest catch: frames where `YOLOv8n` emitted zero boxes never escalated, creating an irreducible loss floor (`0.0268`) that broke tight validation-calibrated risk control (`alpha <= 0.02`) under cluster shift.

<p align="center">
  <img src="assets/figures/phase1/fig_latency_tradeoff.png" width="94%" alt="Cascade live latency trade-off"/>
</p>
<p align="center"><strong>Figure 3 — Live GPU Speed-Accuracy Trade-Off.</strong> Escalating uncertain frames cuts mean inference latency in half (`12.84-13.08 ms` vs. `27.05 ms` for `RT-DETR-l`) while keeping `mAP50` close to the heavy model.</p>

<p align="center">
  <img src="assets/figures/phase1/fig_holdout_paired.png" width="92%" alt="Paired holdout differences with 10,000 BCa intervals"/>
</p>
<p align="center"><strong>Figure 4 — Paired Holdout Contrasts (`B = 10,000` BCa 95% CI).</strong> Full-cost stacking (`LR`) and soft averaging show intervals crossing zero against `RT-DETR-l` on emergency imagery, confirming that single-model dominance leaves no headroom for fusion.</p>

<p align="center">
  <img src="assets/figures/phase1/fig_failure_cases.png" width="90%" alt="Diagnostic failure cases in the cascade"/>
</p>
<p align="center"><strong>Figure 5 — Diagnostic Holdout Failure Cases.</strong> Visual audit of (a) uncertain predictions rescued by `RT-DETR-l` escalation, (b) zero-box light misses creating an irreducible floor, (c) dense Group 731 clutter, and (d) unlabeled background cars outside emergency classes.</p>

<p align="center">
  <img src="assets/figures/phase1/fig_gradcam.png" width="90%" alt="Grad-CAM spatial attention comparison"/>
</p>
<p align="center"><strong>Figure 6 — Emergency-Class Grad-CAM Attention Comparison.</strong> Spatial activation maps from `YOLOv8n` (center) vs. `RT-DETR-l` (right) on held-out scenes, illustrating tighter attention by the heavy transformer on occluded and cluttered emergency vehicles.</p>

To bridge into simulation, we fine-tuned a `YOLOv8n` fold model on **CARLA** camera frames (`40` epochs, `imgsz=960`). Validation `mAP50` climbed from `0.701` after epoch 1 to **`0.940`** (`mAP50-95 = 0.852`, `precision = 0.947`, `recall = 0.895`).

<details>
<summary><strong>Click to expand Stage 1 numbers and extra diagnostic plots (CV, confusion matrices, similarity audit)</strong></summary>

| Method | 5-fold mAP50 | mAP50-95 | Params (M) | GFLOPs | Mean (ms) | `p95` (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `YOLOv8n` (light) | `0.8815 ± 0.0203` | `0.7593 ± 0.0155` | `3.0` | `8.1` | `5.73` | `6.58` |
| `RT-DETR-l` (heavy) | `0.9078 ± 0.0172` | `0.7923 ± 0.0173` | `32.8` | `109.2` | `27.05` | `28.56` |
| `Faster R-CNN` (60 ep) | `0.8508 ± 0.0278` | `0.7035 ± 0.0236` | `43.3` | `559.9` | `71.40` | n/a |
| Cascade (`alpha=0.03`, 25.3% esc.) | n/a | n/a | n/a | n/a | `12.84` | `34.22` |
| Cascade (`alpha=0.02`, 26.3% esc.) | n/a | n/a | n/a | n/a | `13.07` | `34.18` |
| Cascade (`alpha=0.015`, 26.7% esc.) | n/a | n/a | n/a | n/a | `13.08` | `33.70` |
| Full-cost stacking (LR) | `0.9076 ± 0.0186` | `0.7453 ± 0.0166` | `79.1` | `677.2` | `103.90` | n/a |

| Paired contrast (95% BCa CI) | Emergency holdout (`381` imgs) | COCO `val2017` test (`2,500` imgs) |
| :--- | :---: | :---: |
| Stacking (LR) minus `RT-DETR-l` | `+0.0003 [-0.0088, +0.0081]` | `+0.0197 [+0.0061, +0.0311]` |
| Soft average minus `RT-DETR-l` | `-0.0072 [-0.0311, +0.0032]` | `+0.0289 [+0.0141, +0.0423]` |
| WBF minus `RT-DETR-l` | `-0.0091 [-0.0296, +0.0019]` | `+0.0021 [-0.0175, +0.0182]` |
| Frozen cascade minus `YOLOv8n` | `+0.0299 [+0.0096, +0.0708]` | n/a |
| Frozen cascade minus `RT-DETR-l` | `-0.0291 [-0.0539, -0.0086]` | `-0.0449 [-0.0643, -0.0310]` |

<p align="center">
  <img src="assets/figures/phase1/fig_training_curves.png" width="90%" alt="Training curves"/>
</p>
<p align="center"><sub>5-fold validation mAP50 progression across training epochs for YOLOv8n, RT-DETR-l, and Faster R-CNN.</sub></p>

<p align="center">
  <img src="assets/figures/phase1/fig_confusion_methods.png" width="94%" alt="Confusion matrices"/>
</p>
<p align="center"><sub>Class-wise confusion comparison across single detectors and combination rules.</sub></p>

<p align="center">
  <img src="assets/figures/phase1/fig_similarity.png" width="92%" alt="dHash similarity audit"/>
</p>
<p align="center"><sub>Perceptual-hash near-duplicate sweep illustrating why non-Group-731 evaluation is separated from clustered holdout images.</sub></p>

<p align="center">
  <img src="assets/figures/phase1/fig_holdout_map50.png" width="92%" alt="Holdout mAP50 summary"/>
</p>
<p align="center"><sub>Four-class vs. three-class emergency mAP50 with 10,000-resample BCa intervals.</sub></p>

</details>

---

## Chapter 2. Why Our First Controllers Failed at a Live Intersection

Seeing cars is only useful if the traffic light acts smartly. When we plugged a direct fuzzy controller into a live **CARLA 0.9.16** intersection (`Town05_Opt`), it kept losing to simple queue-pressure control in light and medium traffic (`5.49 s` vs. `2.82 s` stopped time). So we ran a series of dead-end checks before discovering the real cause:

- Adding a static switch margin or raising minimum green (`T7`) pushed max wait from `~12 s` up to `33-57 s`.
- Subtracting straight-exit occupancy (`T10`) and holding all-red longer (`E13-D`, `3-4 s`) both made delay worse.
- Extending all-red via a box-clearance interlock (`v4_il`) did not stop gridlocks either.

**The real bug was a blind spot in the input adapter.** Every earlier controller only counted cars moving slower than `0.5 m/s` (completely stopped). Moving platoons cruising toward a green light were invisible, so the signal routinely slammed red in their faces.

Once we passed **arrival time (ETA)** of approaching vehicles to the controller, a classic vehicle-actuated rule (`va_g`) pulled ahead across light, medium, and heavy loads (`E13`). Two final sweeps locked down its parameters without overfitting:

- **Maximum green (`E17-B`, `16` fresh seeds):** Cutting `max_green` from `72 s` to **`20 s`** passed **all 4 of 4 Holm-corrected contrasts**, beating stop-bar actuated (`-4.46 s`, `p = 0.0004`), queue-pressure `v4` (`-1.93 s` stationary, `-1.99 s` varying demand), and even `webster_avg` under shifting demand (`-0.78 s`, `p = 0.0475`, interval includes zero).
- **Gap-out passage time (`E17-GAP`, `12` fresh seeds):** Sweeping `passage` across `2, 3, 4, 5 s` confirmed **`3.0 s`** (`2 × h`, where measured saturation headway is `h = 1.5 s`): `5.0 s` was significantly worse in busy flow (`+1.03 s [+0.18, +2.02]`, `p95 = 34.3 s`), `4.0 s` triggered `4` locked runs (vs. `0` at `3.0 s`), and `2.0 s` switched more often in light flow.

<p align="center">
  <img src="assets/figures/phase2/fig_p2_e17b_controllers.png" width="94%" alt="CARLA E17-B confirmatory controller comparison"/>
</p>
<p align="center"><strong>Figure 7 — E17-B Confirmatory Evaluation (`n = 16` Fresh Seeds).</strong> Tuning `max_green = 20 s` prevents phase over-holding and beats industrial stop-bar actuated (`act_sb`), `v4`, and `webster_avg` under both stationary and shifting demands.</p>

<p align="center">
  <img src="assets/figures/phase2/fig_p2_gap_sensitivity.png" width="92%" alt="CARLA gap-out sensitivity sweep"/>
</p>
<p align="center"><strong>Figure 8 — Gap-Out Passage Time Sensitivity (`n = 12` Seeds).</strong> A `3.0 s` gap threshold (`2 × h`) achieves zero locks and lowest tail delay (`p95 = 23.8 s`), whereas `5.0 s` causes a statistically significant delay penalty (`+1.03 s`).</p>

<p align="center">
  <img src="assets/figures/phase2/fig_p2_mechanism_window.png" width="95%" alt="Second-by-second CARLA signal phase and vehicle crossing trace"/>
</p>
<p align="center"><strong>Figure 9 — Second-by-Second Mechanism Trace (`Cam4_cam_busy_ClearNoon`).</strong> Live phase timeline (`Phase 0 EW` vs. `Phase 1 NS`, yellow and all-red clearance bands) aligned with individual vehicle crossing speeds under zero-API camera control.</p>

<details>
<summary><strong>Click to expand E17-B confirmatory numbers (16 fresh seeds, mean ordinary delay [s])</strong></summary>

| Arm | Stationary mean | p95 | Locks | Varying mean | p95 | Locks |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `va_g`, max green 20 s | `5.07` | `18.0` | `2` | `10.67` | `39.8` | `3` |
| `va_g`, max green 72 s | `6.60` | `29.9` | `1` | `12.21` | `41.9` | `6` |
| Webster average | `6.75` | `21.1` | `1` | `11.46` | `33.8` | `1` |
| `v4` queue pressure | `7.01` | `21.0` | `2` | `12.66` | `37.4` | `3` |
| Stop-bar actuated (`act_sb`) | `9.53` | `44.9` | `3` | `13.19` | `45.9` | `5` |

</details>

---
## Chapter 3. Adding Brakes, Sirens, and a Watchdog

Winning on normal traffic is not enough if one software stall produces two green lights at once, or one blinded camera freezes a lane. So we wrapped `va_g` inside a **four-layer architecture** where deterministic safety always overrides intelligence:

```mermaid
flowchart LR
    C["4x Live Cameras\nYOLOv8n + ByteTrack"] --> L3["L3: Fuzzy Trust (va_s)\nFallback if camera goes quiet"]
    L3 --> L1["L1: Actuated ETA (va_g)\ngap=3s, max_green=20s"]
    C --> L2["L2: EV Priority (fva_fe)\nSlack arbitration"]
    L1 --> L0["L0: Strict SafetyShell\nRollback + FSM gate"]
    L2 --> L0
    L0 --> S["Signal Heads\n0 unsafe transitions"]
```

Three focused CARLA experiments (`E18` and `E19`) put each layer under fire:

1. **L0 Strict `SafetyShell` (`T3b`, `n=10`):** Even when we injected **`56` exceptions + `51` deadline misses** (`shell2`) and **`289` exceptions + `241` deadline misses** (`shell10`), violations stayed **`0 / 0 / 0`** (phase jumps, short yellows, short greens), adding just `+0.10 s` to mean delay (`4.55` to `4.65 s`).
2. **L3 Trust Supervisor (`T1b`, `n=12`, full blackout):** Earlier mild `>9 m` blackouts failed to trigger fallback. Once we blacked out the entire approach (`min_d = 0`), unmonitored `va_g` climbed to `9.02 s` and `act_sb` hit `12.33 s`. Fuzzy trust supervisor **`va_s`** dropped delay to **`7.07 s`** (`-2.01 s [-2.75, -1.30]` vs. `va_g`, winning `100%` of seeds) and matched the crisp threshold `va_t` (`7.15 s`, diff `-0.08 s`), showing the value comes from monitoring trust itself rather than fuzziness alone.
3. **L2 Emergency Priority (`Fb1/Fb2` and `E19`, `30` fresh seeds/arm):** Every single ambulance crossed (`10/10` single, `8/8` opposing dual, **`120/120` in E19**). **`fva_fe`** cut ordinary vehicle delay by **`-5.42 s [-6.81, -3.77]`** against naive preemption (`Holm p = 0.0003`, `7.49 s` vs. `12.64 s`, `box_jam` `0.0` for `va_g_fe`). In E18 (`Fb1`, `n=10`), `fva_fe` cut ordinary delay by `-4.37 s [-7.23, -1.84]` against naive preemption and differed by `-0.42 s [-2.40, +1.32]` against `va_g_em`, showing that the savings came mostly from arrival-time slack scheduling rather than the fuzzy curve.

<p align="center">
  <img src="assets/figures/phase2/carla_ev.gif" width="94%" alt="Emergency vehicle priority scenario in CARLA"/>
</p>
<p align="center"><strong>Figure 10 — Live CARLA Emergency Priority (`fva_fe`).</strong> Camera-based emergency scheduling clears an approaching ambulance without halting perpendicular queues unnecessarily.</p>

<p align="center">
  <img src="assets/figures/phase2/fig_p2_e18_safety_trust_ev.png" width="95%" alt="E18 SafetyShell, Trust Supervisor, and EV Priority"/>
</p>
<p align="center"><strong>Figure 11 — Three-Layer Resilience Verification (`E18`).</strong> (a) Zero signal violations under `289` injected exceptions and `241` stalls (`T3b`), (b) trust supervision under full approach blackout (`T1b`), and (c) ordinary-traffic delay savings during single and dual opposing emergency runs (`Fb1/Fb2`).</p>

---

## Chapter 4. Cutting the Oracle Wire: Four Live Cameras on One GPU

Up to this point, cameras fed only part of the intersection. In `E18-Cam4` (`n=16` runs) and then **`E19-Cam4` (`n=80` fresh paired runs)**, we cut the simulator state wire completely on **all four approaches (`A0-A3`)**. Four concurrent GPU `YOLOv8n + ByteTrack` servers (`1,979 / 8,151 MiB` VRAM total) projected bottom-center bounding boxes onto the ground plane and fed `arr`, `queue`, and `wait_s` straight into `va_g`.

| Cell (`E19`, `n=20/cell`) | Simulator State [s] | 4 Live Cameras [s] | `4-CAM minus API` (95% BCa) | Holm `p` | Verdict |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `light`, `ClearNoon` | `2.57` | `2.67` | `+0.10 [-0.31, +0.49]` | `1.0000` | non-inferior |
| `light`, `Fog` | `2.57` | `2.75` | `+0.18 [-0.22, +0.49]` | `1.0000` | non-inferior |
| `busy`, `ClearNoon` | `7.05` | `7.07` | **`+0.02 [-0.73, +0.77]`** | `1.0000` | non-inferior |
| `busy`, `Fog` | `7.05` | `6.99` | **`-0.07 [-0.76, +0.73]`** | `1.0000` | non-inferior |

Pooled across all **`80` E19 camera runs** (including dense fog), the gap between four live cameras and omniscient simulator state was just **`+0.06 s [-0.24, +0.37]`**. Combined 4-camera `p99` processing time stayed between **`341` and `406 ms`** (E18 timing), well inside the `1,000 ms` control period.

<p align="center">
  <img src="assets/figures/phase2/fig_p2_cam4_zero_api.png" width="93%" alt="Four-camera zero-API accuracy and real-time latency"/>
</p>
<p align="center"><strong>Figure 12 — Zero-API Four-Camera Performance &amp; Real-Time Headroom.</strong> Closed-loop vehicle delay (`4-CAM` vs. `API`), ground-plane counting MAE (`0.10-0.33` vehicles), and combined 4-camera `p99` perception latency (`341-406 ms` vs. the `1,000 ms` cycle limit).</p>

<details>
<summary><strong>Click to expand E18-Cam4 pilot table (n=4/cell, RTX 5060 GPU)</strong></summary>

| Load | Weather | Simulator [s] | Cameras [s] | Difference (95% BCa) | p99 [ms] |
| :--- | :--- | :---: | :---: | :---: | :---: |
| light | ClearNoon | `2.41` | `2.97` | `+0.56 [+0.28, +0.87]` | `349` |
| light | Fog | `2.41` | `3.79` | `+1.38 [+0.58, +2.04]` | `341` |
| busy | ClearNoon | `6.16` | `6.42` | `+0.27 [-1.53, +2.32]` | `406` |
| busy | Fog | `6.16` | `7.65` | `+1.49 [-0.74, +3.72]` | `384` |

Pooled over all 16 E18 paired runs: `+0.93 s [+0.12, +1.72]` (median `+0.68 s [+0.06, +1.71]`).

</details>

---

## Chapter 5. Scaling Out to Four Real Cities (`10,880` Full Runs)

One intersection does not prove a city works. A controller that shines alone can dump queues into neighboring blocks, and real municipal budgets rarely put cameras on every junction. To test network scale, we injected the measured CARLA perception error profiles into **SUMO 1.27.1** across **four synthetic topologies** and **four real OpenStreetMap districts** (`Amsterdam`, `Barcelona`, `Manhattan`, `Yazd`).

Every single one of the **`10,880` episodes** ran `900 s` of traffic plus full clearance until the network emptied (`cap 5,400 s`): **`0` unfinished vehicles** and only **`0.35` mean teleports per city run** (`1.1` overall).

<p align="center">
  <img src="assets/figures/phase3/fig_p3_city_maps.png" width="90%" alt="Four real OpenStreetMap road networks compiled for SUMO"/>
</p>
<p align="center"><strong>Figure 13 — Real-City Testbeds Compiled from OpenStreetMap.</strong> Street topologies and signalized intersections (red nodes) for Amsterdam (`19` TLS), Barcelona (`22` TLS), Manhattan (`24` TLS), and Yazd (`16` TLS).</p>

<p align="center">
  <img src="assets/figures/phase3/sumo_yazd.gif" width="84%" alt="Yazd SUMO animation: Max-Pressure vs Fuzzy Sugeno"/>
</p>
<p align="center"><strong>Figure 14 — Yazd Network Dynamics (`Max-Pressure` vs. `Fuzzy Sugeno`).</strong> Under 30% sparse camera coverage, `fuzzy_sugeno` prevents downstream queue spillback (red = stopped vehicles) and cuts mean delay from `1,238.3 s` to `528.6 s`.</p>

<p align="center">
  <img src="assets/figures/phase3/sumo_amsterdam.gif" width="84%" alt="Amsterdam SUMO animation: Max-Pressure vs Fuzzy Sugeno"/>
</p>
<p align="center"><strong>Figure 15 — Amsterdam Network Dynamics (`Max-Pressure` vs. `Fuzzy Sugeno`).</strong> On Amsterdam's compact canal grid, `maxpressure` keeps a small edge (`69.6-70.9 s` vs. `79.2-79.6 s`), highlighting how street geometry shifts the optimal controller.</p>

**The big network surprise: sparsity flips the winner.** When every intersection had a camera (`100%`), `maxpressure` beat `fuzzy_sugeno` on tight grids (`Barcelona 37.7 vs. 69.3 s`, `Manhattan 43.7 vs. 53.4 s`). When budgets tightened to **30% cameras**, **`fuzzy_sugeno`** cut delay dramatically against `maxpressure` in three of the four cities (**`Barcelona: 225.7 vs. 636.7 s`**, **`Manhattan: 134.8 vs. 196.8 s`**, **`Yazd: 528.6 vs. 1,238.3 s`**), and still beat `maxpressure` at `100%` in Yazd (`298.2 vs. 373.0 s`). Across all 8 city-budget cells, `fuzzy_sugeno` beat `maxpressure` in **4 cells** and lost in **4**.

Meanwhile, `va_g` struggled under `30%` cameras because it was built assuming full approach visibility, though at `Yazd 100%` it reached **`334.0 s`** (`ev_time = 889.5 s`, `0.0` teleports), beating `maxpressure` (`373.0 s`).

<p align="center">
  <img src="assets/figures/phase3/full_city_delay.png" width="94%" alt="Mean delay across four real cities and two camera budgets"/>
</p>
<p align="center"><strong>Figure 16 — Four-City Mean Vehicle Delay Under `30%` vs. `100%` Camera Budgets.</strong> `fuzzy_sugeno` cuts heavy delay spikes under `30%` sparse placement in Barcelona, Manhattan, and Yazd, while `maxpressure` leads under `100%` cameras in dense grids.</p>

<p align="center">
  <img src="assets/figures/phase3/full_forest.png" width="88%" alt="Forest plot of paired differences across cities and budgets"/>
</p>
<p align="center"><strong>Figure 17 — Paired Delay Differences Across All City × Budget Cells (`n = 96` per Row).</strong> Points left of zero favour `fuzzy_sugeno` over `maxpressure`, `va_g`, and `fixed`; 95% bootstrap intervals distinguish consistent wins from grid-specific reversals.</p>

- **Network-wide safety shell:** Across injected software faults in SUMO, strict `SafetyShell` logged **`0` violations** versus **`80,063` violations** without it.
- **Emergency vehicles across cities:** `100%` arrived. Confidence-gated priority beat no priority in **`Barcelona (-83.34 s, Holm p=0.0004)`**, **`Manhattan (-23.03 s, p=0.0007)`**, and **`Yazd (-49.06 s, p=0.0007)`**; in congested Barcelona, hard preemption was faster (`+13.91 s` for gated).
- **What failed:** Laplacian tomography (`66.69 s`, `MAPE=0.190`) lost to `blind_prior` (`54.10 s`, `MAPE=0.024`) under mixed camera faults.

<details>
<summary><strong>Click to expand full 4-city SUMO table &amp; auto-verified statistical block (10,880 episodes)</strong></summary>

| City | Cameras | `actuated`* | `fuzzy_sugeno` | `maxpressure` | `va_g` | `fixed` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Amsterdam | 30% | `65.1` | `79.6` | `70.9` | `132.4` | `190.8` |
| Amsterdam | 100% | `65.1` | `79.2` | `69.6` | `130.4` | `190.8` |
| Barcelona | 30% | `35.4` | **`225.7`** | `636.7` | `231.5` | `168.0` |
| Barcelona | 100% | `35.4` | `69.3` | `37.7` | `43.5` | `168.0` |
| Manhattan | 30% | `35.9` | **`134.8`** | `196.8` | `178.6` | `133.4` |
| Manhattan | 100% | `35.9` | `53.4` | `43.7` | `63.2` | `133.4` |
| Yazd | 30% | `217.1` | **`528.6`** | `1238.3` | `615.2` | `472.3` |
| Yazd | 100% | `217.1` | **`298.2`** | `373.0` | **`334.0`** | `472.3` |

<sub>*`actuated` is SUMO's built-in controller. It reads every approach directly and bypasses `SafetyShell`, so it is a simulator reference rather than a like-for-like camera baseline.</sub>

| Estimator (mixed faults) | Delay [s] | MAPE |
| :--- | :---: | :---: |
| `blind_prior` | **`54.10`** | **`0.024`** |
| `reliability_tomography` | `65.52` | `0.184` |
| `laplacian_tomography` | `66.69` | `0.190` |
| `neighbor_interp` | `87.30` | `0.305` |

</details>

---


<details>
<summary><strong>Auto-verified full SUMO statistical block (10,880 episodes)</strong></summary>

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

</details>

## Chapter 6. Honest Ledger: Claims, Limits, and Quick Start

### Claims and evidence

| Claim | Status | Source |
| :--- | :---: | :--- |
| Light-to-heavy cascade halves mean GPU latency | **supported** (higher `p95`) | `phase1_perception/results_json/` |
| Stacking beats `RT-DETR-l` on emergency imagery | **not supported** (wins on COCO) | `phase1_perception/results_json/` |
| Validation risk control transfers under cluster shift | **not supported** (0-box floor) | `phase1_perception/results_json/` |
| Tuned `va_g` (`max_green=20 s`) beats `act_sb`, `v4`, `webster_avg` | **supported** (4/4 Holm) | [REPORT_E17_B.md](reports/carla/REPORT_E17_B.md) |
| `gap-out = 3.0 s` avoids tail delay spike at `5.0 s` | **supported** (`+1.03 s` at 5 s) | [REPORT_E17_GAP.md](reports/carla/REPORT_E17_GAP.md) |
| Strict `SafetyShell` blocks unsafe signal transitions | **supported** (`0` vs. `80,063`) | [REPORT_E18_T3b.md](reports/carla/REPORT_E18_T3b.md), [REPORT_FULL.md](reports/sumo/REPORT_FULL.md) |
| Trust monitoring helps during full blackout | **supported** (parity vs. crisp) | [REPORT_E18_T1b.md](reports/carla/REPORT_E18_T1b.md) |
| `fva_fe` beats naive preemption on normal delay | **supported** (not vs. non-fuzzy) | [REPORT_E19.md](reports/carla/REPORT_E19.md) |
| Four live cameras match oracle state within real-time bounds | **supported** (`+0.06 s`, `<410 ms`) | [REPORT_E18_Cam4.md](reports/carla/REPORT_E18_Cam4.md), [REPORT_E19.md](reports/carla/REPORT_E19.md) |
| `fuzzy_sugeno` beats Max-Pressure on real city networks | **partial** (4 of 8 cells) | [REPORT_FULL.md](reports/sumo/REPORT_FULL.md) |
| Laplacian tomography improves mixed-fault control | **not supported** | [REPORT_FULL.md](reports/sumo/REPORT_FULL.md) |

### Operational limits

- **Simulation only:** Nothing here has run on a real street controller; field deployment requires local camera fine-tuning, night and glare validation, multi-phase protected left turns, pedestrian intervals, and a certified hardware conflict monitor.
- **Single CARLA junction:** Confirmatory `E17-E19` runs use straight-only traffic on one intersection (`Town05_Opt`) to isolate controller behavior from Traffic Manager opposite-turn box blocking.
- **Dataset concentration:** Group 731 forms `67.2%` of the emergency holdout split; non-Group-731 and `COCO val2017` numbers are reported alongside it.
- **Network demand:** SUMO demand is synthetic rather than measured loop counts, and each city extract covers a compact district.
- **Cross-run variance:** `E18-Cam4` has `4` seeds per cell; `E19-Cam4` expands that to `20` fresh seeds per cell.

### Layout and quick start

```text
assets/                  # Hero banner, high-DPI plots, real CARLA & SUMO GIFs
phase1_perception/       # dHash grouping, training, cascade, stacking, result JSON
phase2_carla_control/    # CARLA runners, va_g, fva_fe, TrustVA, SafetyShell, offline tests
phase3_sumo_corridor/    # Multi-city SUMO corridor suite (rcc package) & run summary
reports/                 # Full CARLA (T1-T10, E11-E19) and SUMO markdown reports
tests/                   # Automated README & link consistency checks
```

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python tests/test_readme.py
(cd phase2_carla_control/code && python test_e18_offline.py)
(cd phase3_sumo_corridor && pip install -e . && python -m pytest)
```

<sub>SUMO integration tests skip cleanly when SUMO is absent. Full training and live CARLA runs require the original datasets, weights, and simulator, which are excluded from this repository.</sub>
