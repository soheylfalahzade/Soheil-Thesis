<div align="center">

<img src="assets/banner.svg" width="100%" alt="Perception-driven traffic signal control banner"/>

<h1>Can Ordinary Cameras Run a City's Traffic Lights?</h1>

<p><strong>End-to-end urban traffic signal control and emergency prioritization: from perceptual-hash leakage-audited detection cascades, to zero-API four-camera CARLA control, to 10,880 full-drain multi-city SUMO episodes.</strong></p>

<img src="https://img.shields.io/badge/CARLA-0.9.16-00A8E8" alt="CARLA"/>
<img src="https://img.shields.io/badge/SUMO-1.27.1-2E8B57" alt="SUMO"/>
<img src="https://img.shields.io/badge/SUMO%20Full%20Runs-10%2C880%20%7C%200%20undrained-blue" alt="SUMO runs"/>
<img src="https://img.shields.io/badge/Zero--API%204--Cam%20Gap-%2B0.06%20s-brightgreen" alt="4-cam gap"/>
<img src="https://img.shields.io/badge/SafetyShell%20Violations-0%20vs.%2080%2C063-success" alt="SafetyShell"/>

</div>

---

## Abstract

Replacing buried inductive loops and vehicle-to-infrastructure (V2I) radio beacons with ordinary intersection cameras lowers deployment cost, yet introduces three tightly coupled failure modes: perceptual-hash data leakage and long-tail errors in detector evaluation, moving-platoon blindness in queue-only signal controllers, and downstream queue spillback when sparse camera budgets cover only part of a city. This repository develops and audits a three-stage solution across real traffic imagery (`13,161` grouped frames plus `COCO val2017`), closed-loop micro-simulation (`CARLA 0.9.16`), and full-drain multi-city network simulation (`SUMO 1.27.1`, `10,880` episodes with zero unfinished vehicles).

In Stage 1, a difference-hash (`dHash`) audit reveals that `67.2%` of the emergency holdout split forms a single perceptual cluster (`Group 731`) linked to `143` training-only images; full-cost stacking yields no gain over `RT-DETR-l` (`+0.0003`), whereas a light-to-heavy cascade (`YOLOv8n` escalating uncertain frames to `RT-DETR-l`) cuts mean GPU latency by **52%** (`27.05` to `12.84-13.08 ms`, with `p95` rising to `33.70-34.22 ms`). Fine-tuning `YOLOv8n` on simulator frames reaches `0.940` validation `mAP50`. In Stage 2, reverse-engineering isolated intersection failures shows that queue-only controllers cut moving green platoons; an ETA-driven vehicle-actuated controller (`va_g`, `max_green=20 s`, `gap=3.0 s`) passes all `4/4` Holm-corrected contrasts against industrial baselines, a strict finite-state `SafetyShell` records `0` violations across `530` injected faults, arrival-slack emergency priority (`fva_fe`) clears `120/120` ambulances while cutting ordinary delay by `-5.42 s` over naive preemption, and four concurrent GPU `ByteTrack` cameras match omniscient simulator state within `+0.06 s [-0.24, +0.37]` (`n=80`, `p99 = 341-406 ms`). In Stage 3, under `30%` sparse camera budgets across four real OpenStreetMap cities (`Amsterdam`, `Barcelona`, `Manhattan`, `Yazd`), `fuzzy_sugeno` reduces severe spillback delays relative to vanilla Max-Pressure in three large districts while trailing Max-Pressure in dense `100%` grids (`4` wins, `4` losses across `8` cells), and strict network safety blocks `80,063` unsafe transitions.

<p align="center">
  <img src="assets/figures/phase2/carla_cam4.gif" width="96%" alt="Four live GPU cameras controlling a CARLA intersection"/>
</p>
<p align="center"><strong>Figure 1 - Zero-API Live Control in CARLA 0.9.16.</strong> Four concurrent GPU <code>ByteTrack</code> cameras monitor all incoming approaches (<code>A0-A3</code>) and feed vehicle positions and speeds directly to the signal controller with zero simulator state API. <em>All simulation results come from CARLA/SUMO and collected datasets; nothing here has been tested on a real road.</em></p>

## Contents

- [Abstract](#abstract)
- [1. Motivation and Problem Formulation](#1-motivation-and-problem-formulation)
- [2. Background and Prior Work](#2-background-and-prior-work)
- [3. System Architecture and Methodology](#3-system-architecture-and-methodology)
  - [3.1 Phase 1: Perception, Leakage Audit, and Cascade Routing](#31-phase-1-perception-leakage-audit-and-cascade-routing)
  - [3.2 Phase 2: Four-Layer Single-Intersection Control (CARLA)](#32-phase-2-four-layer-single-intersection-control-carla)
  - [3.3 Phase 3: Sparse-Camera Multi-City Coordination (SUMO)](#33-phase-3-sparse-camera-multi-city-coordination-sumo)
- [4. Experimental Protocols and Verification Hygiene](#4-experimental-protocols-and-verification-hygiene)
- [5. Phase 1 Results: Vision, Cascade, and Leakage Audit](#5-phase-1-results-vision-cascade-and-leakage-audit)
- [6. Phase 2 Results: CARLA Intersection Control and Four-Camera Closed-Loop](#6-phase-2-results-carla-intersection-control-and-four-camera-closed-loop)
- [7. Phase 3 Results: 10,880 Full-Drain SUMO Episodes Across Four Real Cities](#7-phase-3-results-10880-full-drain-sumo-episodes-across-four-real-cities)
- [8. Discussion and Engineering Synthesis](#8-discussion-and-engineering-synthesis)
- [9. Limitations, Threats to Validity, and Future Work](#9-limitations-threats-to-validity-and-future-work)
- [10. Claims Ledger, Repository Layout, and Quick Start](#10-claims-ledger-repository-layout-and-quick-start)

---

## 1. Motivation and Problem Formulation

Urban intersections rely primarily on fixed-time plans or buried inductive-loop actuated logic. Inductive loops detect vehicle presence only at fixed pavement slices, cannot distinguish an ambulance from a passenger car without costly V2I hardware, and degrade when pavement repairs break loops. Replacing loops with ordinary roadside cameras solves classification and wide-area sensing, yet introduces three practical bottlenecks that existing prototypes rarely evaluate together:

1. **Perception cost vs. evaluation leakage:** Heavy transformer or two-stage detectors improve recall on occluded emergency vehicles (`RT-DETR-l`, `Faster R-CNN`) yet struggle under tight real-time CPU/edge budgets, while random frame-level splits in video-derived traffic datasets inflate accuracy through near-duplicate leakage.
2. **Moving-platoon blindness and safety under faults:** Queue-counting controllers (`longest-queue-first` / Max-Pressure) react only to stopped vehicles (`speed < 0.5 m/s`), truncating moving green platoons, and unguarded learning or heuristic controllers risk conflicting greens or short clearance intervals if a camera feed stalls or software throws an exception.
3. **Sparse municipal camera budgets and network spillback:** Equipping 100% of signalized junctions in a city is cost-prohibitive, yet controllers tuned for isolated fully-observed intersections behave differently when 70% of neighboring junctions run blind and downstream queues spill back across blocks.

| Stage | Core Question | Verified Headline | Honest Limit |
| :--- | :--- | :--- | :--- |
| **1. Vision** | Can a fast detector call a heavy model only when unsure? | Mean GPU latency cut **52%** (`27.05` to `12.84-13.08 ms`); CARLA fine-tune **mAP50 `0.940`** | `p95` rises (`28.56` to `33.70-34.22 ms`); stacking gave no gain over `RT-DETR-l` on emergency data |
| **2. Single Junction** | Can a camera-driven controller beat industrial baselines safely? | `va_g` (`max_green=20 s`) passed **4/4 Holm tests**; 4 live cameras matched oracle API (**`+0.06 s`** pooled, `p99 = 341-406 ms`) | Confirmation runs are straight-only on one intersection; `fva_fe` tied non-fuzzy `va_g_em` |
| **3. City Networks** | What happens when only **30%** of intersections get cameras? | Across **10,880** drained SUMO runs (`0` unfinished), `SafetyShell` logged **`0` violations** vs. `80,063`; `fuzzy_sugeno` beat Max-Pressure in **4 of 8** city-budget cells | Max-Pressure beat `fuzzy_sugeno` in the other 4 cells; SUMO's built-in `actuated` bypassed the shell |

---

## 2. Background and Prior Work

Prior work in intelligent signal control spans four separate streams that are seldom stress-tested in a single closed loop:

- **Vision-based traffic sensing and split leakage:** Virtual detection zones paired with `YOLO` enabled real-time counting and speed estimation (Lin et al., 2021), while shallow-feature multi-object trackers such as `SFFSORT` targeted duplicate counting under occlusion (Zhonglin et al., 2023). Recent work on distraction and traffic vision (`D4RNet`, Zhao et al., 2027) showed that random frame splitting causes severe video data leakage and that fixing dataset quality often outweighs architectural complexity. Meanwhile, regulatory sandbox studies in Leipzig (`Zhou et al., 2026`) established that near-field cameras (`~60 m` upstream of the stop line) reduce queues by 32-36% over loops, leaving gradual weather degradation and tracker ID-switch behavior less explored.
- **Actuated control, Max-Pressure stability, and fuzzy adaptation:** Classical fixed-time optimization (`Webster`) fails under demand surges, while decentralized Max-Pressure (Varaiya, 2013) maximizes network throughput under idealized zero-lost-time assumptions. Recent theoretical and `SUMO` stability analyses (`Zoabi, Jabari & Haddad, 2027`) proved that ignoring yellow and all-red clearance shrinks the stability region when minimum green is too short relative to inter-green intervals, and highlighted the "Last-Packet Effect" causing extreme wait times on low-demand approaches. Similarly, evolutionary tuning of fuzzy controllers across fixed traffic volumes (`Doğan & Akgüngör`) showed that single-regime tuning degrades sharply when demand shifts.
- **Emergency prioritization without V2I hardware:** Dedicated priority frameworks such as `EVATL` (`Dodia et al., 2025`), `Passable` (`Alzamzami et al., 2025`), and transit signal coordination (`TransitStream`, `Katzilieris et al., 2026`) achieve high priority gains yet frequently assume dedicated V2I communications or trade off cross-street delay aggressively when naive preemption cuts active platoons.
- **Re-identification queue control and sparse budgets:** Queue-dissipation Max-Pressure using vehicle re-identification (`Maripini, Ghosh & Vanajakshi, 2025`) and `FHWA` CARMA operational concepts (`FHWA-HRT-22-098`, 2022) motivated feeding tracked arrival kinematics into signal logic, though full-city sparse-camera deployment (`30%` budget) coupled with empirical fog and blackout profiles remained largely untested.

- **Evolutionary timing vs. non-stationary traffic and ensemble limits:** Early adaptive signal studies used genetic algorithms to optimize fixed phase splits (`Singh et al., 2009`), yet static offline schedules fail when directional arrival rates shift mid-cycle. In urban vision, full-cost fusion (NMS, WBF, and meta-learning stackers) improves accuracy only when candidate detectors exhibit balanced complementary errors (`COCO`), whereas asymmetric detector dominance combined with edge latency budgets favours selective light-to-heavy escalation calibrated with finite-sample Clopper-Pearson bounds.
- **Region-fault road spanners and travel-time resilience:** Spatial disruptions such as floods, earthquakes, or corridor blockages disable all network elements inside a contiguous geographic area rather than independent random links (`Abam et al., 2009`). Recent resilience assessments on real road topologies evaluate link criticality through mission-oriented travel-time multipliers rather than purely topological degree (`Tampekis et al., 2027`; `Borowska-Stefanska et al., 2027`). Coupling sparse camera placement with resilient corridor backbones allows municipalities to monitor critical arterial paths without instrumenting every residential junction.
- **Sim-to-real perception drift and corner-case failure:** Closed-loop evaluations often simulate sensor faults strictly as binary detector outages (`stuck-off` loops). In real deployments, dense fog, heavy-vehicle occlusion, and low-contrast props introduce continuous tracker `ID` switches, frame-to-frame count jitter, and intermittent latency spikes (`Dong et al., 2027`). Evaluating closed-loop control directly under multi-camera GPU tracking (`YOLOv8n` + `ByteTrack`) and synthetic fault injection exposes where perception errors break queue-based controllers.

| Capability | Typical Vision Benchmarks | Isolated Actuated / MP Studies | Prior EV Preemption | **This System** |
| :--- | :---: | :---: | :---: | :---: |
| Perceptual-hash leakage audit (`dHash`) | Rare | No | No | **Yes (`13,161` imgs + `Group 731` audit)** |
| Risk-calibrated light-to-heavy cascade | Occasional | No | No | **Yes (`YOLOv8n → RT-DETR-l`, `-52%` latency)** |
| Moving-platoon ETA sensing (no V2I) | N/A | Loop / Stop-bar only | Often V2I/GPS | **Yes (4x GPU `ByteTrack` homography)** |
| Deterministic rollback `SafetyShell` (`L0`) | N/A | Partial | Rare | **Yes (`0` violations across `530` & `80k` faults)** |
| Multi-city sparse camera budget (`30%`) | No | Ideal 100% state | Corridor only | **Yes (`10,880` drained `SUMO` episodes)** |

---

## 3. System Architecture and Methodology

### 3.1 Phase 1: Perception, Leakage Audit, and Cascade Routing

To prevent near-duplicate images extracted from overlapping traffic clips from inflating validation accuracy, all `13,161` source images are hashed into 64-bit difference hashes (`dHash`). Connected components are formed using Hamming distance `T_group = 2` globally and `T_emerg = 6` within emergency classes, combined with explicit source sequence keys. Any training candidate within `T_purge = 6` bits of validation or holdout images is purged prior to cross-validation.

**Why perceptual-hash grouping and selective escalation instead of standard splitting or full stacking?** Exact checksums (MD5/SHA) catch only byte-identical files, missing re-encoded or consecutive frames from traffic video streams; 64-bit `dHash` connected components capture near-duplicate scenes across camera bursts. Similarly, running all detectors in parallel (`79.1 M` parameters, `103.90 ms`) wastes GPU budget when a single heavy detector already dominates on emergency imagery, whereas running `YOLOv8n` alone (`5.73 ms`) misses small or partially occluded vehicles. Selective escalation balances both constraints inside a single control budget.

Rather than running `YOLOv8n` (`3.0 M` params, `8.1 GFLOPs`), `RT-DETR-l` (`32.8 M`, `109.2 GFLOPs`), and `Faster R-CNN` (`43.3 M`, `559.9 GFLOPs`) sequentially (`79.1 M` total, `103.90 ms/img`), the cascade inspects light-stage boxes `B_L(x)` with confidence `s(b) >= 0.02` and escalates image `x` to `RT-DETR-l` only when:

```math
E(x; \mathrm{lo}, \mathrm{hi}) = \mathbf{1}\!\left[\exists\, b \in B_L(x) : \mathrm{lo} \le s(b) < \mathrm{hi}\right]
```

Two calibration modes are evaluated: a **frozen rule** (`lo=0.25, hi=0.70`) and a **finite-sample risk-controlled rule** fixing `lo=0.1361` (first percentile of CV true-positive emergency confidences) and selecting the tightest `hi(alpha)` whose one-sided Clopper-Pearson upper bound satisfies:

```math
U\!\left(\widehat{R}(\mathrm{hi});\, n_{\text{groups}} = 1{,}385,\, \delta = 0.1\right) \le \alpha, \qquad \alpha \in \{0.015,\, 0.02,\, 0.03\}
```

In practice, the three base detectors follow distinct training and input-resolution profiles: `YOLOv8n` trains for up to `60` epochs at `960 px` (`SGD`), `RT-DETR-l` trains for `40` epochs at `640 px` (`AdamW`), and `Faster R-CNN` (`ResNet50-FPN`) trains for `60` epochs using frozen fold assignments (`PyTorch 2.11 + CUDA`). Because `Group 731` arose from burst-sampled road video containing visually similar emergency vehicles, cross-validation splits strictly isolate connected components while reporting `non-Group-731` slices separately to prevent optimistic drift.

For full-cost fusion baselines, candidate bounding boxes across detectors are matched at `IoU >= 0.50`, and six out-of-fold meta-learners (`LR`, `HGB`, `RF`, `SVM`, `MLP`, `KNN`) consume per-detector calibrated confidence, pairwise box agreement counts, and normalized box geometry.

Full-cost fusion baselines (NMS union, Weighted Boxes Fusion `WBF`, soft score averaging, and six out-of-fold stacking learners: `LR`, `HGB`, `RF`, `SVM`, `MLP`, `KNN`) are retained as upper-bound compute controls on both emergency holdout and external `COCO val2017` (`2,500` test images).

<p align="center">
  <img src="assets/figures/phase1/fig_pipeline.png" width="96%" alt="Stage 1 detection cascade and leakage audit pipeline"/>
</p>
<p align="center"><strong>Figure 2 - Leakage-Audited Cascade &amp; Evaluation Pipeline.</strong> Connected-component grouping (<code>dHash</code>) isolates near-duplicate video frames before comparing single detectors, full-cost combinations, and light-to-heavy cascade routing.</p>

### 3.2 Phase 2: Four-Layer Single-Intersection Control (CARLA)

At the signalized junction (`Town05_Opt`), four RGB cameras (`1280×720`, `5 Hz`, pitched down `28 deg` from opposite stop lines) stream frames to concurrent GPU `YOLOv8n + ByteTrack` servers (`imgsz=960`). Bounding-box bottom centers `(u_c, v_textbot)` are mapped to road-plane coordinates `(x, y)` via calibrated camera-to-world homography, filtered within lateral lane bounds (`±3.5 m` per approach), and transformed into stop-line distance `d` and EMA-smoothed approach speed `v` without waiting for multi-frame ID stabilization.

**Why four decoupled layers and per-frame homography instead of a single end-to-end controller?** Coupling signal timing rules directly inside a fuzzy or learned policy risks conflicting green phases or truncated yellow intervals whenever perception stalls or raises an exception; isolating a deterministic finite-state `SafetyShell` (`L0`) guarantees physical safety independent of upstream logic. In normal traffic (`L1`), direct fuzzy queue rules trailed baselines in light flow (`5.49 s` vs. `2.82 s`) and queue-only Max-Pressure cut moving green platoons, so `va_g` explicitly tracks approaching vehicle ETA. Finally, early `E12b` trials required `8` consecutive frames of `ID` stability (`1.6 s`) before counting a vehicle, causing `37%` missed lone cars in light traffic; switching to per-frame ground-plane homography within strict `±3.5 m` lateral bounds removes startup lag while rejecting opposite-lane traffic (`y = -1.73 m`).

Measured traffic physics from `E13-D` (`120` calibration runs with `--cross-log`) anchor the controller constants directly to simulator dynamics rather than textbook guesses:

| Subsystem | Calibrated / Configured Parameter | Value | Role in Closed-Loop Control |
| :--- | :--- | :---: | :--- |
| **Intersection Geometry** | Stop-line span (`A0` to `A2`) | `37.7 m` | Sets yellow (`3.0 s`) + all-red (`2.0 s`) clearance demand |
| **Measured Flow Physics** | Saturation headway `h` / startup loss | `1.50 s` / `2.00 s` | Grounds `passage = 3.0 s = 2 × h` (`E17-GAP`) |
| **Measured Crossing Speed** | Free discharge speed (`mod` / `heavy`) | `5.02` / `4.81 m/s` | Explains why classic `v > 12 m/s` dilemma zone stays empty |
| **Directional Asymmetry** | Arrival rates (`A0`, `A1/A3`, `A2`) | `0.108`, `0.055`, `0.013 veh/s` | `A0` carries `8×` the flow of `A2`, creating uneven queues |
| **4-Camera Rig (`Cam4`)** | Resolution / FOV / height / pitch | `1280×720`, `70 deg`, `16 m`, `-28 deg` | Covers `50 m` approach zone at `5 Hz` (`GPU ByteTrack`) |
| **Lane Projection Gate** | Lateral road-plane tolerance | `±3.5 m` around approach axis | Prevents opposite-lane spillover (`lat_tol = 7.0 m` bug fix) |
| **L1 Signal Bounds** | `min_green` / `max_green` / starvation | `6.7 s` / `20.0 s` / `40.0 s` | Avoids over-holding (`E17-B`) and side-street starvation |

Decisions flow through four strictly ordered layers:

```mermaid
flowchart LR
    C["4x Live Cameras\nYOLOv8n + ByteTrack"] --> L3["L3: Fuzzy Trust (va_s)\nFallback if camera goes quiet"]
    L3 --> L1["L1: Actuated ETA (va_g)\ngap=3s, max_green=20s"]
    C --> L2["L2: EV Priority (fva_fe)\nSlack arbitration"]
    L1 --> L0["L0: Strict SafetyShell\nRollback + FSM gate"]
    L2 --> L0
    L0 --> S["Signal Heads\n0 unsafe transitions"]
```

- **L0 - Strict `SafetyShell`:** Snapshots internal controller state before `step()`, rolls back on any raised exception or missed step deadline, and enforces minimum green, mandatory `3.0 s` yellow, `2.0 s` all-red, and mutually exclusive green phases through an independent finite-state gate.
- **L1 - ETA-Driven Vehicle-Actuated (`va_g`) &amp; Fuzzy Extension (`fva`):** Phase `p` holds green while any vehicle on an approach in `p` satisfies:

```math
\left(v < 0.5 \;\land\; d \le d_{\text{det}}\right) \;\lor\; \left(v \ge 0.5 \;\land\; d \le d_{\text{det}} \;\land\; \frac{d}{\max(v, v_{\min})} \le \tau_{\text{gap}}\right)
```

where `tau_gap = 3.0 s` (`2 × h`), `G_max = 20.0 s`, and an anti-starvation guard triggers when opposing wait exceeds `40.0 s`. In `fva`, a zero-order Sugeno fuzzy module scales `tau_gap` by `g in [0.5, 1.5]` using opposing wait pressure and green-phase platoon density.

- **L2 - Emergency Slack Arbitration (`fva_fe` / `va_g_fe`):** For confirmed emergency tracks (`conf >= 0.6`, `age >= 1.0 s`), the controller schedules green transitions using arrival slack:

```math
\mathrm{slack} = \mathrm{ETA} - \left(t_{\text{sw}} + 1.5 + 2.0\,n_q\right)
```

comparing slack against a Sugeno urgency margin driven by detection confidence and conflicting queue count, resolving single and opposing dual emergency arrivals by minimum weighted delay.

- **L3 - Fuzzy Sensor-Trust Supervisor (`va_s`):** Tracks EMA disagreement `e_inc` between advance ETA lists and a stop-bar presence reference alongside sensor silence `t_sil`:

```math
r(t) = \min\!\left(1 - \mathrm{lin}(e_{\text{inc}};\, 0.15, 0.60),\; 1 - \mathrm{lin}(t_{\text{sil}};\, 3.0, 12.0)\right)
```

blending advance ETA control with conservative queue-pressure fallback via `V = r(t) V_adv + (1 - r(t)) V_fb >= 0.5` with hysteresis.

### 3.3 Phase 3: Sparse-Camera Multi-City Coordination (SUMO)

To evaluate network scaling across `10,880` episodes without rendering 40 concurrent 3D cameras, measured CARLA perception error distributions (`E16/E18/E19`) are injected into `SUMO 1.27.1` across four synthetic grids (`grid_5x5`, `rect_7x4`, `bottleneck_hub`, `diagonal_grid`) and four real OpenStreetMap extracts (`Amsterdam`, `Barcelona`, `Manhattan`, `Yazd`) under `30%` and `100%` camera budgets (`greedy_coverage`, `betweenness`, `d_optimal_laplacian`, `random`). Network performance is evaluated via per-trip total loss plus departure delay after full clearance:

```math
D = \frac{1}{N}\sum_{i=1}^{N}\left(L_i + W_i\right)
```

and `fuzzy_sugeno` balances local queue demand against downstream link saturation to suppress inter-junction spillback, paired with confidence-gated emergency corridor preemption and strict `SafetyShell` enforcement.

---

**Why delay-bounded spanner placement (`30%` budget) and what happened:** Municipal budgets rarely support equipping every signalized junction (`19-24` junctions per district, hundreds city-wide). Under `corridor_mode = spanner`, a sparse **30% camera subset** (`greedy_coverage`, `betweenness`, `d_optimal_laplacian`, and `random` baselines) is selected along fault-tolerant travel-time paths linking emergency origins to critical destinations (`t = 1.5` stretch target). Crucially, routing ambulances onto longer backup spanner detours when the direct corridor is unobstructed increases emergency travel time; therefore, ambulances follow shortest-path corridors while the spanner backbone identifies which **30% of intersections** require live camera instrumentation and backup monitoring, saving **70%** of intersection sensor cost.

## 4. Experimental Protocols and Verification Hygiene

Every evaluation phase uses frozen protocol manifests, disjoint calibration vs. confirmation seeds, and non-parametric paired inference (`B = 4,000` to `10,000` bootstrap / BCa intervals with Holm-Bonferroni correction across pre-declared contrast families):

| Study Block | Environment | Seeds / Scope | Primary Objective &amp; Controls |
| :--- | :--- | :--- | :--- |
| **Phase 1 Audit &amp; Cascade** | Offline + RTX 5060 GPU | `5`-fold CV (`3,448`), Holdout (`381`), `COCO` (`2,500`), Live (`300` imgs) | Group-disjoint splits (`dHash`), `10,000` BCa CIs, zero-box floor audit |
| **CARLA `E13-E17` Tuning &amp; Gap** | `CARLA 0.9.16` (`Town05_Opt`) | `E17-A` dev (`7500-7507`), `E17-B` (`16` seeds), `E17-GAP` (`12` seeds) | Non-ghost `delay_ng`, `90 s` drain, `4/4` Holm contrasts vs. `act_sb`, `v4`, `webster_avg` |
| **CARLA `E18` Resilience Suite** | `CARLA 0.9.16` (GPU `ByteTrack`) | `T3b` (`n=10`), `T1b` (`n=12`), `Fb1` (`n=10`), `Fb2` (`n=8`), `Cam4` (`n=16`) | Fault injection (`2%, 10%`), full blackout (`min_d=0`), 1-EV &amp; 2-EV, 4-camera zero-API |
| **CARLA `E19` Confirmatory** | `CARLA 0.9.16` (GPU `ByteTrack`) | `Cam4` (`n=20/cell`, `80` runs), `Fb1` (`n=30/arm`, `120` runs) | Fresh-seed confirmation (`8500+`), 7-contrast Holm family |
| **SUMO Full-Drain Suite** | `SUMO 1.27.1` (multi-core WSL) | `10,880` runs (`32` seeds/city), `900 s` load + `5,400 s` cap | Zero undrained trips (`undrained=0`), `0.35` city teleports, strict vs. unguarded shell |

---

## 5. Phase 1 Results: Vision, Cascade, and Leakage Audit

About **25.3% to 26.7%** of images triggered `RT-DETR-l` escalation on live GPU runs, cutting mean latency from `27.05 ms` to **`12.84-13.08 ms`** (**-52%**), while raising `p95` latency to `33.70-34.22 ms`. On `COCO val2017` (`2,500` test images), where `RT-DETR-l` (`0.7584`) and `Faster R-CNN` (`0.7635`) had near-equal baseline accuracy, full-cost fusion gained **`+0.0197 [+0.0061, +0.0311]`** (LR stacking) and **`+0.0289 [+0.0141, +0.0423]`** (soft score averaging). On the emergency holdout, where `RT-DETR-l` already led by more than `5` points, stacking offered no detectable benefit (**`+0.0003 [-0.0088, +0.0081]`**).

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
  <img src="assets/figures/phase1/fig_latency_tradeoff.png" width="94%" alt="Cascade live latency trade-off"/>
</p>
<p align="center"><strong>Figure 3 - Live GPU Speed-Accuracy Trade-Off.</strong> Escalating uncertain frames cuts mean inference latency in half (<code>12.84-13.08 ms</code> vs. <code>27.05 ms</code> for <code>RT-DETR-l</code>) while retaining high mAP50.</p>

<p align="center">
  <img src="assets/figures/phase1/fig_holdout_paired.png" width="92%" alt="Paired holdout differences with 10,000 BCa intervals"/>
</p>
<p align="center"><strong>Figure 4 - Paired Holdout Contrasts (<code>B = 10,000</code> BCa 95% CI).</strong> Full-cost stacking (<code>LR</code>) and soft averaging show intervals crossing zero against <code>RT-DETR-l</code> on emergency imagery, confirming that single-model dominance leaves little headroom for fusion.</p>

<p align="center">
  <img src="assets/figures/phase1/fig_failure_cases.png" width="90%" alt="Diagnostic failure cases in the cascade"/>
</p>
<p align="center"><strong>Figure 5 - Diagnostic Holdout Failure Cases.</strong> Visual audit of (a) uncertain predictions rescued by <code>RT-DETR-l</code> escalation, (b) zero-box light misses creating an irreducible floor, (c) dense Group 731 clutter, and (d) unlabeled background cars outside emergency classes.</p>

<p align="center">
  <img src="assets/figures/phase1/fig_gradcam.png" width="90%" alt="Grad-CAM spatial attention comparison"/>
</p>
<p align="center"><strong>Figure 6 - Emergency-Class Grad-CAM Attention Comparison.</strong> Spatial activation maps from <code>YOLOv8n</code> (center) vs. <code>RT-DETR-l</code> (right) on held-out scenes, illustrating tighter focus on occluded and cluttered emergency vehicles.</p>

Fine-tuning a `YOLOv8n` fold model on **CARLA** camera frames (`40` epochs, `imgsz=960`) raised validation `mAP50` from `0.701` after epoch 1 to **`0.940`** (`mAP50-95 = 0.852`, `precision = 0.947`, `recall = 0.895`).

<p align="center"><img src="assets/figures/phase1/fig_training_curves.png" width="90%" alt="Training curves"/></p>
<p align="center"><strong>Figure 7 - 5-Fold Validation Curves.</strong> Validation <code>mAP50</code> progression across training epochs for <code>YOLOv8n</code>, <code>RT-DETR-l</code>, and <code>Faster R-CNN</code>.</p>

<p align="center"><img src="assets/figures/phase1/fig_confusion_methods.png" width="94%" alt="Confusion matrices"/></p>
<p align="center"><strong>Figure 8 - Class-Wise Confusion Comparison.</strong> Error patterns across emergency and background classes for single detectors and fusion rules.</p>

<p align="center"><img src="assets/figures/phase1/fig_similarity.png" width="92%" alt="dHash similarity audit"/></p>
<p align="center"><strong>Figure 9 - Perceptual-Hash Similarity Sweep.</strong> Impact of <code>dHash</code> near-duplicate purging on validation and holdout accuracy, motivating separate <code>non-Group-731</code> reporting.</p>

<p align="center"><img src="assets/figures/phase1/fig_holdout_map50.png" width="92%" alt="Holdout mAP50 summary"/></p>
<p align="center"><strong>Figure 10 - Holdout mAP50 Summary (10,000 BCa Intervals).</strong> Comparison of four-class vs. primary three-class emergency accuracy across single models, cascades, and combinations.</p>

<p align="center"><img src="assets/figures/phase1/fig_coco.png" width="90%" alt="COCO external validation"/></p>
<p align="center"><strong>Figure 11 - External <code>COCO val2017</code> Control (<code>2,500</code> Test Images).</strong> Full-cost stacking and soft averaging yield positive gains only when top base models have balanced strength.</p>

---

## 6. Phase 2 Results: CARLA Intersection Control and Four-Camera Closed-Loop

### 6.0 Diagnostic Post-Mortems: Why Six Earlier Hypotheses Failed

Before arriving at the final four-layer architecture, six plausible improvements failed under controlled CARLA trials and reshaped the final design:

- **Static switch margins (`T7`, `260` runs):** Raising fixed `switch_margin >= 1.36` or `min_green >= 15 s` starved side streets, inflating medium-demand `max_wait` from `~12 s` to `33-57 s`.
- **Isolated downstream exit subtraction (`T10`, `150` runs):** Subtracting straight-exit slow vehicles (`beta = 1.0`) worsened delay across every demand level (`+2.81` to `+4.16` on `J`) because turning/accelerating cars downstream triggered false congestion penalties on an isolated junction; pre-jam exit queues were actually low (`0.73` vs. `4.47` cars).
- **Fixed load-threshold scheduling (`E11`, `270` runs):** Blending `v4` into `default` at `theta_lo = 2.906` shifted `50%` toward slow switching during `hi2` load (`8.70` vs. `5.03 s` for `v4`), sacrificing medium-heavy efficiency prematurely.
- **Wide lateral projection (`E12` vs. `E12b`):** Using `lat_tol = 7.0 m` without heading checks swallowed opposite-direction outbound vehicles (`y = -1.73 m`, `6.0 m` from `A0` center), creating `+1.275` phantom queued cars per step and starving cross-streets (`max_wait 28.9-55 s`). Narrowing to `3.5 m` dropped `fp_outside` to `0.000` (`MAE = 0.300`, `r = 0.936`), while removing the `8`-frame ID-history lag (`E17-C` / `E18-Cam4`) eliminated the `37%` lone-car undercounting in light flow.
- **Longer all-red clearance (`E13-D`, `120` runs) &amp; static box interlock (`v4_il`):** Increasing `all-red` to `3 s` and `4 s` increased heavy delay (`7.26 → 11.03 → 11.25 s`) and gridlocks (`2 → 7 → 5`), while holding perpendicular greens via box interlock raised `hi2` delay (`+0.637 s`); box jams instead formed mid-green (`6-26 s` after green onset) from mutual orthogonal box entry.
- **High-speed dilemma-zone assumption:** Auditing `e13_core` against `E13-D` crossing speeds (`4.8-5.0 m/s`) proved the kinematic dilemma inequality (`v * 3 < d < v + v^2/6`) requires `v > 12 m/s` and fired `0.00` times across all `120` runs, shifting focus to `gap-out` platoon preservation instead.

### 6.1 Isolating Moving-Platoon Blindness and Tuning `va_g` (`E17-B` &amp; `E17-GAP`)

Direct fuzzy queue control initially trailed queue-pressure (`5.49 s` vs. `2.82 s`), while fixed switch margins (`T7`), exit subtraction (`T10`), longer all-red (`E13-D`), and static box interlocks (`v4_il`) all degraded delay. Exposing approaching vehicle ETA (`va_g`) and cutting `max_green` from `72 s` to **`20 s`** passed **all 4 of 4 Holm contrasts** on `16` fresh seeds: `-4.46 s [-7.44, -2.22]` vs. `act_sb` (`p=0.0004`), `-1.93 s` vs. `v4` stationary, `-1.99 s` vs. `v4` varying demand, and `-0.78 s` vs. `webster_avg` (`p=0.0475`, CI crosses zero). A subsequent passage-time sweep (`E17-GAP`, `n=12`) confirmed **`3.0 s`**: `5.0 s` worsened busy delay by **`+1.03 s [+0.18, +2.02]`** (`p95 = 34.3 s`), and `4.0 s` induced `4` locks vs. `0` at `3.0 s`.

<p align="center">
  <img src="assets/figures/phase2/fig_p2_e17b_controllers.png" width="94%" alt="CARLA E17-B confirmatory controller comparison"/>
</p>
<p align="center"><strong>Figure 12 - E17-B Confirmatory Evaluation (<code>n = 16</code> Fresh Seeds).</strong> Tuning <code>max_green = 20 s</code> prevents phase over-holding and beats industrial stop-bar actuated (<code>act_sb</code>), <code>v4</code>, and <code>webster_avg</code> under both stationary and shifting demands.</p>

<p align="center">
  <img src="assets/figures/phase2/fig_p2_gap_sensitivity.png" width="92%" alt="CARLA gap-out sensitivity sweep"/>
</p>
<p align="center"><strong>Figure 13 - Gap-Out Passage Time Sensitivity (<code>n = 12</code> Seeds).</strong> A <code>3.0 s</code> gap threshold (<code>2 × h</code>) achieves zero locks and lowest tail delay (<code>p95 = 23.8 s</code>), whereas <code>5.0 s</code> imposes a statistically significant delay penalty (<code>+1.03 s</code>).</p>

<p align="center">
  <img src="assets/figures/phase2/fig_p2_mechanism_window.png" width="95%" alt="Second-by-second CARLA signal phase and vehicle crossing trace"/>
</p>
<p align="center"><strong>Figure 14 - Second-by-Second Mechanism Trace (<code>Cam4_cam_busy_ClearNoon</code>).</strong> Live phase timeline (<code>Phase 0 EW</code> vs. <code>Phase 1 NS</code>, yellow and all-red clearance bands) aligned with individual vehicle crossing speeds under zero-API camera control.</p>

| Arm | Stationary mean | p95 | Locks | Varying mean | p95 | Locks |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `va_g`, max green 20 s | `5.07` | `18.0` | `2` | `10.67` | `39.8` | `3` |
| `va_g`, max green 72 s | `6.60` | `29.9` | `1` | `12.21` | `41.9` | `6` |
| Webster average | `6.75` | `21.1` | `1` | `11.46` | `33.8` | `1` |
| `v4` queue pressure | `7.01` | `21.0` | `2` | `12.66` | `37.4` | `3` |
| Stop-bar actuated (`act_sb`) | `9.53` | `44.9` | `3` | `13.19` | `45.9` | `5` |

### 6.2 Safety Shell, Blackout Supervision, and Emergency Arbitration (`E18` &amp; `E19`)

1. **L0 Strict `SafetyShell` (`T3b`, `n=10`):** Across `shell2` (`56` exceptions, `51` deadline misses) and `shell10` (`289` exceptions, `241` deadline misses), phase-jump / short-yellow / short-green violations remained **`0 / 0 / 0`** (`4.55 s` to `4.65 s` delay).
2. **L3 Trust Supervisor (`T1b`, `n=12`, full blackout `min_d=0`):** Fuzzy trust **`va_s`** reduced delay from `9.02 s` (`va_g` unmonitored) and `12.33 s` (`act_sb`) down to **`7.07 s`** (`-2.01 s [-2.75, -1.30]` vs. `va_g`, `100%` wins) and matched crisp threshold `va_t` (`7.15 s`, diff `-0.08 s`).
3. **L2 Emergency Priority (`Fb1/Fb2` and `E19`, `30` fresh seeds/arm):** All **`120/120`** ambulances crossed in `E19` (plus `10/10` single and `8/8` dual in `E18`). **`fva_fe`** saved **`-5.42 s [-6.81, -3.77]`** vs. naive preemption (`Holm p = 0.0003`; `E18 Fb1`: `-4.37 s [-7.23, -1.84]`), while matching non-fuzzy `va_g_em` (`E19`: `+0.27 s [-0.33, +1.50]`; `E18`: `-0.42 s [-2.40, +1.32]`).

<p align="center">
  <img src="assets/figures/phase2/carla_ev.gif" width="94%" alt="Emergency vehicle priority scenario in CARLA"/>
</p>
<p align="center"><strong>Figure 15 - Live CARLA Emergency Priority (<code>fva_fe</code>).</strong> Camera-based emergency scheduling clears an approaching ambulance while limiting cross-traffic disruption.</p>

<p align="center">
  <img src="assets/figures/phase2/fig_p2_e18_safety_trust_ev.png" width="95%" alt="E18 SafetyShell, Trust Supervisor, and EV Priority"/>
</p>
<p align="center"><strong>Figure 16 - Three-Layer Resilience Verification (<code>E18</code>).</strong> (a) Zero signal violations under <code>289</code> injected exceptions and <code>241</code> stalls (<code>T3b</code>), (b) trust supervision under full approach blackout (<code>T1b</code>), and (c) ordinary-traffic delay savings during single and dual opposing emergency runs (<code>Fb1/Fb2</code>).</p>

### 6.3 Four-Camera Zero-API Closed-Loop Control (`E18-Cam4` &amp; `E19-Cam4`)

Disconnecting simulator ground truth on all four approaches (`A0-A3`) and running four concurrent GPU `YOLOv8n + ByteTrack` streams (`1,979 / 8,151 MiB` VRAM total) confirmed real-time parity across `80` fresh `E19` runs (`n=20/cell`): pooled gap **`+0.06 s [-0.24, +0.37]`**, including `+0.02 s` in `busy / ClearNoon` and `-0.07 s` in `busy / Fog`, with combined 4-camera `p99` perception latency at **`341-406 ms`** (`< 1,000 ms` control interval).

| Cell (`E19`, `n=20/cell`) | Simulator State [s] | 4 Live Cameras [s] | `4-CAM minus API` (95% BCa) | Holm `p` | Verdict |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `light`, `ClearNoon` | `2.57` | `2.67` | `+0.10 [-0.31, +0.49]` | `1.0000` | non-inferior |
| `light`, `Fog` | `2.57` | `2.75` | `+0.18 [-0.22, +0.49]` | `1.0000` | non-inferior |
| `busy`, `ClearNoon` | `7.05` | `7.07` | **`+0.02 [-0.73, +0.77]`** | `1.0000` | non-inferior |
| `busy`, `Fog` | `7.05` | `6.99` | **`-0.07 [-0.76, +0.73]`** | `1.0000` | non-inferior |

<p align="center">
  <img src="assets/figures/phase2/fig_p2_cam4_zero_api.png" width="93%" alt="Four-camera zero-API accuracy and real-time latency"/>
</p>
<p align="center"><strong>Figure 17 - Zero-API Four-Camera Performance &amp; Real-Time Headroom.</strong> Closed-loop vehicle delay (<code>4-CAM</code> vs. <code>API</code>), ground-plane counting MAE (<code>0.10-0.33</code> vehicles), and combined 4-camera <code>p99</code> perception latency (<code>341-406 ms</code> vs. the <code>1,000 ms</code> cycle limit).</p>

| Load | Weather | Simulator [s] | Cameras [s] | Difference (95% BCa) | p99 [ms] |
| :--- | :--- | :---: | :---: | :---: | :---: |
| light | ClearNoon | `2.41` | `2.97` | `+0.56 [+0.28, +0.87]` | `349` |
| light | Fog | `2.41` | `3.79` | `+1.38 [+0.58, +2.04]` | `341` |
| busy | ClearNoon | `6.16` | `6.42` | `+0.27 [-1.53, +2.32]` | `406` |
| busy | Fog | `6.16` | `7.65` | `+1.49 [-0.74, +3.72]` | `384` |

Pooled over all 16 E18 paired runs: `+0.93 s [+0.12, +1.72]` (median `+0.68 s [+0.06, +1.71]`).

---

## 7. Phase 3 Results: 10,880 Full-Drain SUMO Episodes Across Four Real Cities

All **`10,880` SUMO episodes** ran `900 s` of demand followed by full drainage (`cap 5,400 s`): **`0` undrained vehicles** and **`0.35` mean teleports per city run** (`1.1` overall).

<p align="center">
  <img src="assets/figures/phase3/fig_p3_city_maps.png" width="90%" alt="Four real OpenStreetMap road networks compiled for SUMO"/>
</p>
<p align="center"><strong>Figure 18 - Real-City Testbeds Compiled from OpenStreetMap.</strong> Street topologies and signalized intersections (red nodes) for Amsterdam (<code>19</code> TLS), Barcelona (<code>22</code> TLS), Manhattan (<code>24</code> TLS), and Yazd (<code>16</code> TLS).</p>

<p align="center">
  <img src="assets/figures/phase3/sumo_yazd.gif" width="84%" alt="Yazd SUMO animation: Max-Pressure vs Fuzzy Sugeno"/>
</p>
<p align="center"><strong>Figure 19 - Yazd Network Dynamics (<code>Max-Pressure</code> vs. <code>Fuzzy Sugeno</code>).</strong> Under 30% sparse camera coverage, <code>fuzzy_sugeno</code> prevents downstream queue spillback (red = stopped vehicles) and cuts mean delay from <code>1,238.3 s</code> to <code>528.6 s</code>.</p>

<p align="center">
  <img src="assets/figures/phase3/sumo_amsterdam.gif" width="84%" alt="Amsterdam SUMO animation: Max-Pressure vs Fuzzy Sugeno"/>
</p>
<p align="center"><strong>Figure 20 - Amsterdam Network Dynamics (<code>Max-Pressure</code> vs. <code>Fuzzy Sugeno</code>).</strong> On Amsterdam's compact canal grid, <code>maxpressure</code> holds a small edge (<code>69.6-70.9 s</code> vs. <code>79.2-79.6 s</code>), showing how network geometry flips controller rankings.</p>

### 7.1 What Happened Under Spanner-Guided `30%` Camera Budgets

Restricting camera instrumentation to **30% of signalized junctions** (`6-7` cameras instead of `19-24`) exposed a structural reversal that isolated single-junction benchmarks miss. **Sparsity reverses the winner.** Under `100%` cameras in dense grids (`Barcelona`, `Manhattan`) and in `Amsterdam`, `maxpressure` led `fuzzy_sugeno`. Under **`30%` sparse cameras**, **`fuzzy_sugeno`** cut delay substantially in **Barcelona (`225.7` vs. `636.7 s`)**, **Manhattan (`134.8` vs. `196.8 s`)**, and **Yazd (`528.6` vs. `1,238.3 s`)**, and still led at `Yazd 100%` (`298.2` vs. `373.0 s`), yielding **4 wins and 4 losses** across the 8 city-budget cells. Meanwhile, `va_g` suffered when 70% of neighboring intersections lacked cameras, yet beat `maxpressure` at `Yazd 100%` (`334.0` vs. `373.0 s`, `0.0` teleports).

<p align="center">
  <img src="assets/figures/phase3/full_city_delay.png" width="94%" alt="Mean delay across four real cities and two camera budgets"/>
</p>
<p align="center"><strong>Figure 21 - Four-City Mean Vehicle Delay Under <code>30%</code> vs. <code>100%</code> Camera Budgets.</strong> <code>fuzzy_sugeno</code> suppresses severe delay spikes under <code>30%</code> sparse placement in Barcelona, Manhattan, and Yazd, while <code>maxpressure</code> leads under <code>100%</code> coverage on dense grids.</p>

<p align="center">
  <img src="assets/figures/phase3/full_forest.png" width="88%" alt="Forest plot of paired differences across cities and budgets"/>
</p>
<p align="center"><strong>Figure 22 - Paired Delay Differences Across All City × Budget Cells (<code>n = 96</code> per Row).</strong> Negative values favour <code>fuzzy_sugeno</code> over <code>maxpressure</code>, <code>va_g</code>, and <code>fixed</code>; 95% bootstrap intervals separate consistent gains from geometry-specific reversals.</p>

Across injected network faults, strict `SafetyShell` eliminated all unsafe transitions (**`0` violations vs. `80,063`** unguarded). Emergency vehicles reached `100%` arrival, with confidence-gated preemption improving EV travel time in `Barcelona (-83.34 s, p=0.0004)`, `Manhattan (-23.03 s, p=0.0007)`, and `Yazd (-49.06 s, p=0.0007)`, while hard preemption remained faster in congested Barcelona (`+13.91 s` for gated). Under mixed camera faults, `blind_prior` (`54.10 s`, `MAPE=0.024`) outperformed `laplacian_tomography` (`66.69 s`, `MAPE=0.190`).

Two structural patterns explain the 4-city split:
- **Compact dense grids (`Amsterdam`, `Barcelona 100%`, `Manhattan 100%`):** Short block lengths and symmetric grid intersections allow greedy `maxpressure` to discharge pressure gradients rapidly once every junction carries full camera visibility.
- **Asymmetric / organic networks and sparse `30%` budgets (`Yazd`, `Barcelona 30%`, `Manhattan 30%`):** When 70% of intersections run blind or road geometry channels demand onto narrow arterials (`Yazd`, `16` TLS across `52` segments), local greedy switching triggers downstream spillback waves. Smooth Sugeno anti-spillback (`fuzzy_sugeno`) dampens those bursts, cutting delay by `57%` in `Yazd 30%` (`528.6` vs. `1,238.3 s`) and `65%` in `Barcelona 30%` (`225.7` vs. `636.7 s`).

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

<sub>*<code>actuated</code> is SUMO's built-in controller. It reads every approach directly and bypasses <code>SafetyShell</code>, so it acts as a simulator reference rather than a like-for-like camera baseline.</sub>

<p align="center"><img src="assets/figures/phase3/fig1_budget_pareto.png" width="90%" alt="Camera budget Pareto"/></p>
<p align="center"><strong>Figure 23 - Sparse Camera Budget Curve (<code>15%</code> to <code>100%</code>).</strong> Comparison of <code>greedy_coverage</code>, <code>betweenness</code>, <code>d_optimal_laplacian</code>, and <code>random</code> placement across camera fractions.</p>

<p align="center"><img src="assets/figures/phase3/fig2_perception_robustness.png" width="92%" alt="Perception robustness across error regimes"/></p>
<p align="center"><strong>Figure 24 - Perception Robustness Under 30% Camera Budget.</strong> Network delay stability across oracle, heterogeneous fault, unreliable, and empirical <code>CARLA ByteTrack</code> perception modes.</p>

<p align="center"><img src="assets/figures/phase3/fig5_ev_tradeoff.png" width="90%" alt="Emergency travel time vs ordinary traffic delay"/></p>
<p align="center"><strong>Figure 25 - Emergency vs. Ordinary Traffic Pareto Frontier.</strong> Travel-time trade-off comparing confidence-gated preemption, hard preemption, and no priority across perception modes.</p>

<p align="center"><img src="assets/figures/phase3/fig6_safety_and_latency.png" width="90%" alt="Safety shell and end-to-end latency"/></p>
<p align="center"><strong>Figure 26 - Network Safety Violations &amp; Latency Distribution.</strong> Strict <code>SafetyShell</code> achieves zero violations under 2% and 10% fault rates while keeping end-to-end <code>p99</code> latency bounded.</p>

---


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

## 8. Discussion and Engineering Synthesis

Taken together, the three stages establish four concrete engineering lessons:

1. **Isolated vs. Network Control Regimes:** At an isolated intersection with full approach visibility (`CARLA`), ETA-driven `va_g` (`max_green=20 s`, `gap=3.0 s`) outperforms queue-only Max-Pressure and stop-bar actuated control across stationary and shifting demand. Once moved into sparse `30%`-camera urban networks (`SUMO`), local greed can stall downstream blocks; here `fuzzy_sugeno` dampens spillback in large districts (`Barcelona`, `Manhattan`, `Yazd`), while vanilla Max-Pressure remains strong under `100%` dense-grid sensing.
2. **Value of Deterministic Guardrails Over Complexity Alone:** In blackout (`T1b`) and emergency (`E19 Fb1`) tests, the large performance gains (`-2.01 s` under blackout, `-5.42 s` vs. naive preemption) came primarily from **trust monitoring** and **arrival-slack scheduling**, with fuzzy membership shapes tying their crisp counterparts. Meanwhile, deterministic `SafetyShell` (`L0`) completely prevented unsafe transitions under extreme fault injection without measurable delay overhead.
3. **Summary of Negative Results:** (a) Full-cost model stacking failed to improve over `RT-DETR-l` on asymmetric emergency data (`+0.0003`); (b) cascade risk control failed at tight error tolerances due to zero-box light misses; (c) static switch margins (`T7`), exit subtraction (`T10`), longer all-red (`E13-D`), and static box interlocks (`v4_il`) all worsened single-junction delay; and (d) Laplacian tomography underperformed `blind_prior` under mixed camera faults (`66.69` vs. `54.10 s`).

---

## 9. Limitations, Threats to Validity, and Future Work

### 9.1 Threats to Validity

- **Construct:** `E18-Cam4` measures low stopped-vehicle recall (`0.26-0.54`) at `5 Hz`; moving-vehicle ETA tracking and `max_green=20 s` preserve control quality, though 3D ray-cast occlusion estimation remains important for dense stopped queues. Multi-city `SUMO` injects empirical CARLA error profiles rather than rendering 40 concurrent 3D cameras.
- **Internal:** `Group 731` accounts for `67.2%` of the emergency holdout split and links to `143` training-only images; non-Group-731 breakdowns and external `COCO val2017` controls are reported alongside it.
- **External:** Nothing here has run on a physical street controller. Real deployments encounter local vehicle fleets, motorcycles, night glare, wet-road reflections, multi-phase protected left turns, pedestrian crossings, and hardware conflict-monitor certification.
- **Statistical:** `E18-Cam4` uses `4` seeds per cell (`E19-Cam4` expands this to `20` fresh seeds per cell); confirmatory `CARLA` runs are straight-only on `Town05_Opt` to separate controller logic from Traffic Manager opposite-turn box locking.

### 9.2 Future Work

1. **Field Fine-Tuning &amp; Adverse Weather:** Fine-tune light detectors on local municipal camera feeds across night, rain, and sun-glare conditions, paired with quantized `ONNX`/`TensorRT` edge benchmarking.
2. **3D Occlusion-Aware Queue Recovery:** Fuse multi-frame optical flow or monocular depth cues behind heavy vehicles to recover stationary recall in dense fog without incurring frame-to-frame ID resets.
3. **Multi-Phase &amp; Pedestrian Integration:** Extend `va_g` and `SafetyShell` to protected left-turn phases, pedestrian call buttons, and transit signal priority within certified controller cabinets (`NTCIP` / hardware conflict monitors).
4. **Resilient Corridor Placement Coupled with Road Spanners:** Couple strategic `30%` camera placement directly with delay-bounded fault-tolerant emergency routing graphs so infrastructure budgets protect critical hospital-to-incident corridors first.
5. **Adversarial &amp; Spoofing Filters:** Add physical-consistency checks inside `L3` (cross-approach conservation and velocity bounds) to reject spoofed emergency tracks or malicious bounding-box injections.

### 9.3 Field-Deployment Readiness Path (Simulation to Street Pilot)

Moving from simulation (`CARLA`/`SUMO`) to a physical intersection requires a staged shadow-mode rollout rather than direct signal actuation:

1. **Shadow-Mode Observation (`TRL 5`):** Deploy camera inference (`TensorRT` `FP16`/`INT8`) on an edge industrial PC in listen-only mode for 2-4 weeks to measure true field `p99` latency, night/glare false positives, and vehicle-class accuracy on regional fleets without touching live relay outputs.
2. **Hardware Safety Interlock (`NTCIP` + Conflict Monitor):** Keep `L0` timing constraints inside certified roadside conflict-monitor hardware (independent of Python/GPU state) so any edge power loss or timeout defaults cleanly to fixed/actuated cabinet timing.
3. **Corridor-First Phased Budget:** Prioritize the `30%` highest-impact arterial intersections identified via sparse placement and fault-tolerant routing before expanding coverage city-wide.

---

## 10. Claims Ledger, Repository Layout, and Quick Start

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
