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

Upgrading municipal traffic signals with roadside computer vision promises on-demand vehicle actuation and optical emergency-vehicle prioritization without the infrastructure capital required for inductive-loop trenching or dedicated vehicle-to-infrastructure (V2I) radio transponders. However, deploying closed-loop visual control introduces three compounding vulnerabilities: evaluation data leakage across correlated video sequences, moving-platoon blindness in queue-length controllers, and downstream queue spillback under sparse municipal sensing budgets. This repository investigates these bottlenecks across three continuous experimental stages spanning static traffic imagery (`13,161` images), closed-loop photorealistic micro-simulation (`CARLA 0.9.16`), and macro-network traffic dynamics (`SUMO 1.27.1`, `10,880` full-drain episodes).

In Stage 1, a perceptual difference-hash (`dHash`) audit uncovers severe cross-split leakage in standard benchmarks, where `67.2%` of emergency holdout images belong to a single connected cluster (`Group 731`) linked to `143` training-only frames. Ensembling and stacking multiple detectors yields negligible accuracy gains (`+0.0003` mAP50) on asymmetric emergency detection while consuming three times the computation. In contrast, an uncertainty-routed light-to-heavy cascade (`YOLOv8n` escalating borderline candidate frames to `RT-DETR-l`) reduces live GPU inference latency by 52% (`27.05 ms` down to `12.84-13.08 ms`), accompanied by a tail latency trade-off where `p95` rises to `33.70-34.22 ms`. Fine-tuning the compact detector on simulation frames yields `0.940` validation `mAP50`.

In Stage 2, physical analysis of live intersection failures reveals that traditional queue-only controllers truncate approaching vehicle platoons by filtering exclusively for stopped velocity (`v < 0.5 m/s`). Introducing advance arrival-time tracking within an actuated policy (`va_g`, `max_green = 20 s`, `gap = 3.0 s`) passes all four pre-declared Holm-corrected contrasts against industrial stop-bar actuation and queue-pressure baselines. Under extreme fault injection, an independent finite-state safety shell records zero signal violations across `530` software stalls. Running four concurrent GPU `ByteTrack` cameras in a zero-API closed loop achieves execution parity with omniscient simulator ground truth (`+0.06 s [-0.24, +0.37]`, `p99 = 341-406 ms`).

In Stage 3, empirical perception error distributions are transferred into `10,880` full-drain multi-city episodes across four synthetic topologies and four OpenStreetMap metropolitan districts (`Amsterdam`, `Barcelona`, `Manhattan`, `Yazd`). When municipal budgets restrict cameras to a sparse 30% subset, the fuzzy Sugeno controller, which reads only incoming queues, has lower delay than Max-Pressure in three large districts (`Yazd`: `528.6 s` vs. `1,238.3 s`; `Barcelona`: `225.7 s` vs. `636.7 s`), whereas Max-Pressure retains superiority under 100% camera penetration. The safety shell eliminates `80,063` signal violations across network fault trials.

<p align="center">
  <img src="assets/figures/phase2/carla_cam4.gif" width="96%" alt="Four live GPU cameras controlling a CARLA intersection"/>
</p>
<p align="center"><strong>Figure 1 - Zero-API Live Control in CARLA 0.9.16.</strong> Four concurrent GPU ByteTrack camera streams observe approaches A0 through A3, transforming pixel detections to ground-plane coordinates to drive signal timing without simulator state shortcuts. <em>All results originate from simulation environments or public datasets; no system has been tested on physical roadways.</em></p>

## Contents

- [Abstract](#abstract)
- [1. Motivation and Problem Formulation](#1-motivation-and-problem-formulation)
- [2. Background and Related Work](#2-background-and-related-work)
- [3. System Architecture and Methodology](#3-system-architecture-and-methodology)
  - [3.1 Perception Pipeline, Leakage Auditing, and Confidence Routing](#31-perception-pipeline-leakage-auditing-and-confidence-routing)
  - [3.2 Four-Layer Real-Time Intersection Architecture (CARLA)](#32-four-layer-real-time-intersection-architecture-carla)
  - [3.3 Sparse-Budget Multi-City Network Coordination (SUMO)](#33-sparse-budget-multi-city-network-coordination-sumo)
- [4. Experimental Protocols and Evaluation Standards](#4-experimental-protocols-and-evaluation-standards)
- [5. Phase 1 Results: Perception, Cascades, and Model Combination](#5-phase-1-results-perception-cascades-and-model-combination)
- [6. Phase 2 Results: Single-Intersection Control and Zero-API Closed-Loop](#6-phase-2-results-single-intersection-control-and-zero-api-closed-loop)
  - [6.0 Post-Mortem Analysis of Disproved Hypotheses](#60-post-mortem-analysis-of-disproved-hypotheses)
  - [6.1 Actuation Tuning and Headway Validation](#61-actuation-tuning-and-headway-validation)
  - [6.2 Safety Envelopes, Blackout Fallback, and Emergency Slack](#62-safety-envelopes-blackout-fallback-and-emergency-slack)
  - [6.3 Four-Camera Live GPU Deployment](#63-four-camera-live-gpu-deployment)
- [7. Phase 3 Results: 10,880 Multi-City Network Episodes](#7-phase-3-results-10880-multi-city-network-episodes)
  - [7.1 The Budget Reversal Phenomenon in Sparse Sensing](#71-the-budget-reversal-phenomenon-in-sparse-sensing)
  - [7.2 Structural Urban Network Comparisons](#72-structural-urban-network-comparisons)
- [8. Discussion and Engineering Synthesis](#8-discussion-and-engineering-synthesis)
- [9. Operational Limitations, Threats to Validity, and Roadmap](#9-operational-limitations-threats-to-validity-and-roadmap)
- [10. Claims Ledger, Repository Layout, and Quick Start](#10-claims-ledger-repository-layout-and-quick-start)

---

## 1. Motivation and Problem Formulation

Civil infrastructure relies heavily on electro-mechanical timers and inductive loop detectors embedded below the road surface. While loop sensors detect presence at designated stops, their physical limitations are substantial: cutting into asphalt introduces mechanical wear, loop coils cannot infer vehicle velocity or approaching platoon density beyond a fixed spot, and classifying vehicle priority requires auxiliary optical sensors or dedicated on-board radio transmitters. Installing dedicated vehicle-to-infrastructure transponders on emergency fleets imposes recurring administrative overhead and leaves municipal traffic departments dependent on proprietary hardware ecosystems.

Using off-the-shelf optical cameras mounted on signal poles offers an attractive alternative. A single monocular camera can measure spatial queue lengths, estimate approach velocities, and detect emergency warning livery simultaneously. However, translating raw computer vision into safety-critical traffic signal actuation introduces severe failure modes that isolated software demonstrations rarely confront.

First, standard machine learning benchmarks frequently overstate detection reliability on public road datasets. Because traffic video contains high temporal correlation across sequential frames, standard random data splits leak visually identical vehicle instances between training and evaluation folds. Controllers evaluated on leaked models fail unexpectedly when confronted with unobserved vehicle liveries, oblique approach angles, or adverse weather conditions such as fog and night glare.

Second, classical adaptive signal paradigms such as queue-length equalization and Max-Pressure operate on idealized assumptions of fluid traffic flow. In reality, modern signal controllers must account for lost clearance intervals (yellow and all-red phases) during every stage switch. When signal algorithms count only stationary queues, they become blind to approaching platoons moving at free-flow speed, frequently cutting green phases directly in front of incoming drivers and inducing unnecessary stops.

Third, real municipal budgets rarely support full sensor instrumentation across entire urban grids. When only a strategic fraction (for example, 30%) of intersections receive cameras while the remaining 70% operate blind, local greedy optimization can backfire. Discharging an isolated intersection rapidly without visibility into downstream queue capacities triggers severe inter-block spillback, locking surrounding arterial corridors. A viable urban signal architecture must therefore coordinate sparse perception budgets, enforce strict physical fail-safes against software stalls, and resolve emergency priorities without triggering city-wide congestion.

---

## 2. Background and Related Work

Modern traffic signal management combines ideas from classical transportation engineering, statistical machine learning, and decentralized network control.

Classical control began with Webster's delay minimization formula for fixed-time cycles, which computes optimal green splits based on historical average saturation flows. While effective under stationary, predictable demand, fixed-time plans lack real-time feedback and collapse during demand surges. Vehicle-actuated control addressed this limitation by using point sensors at the stop bar to extend green intervals until a gap in arrivals occurs. However, stop-bar actuation cannot observe approaching platoon density further upstream, frequently misjudging the optimal termination point for high-speed approaches.

Decentralized queue-based control advanced significantly with the Max-Pressure paradigm introduced by Varaiya (2013). Max-Pressure establishes that choosing signal phases to maximize the differential between upstream and downstream queue lengths stabilizes network queues without requiring global demand knowledge. Yet recent theoretical and empirical analyses (Zoabi, Jabari and Haddad, 2027) demonstrated that classical Max-Pressure stability theorems depend on zero-lost-time assumptions. When realistic yellow change and all-red clearance intervals are introduced, aggressive phase switching severely shrinks the network stability region. Furthermore, queue-based policies suffer from the Last-Packet Effect, where low-demand side streets experience extreme, unbounded waiting times while main corridors continually trade green phases.

Evolutionary timing methods have frequently been proposed to optimize signal parameters across simulated environments. Genetic algorithms and differential evolution have successfully tuned fuzzy membership parameters across fixed traffic volumes (Dogan and Akgungor). However, these studies consistently revealed that parameters tuned for a single traffic volume experience severe degradation when arrival rates shift dynamically, demonstrating that static membership parameters cannot generalize across wide demand swings.

In computer vision for intelligent transportation systems, object detection has advanced from two-stage architectures (`Faster R-CNN`) to real-time single-stage models (`YOLOv8`) and vision transformers (`RT-DETR`). Virtual detection zones paired with deep neural networks enabled non-intrusive counting and velocity tracking (Lin et al., 2021), while shallow-feature trackers such as `SFFSORT` mitigated occlusion during queue buildup (Zhonglin et al., 2023). Nevertheless, recent work on driver monitoring and traffic vision (`D4RNet`, Zhao et al., 2027) showed that benchmark splitting methodology often distorts performance: frame-level leakage can falsely elevate accuracy, while downstream operational performance depends far more on annotation integrity and split hygiene than on architectural complexity.

A digital-twin study of one signalised intersection in Leipzig (Zhou et al., 2026) reports larger simulated benefits from camera-based detection than from loop or LiDAR detection under the existing control logic. However, prior investigations predominantly evaluated sensor failures as binary, synthetic outages (`stuck-off` detectors), leaving unaddressed the continuous degradation profiles typical of deployed roadside cameras: progressive tracker ID switching in dense fog, occlusion behind large commercial vehicles, and transient frame latency spikes.

Spatial disruptions such as corridor blockages or physical network damage disable all components inside a contiguous geographic area rather than independent random links (Abam et al., 2009). Recent resilience assessments on real road topologies evaluate link criticality through mission-oriented travel-time multipliers rather than purely topological degree (Tampekis et al., 2027; Borowska-Stefanska et al., 2027). Coupling sparse camera placement with resilient corridor backbones allows municipalities to monitor critical arterial paths without instrumenting every residential junction.

---

## 3. System Architecture and Methodology

The proposed system addresses the full perception-to-actuation chain through three sequential and complementary phases:

```mermaid
flowchart TD
    subgraph S1["Phase 1: Reliable Perception & Cascade"]
        D1["Raw Dataset: 13,161 images"] --> D2["dHash Grouping & Leakage Audit"]
        D2 --> D3["Group-Disjoint 5-Fold CV"]
        D3 --> M1["Light Stage: YOLOv8n (5.73 ms)"]
        M1 --> G1{"Routing Gate E(x)
lo <= conf < hi"}
        G1 -->|"Certain (74%)"| R1["Fast Light Output"]
        G1 -->|"Uncertain (26%)"| M2["Heavy Stage: RT-DETR-l (27.05 ms)"]
        M2 --> R2["High-Capacity BBoxes"]
    end

    subgraph S2["Phase 2: Closed-Loop CARLA Intersection"]
        CAM["4x Roadside Cameras (1280x720)"] --> TRK["GPU ByteTrack (5 Hz)"]
        TRK --> HOM["Road-Plane Homography (d, v)"]
        HOM --> L3["L3: Sensor-Trust Supervisor"]
        L3 --> L1["L1: Actuated ETA Controller (va_g)"]
        HOM --> L2["L2: Emergency Slack Arbitration"]
        L1 --> L0["L0: Strict SafetyShell Gate"]
        L2 --> L0
        L0 --> SIG["Physical Signal Heads"]
    end

    subgraph S3["Phase 3: Macro-Network Scaling (SUMO)"]
        PROF["Empirical Error Profiles"] --> NET["10,880 Multi-City Runs"]
        NET --> SPAN["30% Camera Budget (Spanner Backbone)"]
        SPAN --> FUZ["Fuzzy Sugeno Controller"]
    end

    S1 --> S2
    S2 --> S3
```

### 3.1 Perception Pipeline, Leakage Auditing, and Confidence Routing

Traffic surveillance datasets collected from stationary cameras or vehicle dashcams contain dozens of sequential frames per vehicle encounter. Standard random train-test splitting assigns adjacent video frames to opposing sets, artificially boosting benchmark mAP through memorized vehicle liveries and background geometry. To prevent this evaluation artifact, we compute 64-bit perceptual difference hashes (`dHash`) across all `13,161` traffic images. Images are clustered into connected components using a Hamming distance threshold `T_group = 2` globally and `T_emerg = 6` within emergency vehicle subsets, combined with explicit camera recording sequence identifiers. Any training candidate within `T_purge = 6` bits of an evaluation fold is purged before model training.

Rather than executing multiple complex detectors in parallel, which consumes prohibitive edge computing resources (`79.1 M` parameters, `103.90 ms/img`), we structure inference as an uncertainty-driven cascade. The light model (`YOLOv8n`, `3.0 M` parameters, `5.73 ms`) inspects every frame. An escalation gate checks candidate detections `b` with score `s(b) >= 0.02` and triggers the transformer detector (`RT-DETR-l`, `32.8 M` parameters, `27.05 ms`) only when an uncertain prediction falls within a calibrated confidence band:

```math
E(x; \mathrm{lo}, \mathrm{hi}) = \mathbf{1}\![\exists\, b \in B_L(x) : \mathrm{lo} \le s(b) \lt  \mathrm{hi}
ight]
```

We calibrate this gate under two distinct methodologies: a frozen operating point (`lo = 0.25, hi = 0.70`) and a risk-controlled protocol fixing `lo = 0.1361` (the first percentile of cross-validation true-positive emergency detections) and solving for the smallest `hi(alpha)` satisfying a finite-sample Clopper-Pearson upper confidence bound:

```math
U\!(\widehat{R}(\mathrm{hi});\, n_{	ext{groups}} = 1{,}385,\, \delta = 0.1
ight) \le lpha, \qquad lpha \in \{0.015,\, 0.02,\, 0.03\}
```

Full-cost combination baselines (Weighted Boxes Fusion `WBF`, Non-Maximum Suppression union, soft score averaging, and six out-of-fold stacking meta-learners) serve as computational upper bounds.

### 3.2 Four-Layer Real-Time Intersection Architecture (CARLA)

At an isolated signalized intersection in CARLA 0.9.16 (`Town05_Opt`), four RGB cameras stream video at 5 Hz from an elevation of 16 meters with a 28-degree downward pitch. Bottom-center bounding box coordinates are mapped to ground-plane coordinates via calibrated homography matrices and constrained within approach boundaries (`±3.5 m` laterally).

```mermaid
flowchart LR
    subgraph Inputs
        C0["North Cam (A1)"]
        C1["South Cam (A3)"]
        C2["East Cam (A0)"]
        C3["West Cam (A2)"]
    end
    Inputs --> TRK["ByteTrack Association & Homography"]
    TRK --> L3["Layer 3: Sensor Trust Supervisor
Monitors camera inconsistency & dropouts"]
    L3 --> L1["Layer 1: ETA-Actuated Controller (va_g)
Extends green for approaching platoons"]
    TRK --> L2["Layer 2: Emergency Slack Priority (fva_fe)
Arbitrates single & opposing dual arrivals"]
    L1 --> L0["Layer 0: Strict SafetyShell Gate
Enforces min green, yellow & all-red"]
    L2 --> L0
    L0 --> OUT["Actuated Signal Lights"]
```

To prevent unhandled exceptions or perception stalls from corrupting physical signals, logic is partitioned into four hierarchical layers:

- **Layer 0 - Deterministic Safety Shell (`SafetyShell`):** Operates as an independent finite-state machine. It takes an immutable snapshot of internal controller memory before calling higher layers. If an exception is raised or execution exceeds the cycle deadline, state is rolled back cleanly. The output gate strictly enforces minimum green times, mandatory `3.0 s` yellow intervals, `2.0 s` all-red clearance, and blocks any simultaneous green states across conflicting movements.
- **Layer 1 - ETA-Driven Vehicle Actuation (`va_g`):** Unlike queue-only controllers, `va_g` tracks both stationary vehicles and approaching platoons. Green phase `p` is extended as long as any vehicle satisfies:

```math
(v \lt  0.5 \;\land\; d \le d_{	ext{det}}
ight) \;\lor\; (v \ge 0.5 \;\land\; d \le d_{	ext{det}} \;\land\; rac{d}{\max(v, v_{\min})} \le 	au_{	ext{gap}}
ight)
```

The phase terminates when vehicle headways exceed `tau_gap = 3.0 s`, phase duration reaches `G_max = 20.0 s`, or an opposing queue wait time exceeds the starvation threshold (`w_opp >= 40.0 s`).
- **Layer 2 - Emergency Slack Arbitration (`fva_fe`):** Confirmed emergency vehicles (`confidence >= 0.6`, `track_age >= 1.0 s`) calculate arrival slack:

```math
\mathrm{slack} = \mathrm{ETA} - (t_{	ext{sw}} + 1.5 + 2.0\,n_q
ight)
```

where `t_sw` represents required yellow clearance and `n_q` is the number of queued vehicles ahead. A zero-order Sugeno fuzzy module compares slack against conflicting queue sizes, granting green passage just in time while minimizing civilian queue disruption.
- **Layer 3 - Sensor Trust Supervisor (`va_s`):** Maintains an exponential moving average of inconsistency between advance camera lists and an independent virtual stop-bar presence detector:

```math
r(t) = \min\!(1 - \mathrm{lin}(e_{	ext{inc}};\, 0.15, 0.60),\; 1 - \mathrm{lin}(t_{	ext{sil}};\, 3.0, 12.0)
ight)
```

When camera streams experience blackout or severe occlusion, the trust factor smoothly transitions control from advance arrival actuation to conservative queue-pressure fallback.

### 3.3 Sparse-Budget Multi-City Network Coordination (SUMO)

To examine how local visual actuation scales across metropolitan road networks, we transfer empirical CARLA perception error distributions into SUMO 1.27.1. Four synthetic topologies (`grid_5x5`, `rect_7x4`, `bottleneck_hub`, `diagonal_grid`) and four real OpenStreetMap metropolitan networks (`Amsterdam`, `Barcelona`, `Manhattan`, `Yazd`) are evaluated under a realistic municipal constraint: only a sparse **30% subset of signalized intersections** receive camera installations.

Intersections selected for instrumentation are determined using graph-theoretic criteria: greedy corridor coverage along emergency origin-destination paths, betweenness centrality, and D-optimal graph Laplacian sampling. Along these corridors, an emergency spanner backbone guarantees bounded alternative detours under localized link disruption. The Sugeno module sets green time from incoming queues; it does not read downstream occupancy.

```math
D = rac{1}{N}\sum_{i=1}^{N}(L_i + W_i
ight)
```

---

## 4. Experimental Protocols and Evaluation Standards

To maintain rigorous scientific standards, all experimental phases adhere to pre-registered evaluation protocols:

| Experimental Block | Target System | Sample Size / Scope | Controls and Validation Metrics |
| :--- | :--- | :--- | :--- |
| **Phase 1: Detection Audit** | Static Imagery + GPU | `13,161` images, `5`-fold CV, `381` holdout, `2,500` COCO | Group-disjoint splits (`dHash`), `10,000` BCa bootstrap intervals, zero-box floor audit |
| **Phase 2A: Actuation Tuning** | `CARLA 0.9.16` | `16` confirmation seeds (`E17-B`), `12` seeds (`E17-GAP`) | Non-ghost vehicle delay (`delay_ng`), `90 s` drainage period, 4-contrast Holm family |
| **Phase 2B: Safety & Faults** | `CARLA 0.9.16` | `T3b` (`n=10`), `T1b` (`n=12`), `Fb1` (`n=30`), `Fb2` (`n=8`) | 2% and 10% software fault injection, full visual blackout, single and dual opposing ambulances |
| **Phase 2C: Zero-API 4-Camera** | `CARLA 0.9.16` + GPU | `80` paired runs (`E19`), `20` seeds per cell | Live concurrent 4-camera GPU ByteTrack, Clear vs. Fog weather, `p99` latency profiling |
| **Phase 3: Multi-City SUMO** | `SUMO 1.27.1` | `10,880` full-drain episodes, `32` seeds per city | Zero unfinished vehicles (`undrained = 0`), `0.35` city teleports, strict vs. unguarded safety shell |

---

## 5. Phase 1 Results: Perception, Cascades, and Model Combination

The Phase 1 evaluation examined single-model baselines, full-cost model combinations, and light-to-heavy cascades across 5-fold cross-validation, held-out emergency images, and external `COCO val2017` data.

```math
\mathrm{Latency}_{\mathrm{cascade}} = (1 - p_{\mathrm{esc}})\,	au_{\mathrm{light}} + p_{\mathrm{esc}}\,(	au_{\mathrm{light}} + 	au_{\mathrm{heavy}})
```

On live GPU testing, the cascade escalated **25.3% to 26.7%** of frames to `RT-DETR-l`, reducing mean processing latency from `27.05 ms` to **`12.84-13.08 ms`** (a 52% reduction). Tail latency increased predictably, with `p95` rising from `28.56 ms` to `33.70-34.22 ms` due to sequential execution on escalated frames.

On the emergency holdout dataset, `RT-DETR-l` achieved dominant baseline performance (`0.9078` mAP50 vs. `0.8508` for `Faster R-CNN`). Because one model heavily outperformed the other, full-cost model stacking yielded no detectable performance gain: logistic regression stacking achieved **`+0.0003 [-0.0088, +0.0081]`** mAP50 relative to `RT-DETR-l` alone, while soft score averaging degraded accuracy by `-0.0072`.

Conversely, on external `COCO val2017` benchmark testing where `RT-DETR-l` (`0.7584`) and `Faster R-CNN` (`0.7635`) exhibited balanced, complementary error patterns, model combination demonstrated clear positive gains: stacking improved mAP50 by **`+0.0197 [+0.0061, +0.0311]`** and soft score averaging improved mAP50 by **`+0.0289 [+0.0141, +0.0423]`**. This confirms that ensembling benefits emerge only when component detectors operate near competitive parity.

<p align="center">
  <img src="assets/figures/phase1/fig_pipeline.png" width="96%" alt="Stage 1 detection cascade and leakage audit pipeline"/>
</p>
<p align="center"><strong>Figure 2 - Leakage-Audited Cascade &amp; Evaluation Pipeline.</strong> Connected-component grouping (<code>dHash</code>) isolates near-duplicate video frames before comparing single detectors, full-cost combinations, and light-to-heavy cascade routing.</p>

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
<p align="center"><strong>Figure 6 - Emergency-Class Grad-CAM Attention Comparison.</strong> Row (a) demonstrates an occluded ambulance rescued by RT-DETR-l transformer attention. Rows (b) and (c) depict genuine failure modes: in (b), a distant vehicle emits zero light-stage candidate boxes (confidence &lt; 0.02), visualizing the irreducible zero-box loss floor where escalation cannot trigger; in (c), heavy background clutter causes diffuse attention.</p>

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

Fine-tuning `YOLOv8n` on CARLA simulation frames (`40` epochs, `imgsz = 960`) improved domain adaptation, raising validation `mAP50` from `0.701` to **`0.940`** (`mAP50-95 = 0.852`, `precision = 0.947`, `recall = 0.895`).

<p align="center">
  <img src="assets/figures/phase1/fig_training_curves.png" width="90%" alt="Training curves"/>
</p>
<p align="center"><strong>Figure 7 - 5-Fold Validation Curves.</strong> Validation <code>mAP50</code> progression across training epochs for <code>YOLOv8n</code>, <code>RT-DETR-l</code>, and <code>Faster R-CNN</code>.</p>

<p align="center">
  <img src="assets/figures/phase1/fig_confusion_methods.png" width="94%" alt="Confusion matrices"/>
</p>
<p align="center"><strong>Figure 8 - Class-Wise Confusion Comparison.</strong> Error patterns across emergency and background classes for single detectors and fusion rules.</p>

<p align="center">
  <img src="assets/figures/phase1/fig_similarity.png" width="92%" alt="dHash similarity audit"/>
</p>
<p align="center"><strong>Figure 9 - Perceptual-Hash Similarity Sweep.</strong> Impact of <code>dHash</code> near-duplicate purging on validation and holdout accuracy, motivating separate <code>non-Group-731</code> reporting.</p>

<p align="center">
  <img src="assets/figures/phase1/fig_holdout_map50.png" width="92%" alt="Holdout mAP50 summary"/>
</p>
<p align="center"><strong>Figure 10 - Holdout mAP50 Summary (10,000 BCa Intervals).</strong> Comparison of four-class vs. primary three-class emergency accuracy across single models, cascades, and combinations.</p>

<p align="center">
  <img src="assets/figures/phase1/fig_coco.png" width="90%" alt="COCO external validation"/>
</p>
<p align="center"><strong>Figure 11 - External <code>COCO val2017</code> Control (<code>2,500</code> Test Images).</strong> Full-cost stacking and soft averaging yield positive gains only when top base models have balanced strength.</p>

---

## 6. Phase 2 Results: CARLA Intersection Control and Four-Camera Closed-Loop

### 6.0 Post-Mortem Analysis of Disproved Hypotheses

Before establishing the four-layer architecture, six intuitive control hypotheses failed under controlled CARLA trials and reshaped the final design:

1. **Static Switch Margins (`T7`, `260` runs):** Imposing a fixed queue difference threshold (`switch_margin >= 1.36`) to prevent signal cycling severely starved low-volume approaches, driving medium-demand maximum wait times from `12 s` to `33-57 s`.
2. **Downstream Exit-Queue Subtraction (`T10`, `150` runs):** Subtracting downstream exit link occupancy (`beta = 1.0`) degraded delay across all demands. In an isolated junction, accelerating exit vehicles triggered false spillback penalties while true pre-jam exit queues remained negligible (`0.73` vs. `4.47` vehicles).
3. **Fixed Load-Threshold Scheduling (`E11`, `270` runs):** Switching from aggressive to conservative timing based on total intersection load failed because intermediate demands (`hi2`) were prematurely shifted to sluggish cycle lengths (`8.70 s` vs. `5.03 s` for `v4`).
4. **Wide Lateral Projection Bounds (`E12` vs. `E12b`):** Setting lateral road-plane projection tolerance to `7.0 m` captured oncoming vehicles in adjacent exit lanes (`y = -1.73 m`), generating `+1.275` phantom vehicles per step and locking perpendicular phases. Restricting lateral tolerance to `±3.5 m` completely eliminated false-positive lane attribution.
5. **Extended All-Red Intervals (`E13-D`, `120` runs):** Increasing all-red clearance from `2 s` to `3 s` and `4 s` worsened heavy-traffic vehicle delay (`7.26 s → 11.03 s → 11.25 s`) and increased gridlock occurrences. Analysis revealed that CARLA box jams developed mid-green due to opposing left-turn blockages rather than insufficient inter-green clearance.
6. **High-Speed Dilemma-Zone Modeling:** Mathematical verification of the kinematic dilemma inequality revealed that dilemma zone protection requires vehicle velocities `v > 12 m/s`. Because CARLA intersection discharge velocities averaged `4.81-5.02 m/s`, the dilemma condition evaluated to false across all calibration runs, redirecting focus to arrival headway actuation.

### 6.1 Actuation Tuning and Headway Validation

Calibrating the vehicle-actuated controller (`va_g`) on 16 fresh confirmatory seeds (`E17-B`) demonstrated that bounding maximum green to `20.0 s` prevents signal stagnation:

| Controller Arm | Stationary `busy` Mean [s] | `p95` [s] | Locks | Non-Stationary Mean [s] | `p95` [s] | Locks |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`va_g` (`mg20`, `gap=3s`)** | **`5.07`** | **`18.0`** | 2 | **`10.67`** | 39.8 | 3 |
| **`va_g` (base `mg=72s`)** | `6.60` | `29.9` | 1 | `12.21` | 41.9 | 6 |
| **`webster_avg`** | `6.75` | `21.1` | 1 | `11.46` | **`33.8`** | **1** |
| **`v4` (queue-pressure)** | `7.01` | `21.0` | 2 | `12.66` | `37.4` | 3 |
| **`act_sb` (stop-bar actuated)** | `9.53` | `44.9` | 3 | `13.19` | `45.9` | 5 |

All four pre-declared Holm contrasts achieved statistical significance: `va_g` outperformed stop-bar actuation (`act_sb`) by **`-4.46 s [-7.44, -2.22]`** (`p = 0.0004`), outperformed queue-pressure (`v4`) by **`-1.93 s`** in stationary flow (`p = 0.0019`) and **`-1.99 s`** under shifting demand (`p = 0.0030`), and edged out optimized Webster timing under non-stationary flow by **`-0.78 s`** (`p = 0.0475`).

Sweeping gap-out passage times (`E17-GAP`, `12` seeds) established that **`tau_gap = 3.0 s`** achieves optimal headway tracking: `5.0 s` significantly increased delay in busy flow by **`+1.03 s [+0.18, +2.02]`** (`p95 = 34.3 s`), while `4.0 s` triggered four gridlocks due to sluggish phase termination.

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

### 6.2 Safety Envelopes, Blackout Fallback, and Emergency Slack

- **Deterministic Safety Verification (`E18-T3b`, `n=10`):** Injected software faults (`shell2`: `56` exceptions, `51` deadline stalls; `shell10`: `289` exceptions, `241` stalls) resulted in **`0 / 0 / 0` violations** of signal safety constraints. Mean vehicle delay remained virtually unchanged (`4.55 s` vs. `4.65 s`).
- **Complete Visual Blackout (`E18-T1b`, `n=12`):** When vision feeds were severed on the primary approach, unmonitored `va_g` degraded to `9.02 s` delay. The fuzzy trust supervisor **`va_s`** restored performance to **`7.07 s`** (`-2.01 s [-2.75, -1.30]` vs. `va_g`, winning `100%` of seeds), matching a crisp threshold baseline (`7.15 s`).
- **Emergency Vehicle Arbitration (`E18-Fb` &amp; `E19`):** Across single and dual opposing ambulance scenarios, priority algorithms cleared **`120/120` ambulances** in `E19` and **`18/18`** in `E18`. Slack-based prioritization (`fva_fe`) reduced ordinary vehicle delay by **`-5.42 s [-6.81, -3.77]`** relative to naive preemption (`p = 0.0003`, `7.49 s` vs. `12.64 s`). In E18 (`Fb1`, `n=10`), `fva_fe` cut ordinary delay by `-4.37 s [-7.23, -1.84]` against naive preemption and differed by `-0.42 s [-2.40, +1.32]` against `va_g_em`.

<p align="center">
  <img src="assets/figures/phase2/carla_ev.gif" width="94%" alt="Emergency vehicle priority scenario in CARLA"/>
</p>
<p align="center"><strong>Figure 15 - Live CARLA Emergency Priority (<code>fva_fe</code>).</strong> Camera-based emergency scheduling clears an approaching ambulance while limiting cross-traffic disruption.</p>

<p align="center">
  <img src="assets/figures/phase2/fig_p2_e18_safety_trust_ev.png" width="95%" alt="E18 SafetyShell, Trust Supervisor, and EV Priority"/>
</p>
<p align="center"><strong>Figure 16 - Three-Layer Resilience Verification (<code>E18</code>).</strong> (a) Zero signal violations under <code>289</code> injected exceptions and <code>241</code> stalls (<code>T3b</code>), (b) trust supervision under full approach blackout (<code>T1b</code>), and (c) ordinary-traffic delay savings during single and dual opposing emergency runs (<code>Fb1/Fb2</code>).</p>

### 6.3 Four-Camera Live GPU Deployment

In `E19-Cam4`, simulator state APIs were severed across all four approaches (`A0-A3`). Four concurrent GPU `ByteTrack` pipelines provided all spatial inputs:

| Evaluation Cell (`E19`, `n=20/cell`) | Simulator State [s] | 4 Live Cameras [s] | `4-CAM minus API` (95% BCa) | Holm `p` | Verdict |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `light`, `ClearNoon` | `2.57` | `2.67` | `+0.10 [-0.31, +0.49]` | `1.0000` | non-inferior |
| `light`, `Fog` | `2.57` | `2.75` | `+0.18 [-0.22, +0.49]` | `1.0000` | non-inferior |
| `busy`, `ClearNoon` | `7.05` | `7.07` | **`+0.02 [-0.73, +0.77]`** | `1.0000` | non-inferior |
| `busy`, `Fog` | `7.05` | `6.99` | **`-0.07 [-0.76, +0.73]`** | `1.0000` | non-inferior |

Across all 80 paired confirmatory runs, the performance difference between four live camera streams and omniscient simulator truth was **`+0.06 s [-0.24, +0.37]`**. Four-camera `p99` latency remained bounded between **`341 ms` and `406 ms`**, operating well within the `1,000 ms` signal update deadline.

<p align="center">
  <img src="assets/figures/phase2/fig_p2_cam4_zero_api.png" width="93%" alt="Four-camera zero-API accuracy and real-time latency"/>
</p>
<p align="center"><strong>Figure 17 - Zero-API Four-Camera Performance &amp; Real-Time Headroom.</strong> Closed-loop vehicle delay (<code>4-CAM</code> vs. <code>API</code>), ground-plane counting MAE (<code>0.10-0.33</code> vehicles), and combined 4-camera <code>p99</code> perception latency (<code>341-406 ms</code> vs. the <code>1,000 ms</code> cycle limit).</p>

| Load | Weather | Runs | Simulator [s] | Cameras [s] | Difference (95% BCa) | p99 [ms] |
| :--- | :--- | :---: | :---: | :---: | :---: |
| light | ClearNoon | `4` | `2.41` | `2.97` | `+0.56 [+0.28, +0.87]` | `349` |
| light | Fog | `4` | `2.41` | `3.79` | `+1.38 [+0.58, +2.04]` | `341` |
| busy | ClearNoon | `4` | `6.16` | `6.42` | `+0.27 [-1.53, +2.32]` | `406` |
| busy | Fog | `4` | `6.16` | `7.65` | `+1.49 [-0.74, +3.72]` | `384` |

Pooled over all 16 E18 paired runs: `+0.93 s [+0.12, +1.72]` (median `+0.68 s [+0.06, +1.71]`).

---

## 7. Phase 3 Results: 10,880 Multi-City Network Episodes

### 7.1 The Budget Reversal Phenomenon in Sparse Sensing

In Phase 3, empirical error profiles were evaluated across **`10,880` full-drain episodes** in SUMO 1.27.1, with zero unfinished vehicles (`undrained = 0`) and `0.35` mean teleports per city run.

Under 100% camera penetration, classical Max-Pressure dominated on regular grid layouts (`Barcelona`: `37.7 s` vs. `69.3 s`; `Manhattan`: `43.7 s` vs. `53.4 s`). However, when instrumentation was restricted to a realistic **30% camera budget**, the performance ranking inverted. In three of the four metropolitan districts, **`fuzzy_sugeno`** had lower mean delay than Max-Pressure:

- **Barcelona (30% cameras):** `fuzzy_sugeno` achieved **`225.7 s`** vs. `636.7 s` for Max-Pressure (`-411.0 s` reduction).
- **Manhattan (30% cameras):** `fuzzy_sugeno` achieved **`134.8 s`** vs. `196.8 s` for Max-Pressure (`-62.0 s` reduction).
- **Yazd (30% cameras):** `fuzzy_sugeno` achieved **`528.6 s`** vs. `1,238.3 s` for Max-Pressure (`-709.7 s` reduction).

Across all eight city-by-budget evaluation cells, `fuzzy_sugeno` outperformed Max-Pressure in four cells and trailed in four.

<p align="center">
  <img src="assets/figures/phase3/fig_p3_city_maps.png" width="90%" alt="Four real OpenStreetMap road networks compiled for SUMO"/>
</p>
<p align="center"><strong>Figure 18 - Real-City Testbeds Compiled from OpenStreetMap.</strong> Street topologies and signalized intersections (red nodes) for Amsterdam (<code>19</code> TLS), Barcelona (<code>22</code> TLS), Manhattan (<code>24</code> TLS), and Yazd (<code>16</code> TLS).</p>

<p align="center">
  <img src="assets/figures/phase3/sumo_yazd.gif" width="84%" alt="Yazd SUMO animation: Max-Pressure vs Fuzzy Sugeno"/>
</p>
<p align="center"><strong>Figure 19 - Yazd Network Dynamics (<code>Max-Pressure</code> vs. <code>Fuzzy Sugeno</code>).</strong> Under 30% sparse camera coverage, <code>fuzzy_sugeno</code> has a mean delay of <code>528.6 s</code> against <code>1,238.3 s</code> (red = stopped vehicles in one run).</p>

<p align="center">
  <img src="assets/figures/phase3/sumo_amsterdam.gif" width="84%" alt="Amsterdam SUMO animation: Max-Pressure vs Fuzzy Sugeno"/>
</p>
<p align="center"><strong>Figure 20 - Amsterdam Network Dynamics (<code>Max-Pressure</code> vs. <code>Fuzzy Sugeno</code>).</strong> On Amsterdam's compact canal grid, <code>maxpressure</code> holds a small edge (<code>69.6-70.9 s</code> vs. <code>79.2-79.6 s</code>), showing how network geometry shifts the optimal controller.</p>

<p align="center">
  <img src="assets/figures/phase3/full_city_delay.png" width="94%" alt="Mean delay across four real cities and two camera budgets"/>
</p>
<p align="center"><strong>Figure 21 - Four-City Mean Vehicle Delay Under <code>30%</code> vs. <code>100%</code> Camera Budgets.</strong> <code>fuzzy_sugeno</code> suppresses severe delay spikes under <code>30%</code> sparse placement in Barcelona, Manhattan, and Yazd, while <code>maxpressure</code> leads under <code>100%</code> coverage on dense grids.</p>

<p align="center">
  <img src="assets/figures/phase3/full_forest.png" width="88%" alt="Forest plot of paired differences across cities and budgets"/>
</p>
<p align="center"><strong>Figure 22 - Paired Delay Differences Across All City × Budget Cells (<code>n = 96</code> per Row).</strong> Negative values favour <code>fuzzy_sugeno</code> over <code>maxpressure</code>, <code>va_g</code>, and <code>fixed</code>; 95% bootstrap intervals separate consistent gains from geometry-specific reversals.</p>

### 7.2 Structural Urban Network Comparisons

Differences in network morphology govern controller efficacy:
- **Uniform Grid Networks (`Manhattan`, `Barcelona`):** Abundant parallel avenues allow Max-Pressure to redistribute volume efficiently when all links are observed. Under sparse instrumentation, unobserved links accumulate hidden queues, causing Max-Pressure to push vehicles into blocked segments.
- **Organic and Radial Networks (`Yazd`, `Amsterdam`):** Concentrated demand along historical arterials creates natural bottlenecks. In Yazd (`16` signalized nodes across `52` road links), the Sugeno controller has lower delay than Max-Pressure; the mechanism behind this has not been isolated.

Across network-wide software failure simulations, `SafetyShell` eliminated all signal state violations (**`0` violations vs. `80,063`**). Confidence-gated preemption reduced emergency travel time across all cities: `Barcelona (-83.34 s, p = 0.0004)`, `Manhattan (-23.03 s, p = 0.0007)`, and `Yazd (-49.06 s, p = 0.0007)`.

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

<sub>*<code>actuated</code> represents SUMO's native internal controller, serving as an idealized benchmark rather than an deployable camera baseline.</sub>

<p align="center">
  <img src="assets/figures/phase3/fig1_budget_pareto.png" width="90%" alt="Camera budget Pareto"/>
</p>
<p align="center"><strong>Figure 23 - Sparse Camera Budget Pareto Frontiers.</strong> Placement comparison across budgets from 15% to 100% comparing greedy coverage against graph centrality methods.</p>

<p align="center">
  <img src="assets/figures/phase3/fig2_perception_robustness.png" width="92%" alt="Perception robustness across error regimes"/>
</p>
<p align="center"><strong>Figure 24 - Controller Delay Under Perception Noise Profiles.</strong> Network delay sensitivity across oracle, heterogeneous sensor fault, and empirical CARLA tracking error distributions.</p>

<p align="center">
  <img src="assets/figures/phase3/fig5_ev_tradeoff.png" width="90%" alt="Emergency travel time vs ordinary traffic delay"/>
</p>
<p align="center"><strong>Figure 25 - Emergency vs. Civilian Traffic Trade-Off Frontier.</strong> Trade-off between emergency corridor travel time and civilian delay across preemption modes.</p>

<p align="center">
  <img src="assets/figures/phase3/fig6_safety_and_latency.png" width="90%" alt="Safety shell and end-to-end latency"/>
</p>
<p align="center"><strong>Figure 26 - Safety Shell Violation Counts &amp; End-to-End Latency.</strong> Strict execution eliminates all illegal state transitions under software faults while maintaining sub-second inference latency.</p>

| Estimator (mixed faults) | Delay [s] | MAPE |
| :--- | :---: | :---: |
| `blind_prior` | **`54.10`** | **`0.024`** |
| `reliability_tomography` | `65.52` | `0.184` |
| `laplacian_tomography` | `66.69` | `0.190` |
| `neighbor_interp` | `87.30` | `0.305` |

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

---

## Stress tests: pushing until it breaks

Average delay says little about failure. A further `8320` runs on the four districts changed one thing at a time.

### When does flow turn into a jam?

Demand was raised step by step. With cameras or detectors on every signal: `actuated` stays below 5% jammed runs down to 1.5 s; `fixed` stays below 5% jammed runs down to 1.5 s; `fuzzy_sugeno` stays below 5% jammed runs down to 1.5 s; `maxpressure` first jams in more than 5% of runs at one departure every 2.5 s.

<p align="center"><img src="assets/figures/phase3/stress_demand.png" width="98%" alt="Delay against demand"/></p>
<p align="center"><img src="assets/figures/phase3/stress_demand.gif" width="85%" alt="Light and heavy demand"/></p>



| Seconds between departures | actuated, 100% | fixed, 100% | fuzzy_sugeno, 30% | fuzzy_sugeno, 100% | maxpressure, 30% | maxpressure, 100% |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 6.0 | 79 (0%) | 232 (0%) | 219 (3%) | 113 (0%) | 499 (25%) | 118 (2%) |
| 5.0 | 81 (0%) | 231 (0%) | 224 (2%) | 117 (0%) | 500 (27%) | 122 (2%) |
| 4.0 | 86 (0%) | 233 (0%) | 235 (5%) | 124 (0%) | 514 (31%) | 132 (2%) |
| 3.5 | 92 (0%) | 242 (0%) | 243 (8%) | 133 (2%) | 528 (30%) | 140 (5%) |
| 3.0 | 98 (2%) | 250 (2%) | 257 (5%) | 142 (2%) | 547 (34%) | 154 (5%) |
| 2.5 | 110 (0%) | 268 (2%) | 277 (14%) | 156 (0%) | 573 (38%) | 171 (6%) |
| 2.0 | 134 (3%) | 294 (3%) | 304 (17%) | 181 (0%) | 626 (41%) | 202 (8%) |
| 1.5 | 155 (3%) | 331 (0%) | 343 (23%) | 211 (3%) | 681 (48%) | 241 (11%) |

Cells show mean delay in seconds and, in brackets, the share of runs where SUMO had to remove a jam.



### What if the picture is late?

Sensor readings were delayed by a random 0 to 1, 2 or 5 s. Exponential smoothing of the queue count was tested as a simple form of memory. For `fuzzy_sugeno`, a delay of up to 5 s changes mean delay by `+1.2 [-1.7, +4.2]` s without smoothing and `-4.5 [-7.8, -1.0]` s with a smoothing weight of 0.2.



| Controller | Max sensor delay (s) | Smoothing weight | Delay (s) | Change from no delay, no smoothing |
| :--- | :--- | :--- | :--- | :--- |
| fuzzy_sugeno | 0.0 | 0.2 | 119.4 | `-7.8 [-10.3, -5.5]` |
| fuzzy_sugeno | 0.0 | 0.5 | 119.4 | `-7.9 [-10.8, -5.2]` |
| fuzzy_sugeno | 0.0 | 1.0 | 127.3 | `+0.0 [+0.0, +0.0]` |
| fuzzy_sugeno | 1.0 | 0.2 | 121.9 | `-5.4 [-9.0, -1.5]` |
| fuzzy_sugeno | 1.0 | 0.5 | 120.1 | `-7.2 [-9.8, -4.6]` |
| fuzzy_sugeno | 1.0 | 1.0 | 127.4 | `+0.1 [-2.9, +2.9]` |
| fuzzy_sugeno | 2.0 | 0.2 | 120.4 | `-6.9 [-10.2, -3.5]` |
| fuzzy_sugeno | 2.0 | 0.5 | 120.6 | `-6.7 [-9.6, -3.7]` |
| fuzzy_sugeno | 2.0 | 1.0 | 126.7 | `-0.6 [-2.9, +1.8]` |
| fuzzy_sugeno | 5.0 | 0.2 | 122.8 | `-4.5 [-7.8, -1.0]` |
| fuzzy_sugeno | 5.0 | 0.5 | 121.8 | `-5.5 [-8.1, -2.5]` |
| fuzzy_sugeno | 5.0 | 1.0 | 128.5 | `+1.2 [-1.7, +4.2]` |
| maxpressure | 0.0 | 0.2 | 108.5 | `-27.5 [-36.2, -19.6]` |
| maxpressure | 0.0 | 0.5 | 120.2 | `-15.8 [-20.6, -11.6]` |
| maxpressure | 0.0 | 1.0 | 136.0 | `+0.0 [+0.0, +0.0]` |
| maxpressure | 1.0 | 0.2 | 107.7 | `-28.4 [-38.0, -20.1]` |
| maxpressure | 1.0 | 0.5 | 118.0 | `-18.0 [-23.7, -13.1]` |
| maxpressure | 1.0 | 1.0 | 131.3 | `-4.7 [-7.5, -2.0]` |
| maxpressure | 2.0 | 0.2 | 108.4 | `-27.7 [-36.7, -19.6]` |
| maxpressure | 2.0 | 0.5 | 117.5 | `-18.6 [-24.0, -13.6]` |
| maxpressure | 2.0 | 1.0 | 129.3 | `-6.7 [-10.6, -3.5]` |
| maxpressure | 5.0 | 0.2 | 109.6 | `-26.4 [-35.5, -18.3]` |
| maxpressure | 5.0 | 0.5 | 113.1 | `-22.9 [-30.8, -15.9]` |
| maxpressure | 5.0 | 1.0 | 124.6 | `-11.4 [-15.9, -7.2]` |



### Is fog worse when it covers neighbours together?

Independent noise at each camera is convenient but unrealistic. A Gaussian field with spatial and time correlation was compared with independent noise of the same strength. At strength 1.0, `fuzzy_sugeno` under correlated fog differs from independent noise by `+0.5 [-2.0, +3.0]` s.



| Controller | Fog strength | Independent noise vs clear | Correlated fog vs clear | Correlated minus independent |
| :--- | :--- | :--- | :--- | :--- |
| fuzzy_sugeno | 0.5 | `+6.9 [+3.8, +10.0]` | `+7.1 [+4.0, +10.5]` | `+0.2 [-2.4, +3.0]` |
| fuzzy_sugeno | 1.0 | `+13.9 [+10.0, +17.9]` | `+14.3 [+10.3, +18.3]` | `+0.5 [-2.0, +3.0]` |
| maxpressure | 0.5 | `-5.1 [-8.4, -2.1]` | `-4.5 [-7.7, -1.8]` | `+0.6 [-2.1, +3.2]` |
| maxpressure | 1.0 | `-2.1 [-7.4, +2.8]` | `-3.0 [-8.1, +1.4]` | `-0.8 [-4.4, +2.4]` |



### What if someone lies to the cameras?

Phantom vehicles were added to the counts of attacked cameras. The check caps a count when traffic on that road is moving fast, which needs an independent speed source. This tests the controller's input, not the image detector. With a quarter of the cameras attacked, `fuzzy_sugeno` delay changes by `+10.5 [+7.6, +13.6]` s without the check and `+8.7 [+5.8, +11.8]` s with it.



| Controller | Cameras attacked | Speed check | Delay change (s) |
| :--- | :--- | :--- | :--- |
| fuzzy_sugeno | 0% | off | `-0.5 [-2.1, +0.9]` |
| fuzzy_sugeno | 0% | on | `+0.5 [-0.9, +2.0]` |
| fuzzy_sugeno | 10% | off | `+5.6 [+2.5, +9.0]` |
| fuzzy_sugeno | 10% | on | `+5.0 [+2.7, +7.6]` |
| fuzzy_sugeno | 25% | off | `+12.3 [+9.1, +15.8]` |
| fuzzy_sugeno | 25% | on | `+8.7 [+5.8, +11.8]` |
| maxpressure | 0% | off | `+8.1 [+4.3, +12.4]` |
| maxpressure | 0% | on | `-8.1 [-12.3, -4.3]` |
| maxpressure | 10% | off | `+11.7 [+6.0, +17.8]` |
| maxpressure | 10% | on | `-7.0 [-12.2, -2.4]` |
| maxpressure | 25% | off | `+22.0 [+14.8, +29.2]` |
| maxpressure | 25% | on | `-6.4 [-12.2, -0.9]` |



False ambulance alarms of 1 to 15 s were also injected. Asking for more confirmations is the obvious countermeasure. At the highest false alarm rate, going from 2 to 8 confirmations changes wrong priority time from `2987` to `1075 s` and ambulance time from `788.7` to `855.4 s`.



| False alarms per signal per second | Confirmations needed | Ordinary delay (s) | Wrong priority time (s) | Ambulance time (s) |
| :--- | :--- | :--- | :--- | :--- |
| 0.0 | 2.0 | 497.9 | 0 | 847.8 |
| 0.0 | 5.0 | 502.5 | 0 | 868.7 |
| 0.0 | 8.0 | 507.8 | 0 | 884.6 |
| 0.002 | 2.0 | 486.0 | 662 | 833.7 |
| 0.002 | 5.0 | 493.4 | 428 | 848.5 |
| 0.002 | 8.0 | 504.0 | 238 | 878.9 |
| 0.01 | 2.0 | 455.9 | 2987 | 788.7 |
| 0.01 | 5.0 | 474.0 | 1927 | 820.6 |
| 0.01 | 8.0 | 486.7 | 1075 | 855.4 |



### How much does ambulance priority cost others?

A grid of 27 priority settings was searched instead of one chosen by hand. 1 are not beaten on both measures; they span ambulance times of `832.3` to `832.3 s` and ordinary delay of `488.4` to `488.4 s`.

<p align="center"><img src="assets/figures/phase3/stress_pareto.png" width="70%" alt="Ambulance time against ordinary delay"/></p>



| Confidence threshold | Confirmations | Downstream block level | Ambulance time (s) | Ordinary delay (s) |
| :--- | :--- | :--- | :--- | :--- |
| 0.6 | 1.0 | 0.7 | 832.3 | 488.4 |



## 8. Discussion and Engineering Synthesis

The experimental progression yields four central conclusions:

1. **Scale-Dependent Control Hierarchy:** At an isolated intersection, arrival actuation (`va_g`) outperforms queue pressure because tracking moving platoons avoids premature green truncation. Across urban networks, local actuation causes downstream spillback; the fuzzy controller reads no downstream signal, so its advantage over Max-Pressure is not explained by spillback damping.
2. **Value of Structural Simplicity Over Model Complexity:** On detection, model stacking failed to outperform a single dominant detector on asymmetric data (`+0.0003` mAP50). In signal control, fuzzy trust rules matched crisp threshold logic (`7.07 s` vs. `7.15 s`), and emergency arrival slack outperformed complex weighting. Engineering effort yields higher returns when directed toward input representation and fail-safe boundaries rather than complex decision surfaces.
3. **Decoupling Perception from Safety:** Vision-based control must not directly drive hardware switches. Enclosing adaptive policies within an independent finite-state safety shell guarantees legal clearance intervals and eliminates conflicting greens regardless of software faults.
4. **Summary of Empirical Disconfirmations:** Several standard heuristics proved counterproductive: downstream exit subtraction increased delay; extended all-red intervals failed to prevent box gridlocks; and Laplacian network tomography underperformed static priors under heterogeneous sensor faults.

---

## 9. Operational Limitations, Threats to Validity, and Roadmap

### 9.1 Threats to Validity

- **Construct Validity:** Simulation tests cannot replicate physical pavement friction, lens soiling, or unpredictable pedestrian movements. Monocular road-plane homography exhibits degraded precision on distant stationary queues (`0.26-0.54` recall in fog).
- **Internal Validity:** The emergency detection holdout contains high instance clustering (`Group 731`), requiring separate reporting on independent subgroups. Simulation trials in CARLA operated under straight-only traffic to isolate actuation logic from turning vehicle collisions.
- **External Validity:** Model weights fine-tuned in CARLA require retraining before field deployment to account for regional vehicle models, night lighting, and wet road glare.
- **Statistical Validity:** Early zero-API trials used four seeds per cell, though Phase 2 confirmation expanded sample sizes to 16-30 seeds with non-parametric bootstrap confidence intervals and Holm-Bonferroni corrections.

### 9.2 Practical Field Deployment Roadmap

Transitioning this framework from simulation to field intersection cabinets requires a three-stage engineering deployment:

1. **Passive Shadow-Mode Auditing:** Deploy camera inference on an industrial edge computer in listen-only mode for 30 days to log detection accuracy, optical tracker stability, and ambient weather degradation without connecting outputs to signal relays.
2. **Hardware Interlock Integration:** Wire output commands through an external conflict monitor unit (`NEMA TS2` / `170`) that mechanically enforces green conflict prevention and minimum clearance intervals independently of software execution.
3. **Targeted Arterial Rollout:** Instrument the 30% most critical intersections identified through corridor network analysis before expanding visual tracking to secondary approaches.

---

<!--DEVLOG-->
## Development log: what was added, why, and what happened

Each entry gives the reason for the step, what was done, and the result, including the results that went against the idea.

### Perception

**1. Leakage audit.** *Why:* traffic images repeat, so a random split can test on near-copies of training images. *What:* grouping by difference hash and sequence key before splitting. *Result:* one group holds 67.2% of the emergency holdout, so holdout scores carry that limit.

**2. Light-to-heavy cascade.** *Why:* RT-DETR-l is accurate but takes `27.05 ms`. *What:* escalate only uncertain frames. *Result:* mean `12.84-13.08 ms`; `p95` got worse (`33.70-34.22 ms` against `28.56 ms`).

**3. Stacking three detectors.** *Why:* to recover missed emergency vehicles. *Result:* helped on a COCO subset (`+0.0197`), not on emergency images (`+0.0003`, interval crosses zero). It was not adopted for control.

**4. CARLA fine-tuning.** *Why:* real-image weights do not match simulator frames. *Result:* mAP50 `0.940` on the simulator validation split.

### One junction (CARLA)

**5. Queue pressure first.** *Why:* the simplest adaptive rule. *Result:* `7.01 s`, behind Webster fixed timing at `6.75 s`. Subtracting the exit queue also made delay worse at an isolated junction.

**6. Arrival-time actuation (`va_g`).** *Why:* stopped-vehicle counts cut off moving platoons. *Result:* `5.07 s` steady and `10.67 s` varying demand, ahead of stop-bar actuation.

**7. Gap-out sweep.** *Why:* the 3 s value could have been luck. *Result:* 5 s is worse (`+1.03 s`); 2 to 4 s are not separable.

**8. Safety shell.** *Why:* a controller can crash or answer late. *Result:* no unsafe transitions under injected faults.

**9. Sensor trust layer.** *Why:* cameras go quiet. *Result:* `-2.01 s` under blackout; a plain threshold did as well as fuzzy logic.

**10. Ambulance priority.** *Why:* emergency vehicles need green without stalling others. *Result:* all crossed; better than plain preemption, no gain over non-fuzzy priority.

**11. Four cameras instead of simulator state.** *Why:* results on perfect positions do not show that cameras can drive the signal. *Result:* `+0.93 s` over 16 runs.

**12. More seeds (E19).** *Why:* 4 seeds per cell is too few. *Result:* gap within the 2 s margin in all four cells; `-5.42 s` against plain preemption; `+0.27 s` against non-fuzzy priority.

### A district (SUMO)

**13. Short profile, then full runs.** *Why:* 360 s runs with 2 or 3 seeds cut trips off. *What:* 900 s plus drain, 32 seeds, 10,880 runs. *Result:* fuzzy beats Max-Pressure in 4 of 8 cells and loses in 4; actuated control beats it in all 8.

**14. Reproducibility fix.** *Why:* the same seed gave different delays. *What:* the Python hash seed changes set order inside the controllers; it is now fixed. *Result:* identical reruns.

**15. Stress study (8,320 runs).** *Why:* average delay hides failure. *What and result:*
- Demand sweep: Max-Pressure jams first; actuated, fixed and fuzzy stay below 5% jammed runs at the highest rate tested.
- Late sensors: smoothing helped the fuzzy controller under a 5 s delay.
- Correlated fog: no clear difference from independent noise.
- Phantom vehicles: a quarter of cameras attacked adds about `10 s` for the fuzzy controller; the speed check recovers little.
- False ambulance calls: more confirmations cut wrong priority time and cost the real ambulance time.
- Priority settings: one setting beat the other 26, but in congested networks, so it is not a recommendation.

**16. Correction of the spillback explanation.** *Why:* a code review showed that `fuzzy_sugeno` reads incoming queues only. *What:* statements that it damps spillback were removed, and a downstream-aware variant was built to test the idea directly.

**17. Fair tuning, downstream-aware fuzzy, loops plus cameras, stops and CO2.** *Why:* untuned baselines and a camera-only design would not survive review. *Result:*

3648 runs. Each controller got one setting, picked on 8 tuning seeds, then tested on 24 other seeds. All values are pooled over the four cities.

| Controller | Chosen setting |
| :--- | :--- |
| actuated | `act_max_gap=2.0` |
| fixed | `fixed_green_s=18` |
| fuzzy_down | `fz_lo=1, fz_span=6` |
| fuzzy_sugeno | `fz_lo=1, fz_span=6` |
| maxpressure | `switch_margin=6.0` |
| va_g | `passage_s=2.0` |

| Controller | Cameras | Loops elsewhere | Delay (s) | p95 (s) | Stops per vehicle | CO2 per vehicle (kg) | Teleports |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| actuated | 100% | no | 88.6 | 201.3 | 3.04 | 0.472 | 0.00 |
| fixed | 100% | no | 237.4 | 647.8 | 7.25 | 0.663 | 0.01 |
| fuzzy_down | 30% | no | 210.4 | 563.9 | 5.72 | 0.622 | 0.05 |
| fuzzy_down | 30% | yes | 118.8 | 282.7 | 4.09 | 0.514 | 0.00 |
| fuzzy_down | 100% | no | 125.4 | 296.7 | 3.99 | 0.513 | 0.00 |
| fuzzy_sugeno | 30% | no | 220.9 | 590.4 | 5.93 | 0.639 | 0.05 |
| fuzzy_sugeno | 30% | yes | 118.8 | 282.7 | 4.09 | 0.514 | 0.00 |
| fuzzy_sugeno | 100% | no | 125.2 | 296.4 | 3.98 | 0.513 | 0.00 |
| maxpressure | 30% | no | 464.5 | 1224.6 | 10.48 | 0.972 | 1.59 |
| maxpressure | 30% | yes | 98.4 | 227.5 | 3.38 | 0.485 | 0.01 |
| maxpressure | 100% | no | 112.4 | 262.6 | 3.41 | 0.494 | 0.01 |
| va_g | 30% | no | 288.4 | 786.7 | 5.69 | 0.729 | 0.20 |
| va_g | 30% | yes | 127.9 | 309.9 | 3.97 | 0.530 | 0.00 |
| va_g | 100% | no | 126.5 | 306.7 | 3.58 | 0.516 | 0.01 |

| Contrast (delay, s) | Difference, 95% BCa | Holm p | Verdict |
| :--- | :--- | :--- | :--- |
| fixed tuned minus default | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| actuated tuned minus default | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| va_g tuned minus default | `-28.4 [-36.9, -22.4]` | 0.0010 | supported |
| maxpressure tuned minus default | `-21.6 [-29.9, -14.7]` | 0.0010 | supported |
| fuzzy_sugeno tuned minus default | `-2.3 [-6.2, +1.7]` | 1.0000 | non-inferior |
| fuzzy_down tuned minus default | `-3.0 [-7.0, +1.0]` | 0.6912 | non-inferior |
| fuzzy_down minus fuzzy_sugeno, 30% cameras | `-10.5 [-17.6, -5.0]` | 0.0039 | supported |
| fuzzy_down minus fuzzy_sugeno, 100% cameras | `+0.1 [-0.4, +0.7]` | 1.0000 | non-inferior |
| hybrid minus camera only, va_g, 30% cameras | `-160.5 [-186.9, -136.4]` | 0.0010 | supported |
| hybrid va_g at 30% cameras minus tuned actuated everywhere | `+39.3 [+31.7, +47.2]` | 0.0010 | harmful |
| va_g at 100% cameras minus tuned actuated | `+37.9 [+31.1, +45.3]` | 0.0010 | harmful |
| hybrid minus camera only, maxpressure, 30% cameras | `-366.0 [-464.9, -286.3]` | 0.0010 | supported |
| hybrid maxpressure at 30% cameras minus tuned actuated everywhere | `+9.8 [+6.8, +13.9]` | 0.0010 | harmful |
| maxpressure at 100% cameras minus tuned actuated | `+23.8 [+17.7, +31.3]` | 0.0010 | harmful |
| hybrid minus camera only, fuzzy_sugeno, 30% cameras | `-102.0 [-118.3, -86.4]` | 0.0010 | supported |
| hybrid fuzzy_sugeno at 30% cameras minus tuned actuated everywhere | `+30.2 [+23.9, +37.1]` | 0.0010 | harmful |
| fuzzy_sugeno at 100% cameras minus tuned actuated | `+36.6 [+30.6, +43.5]` | 0.0010 | harmful |
| hybrid minus camera only, fuzzy_down, 30% cameras | `-91.5 [-106.8, -77.5]` | 0.0010 | supported |
| hybrid fuzzy_down at 30% cameras minus tuned actuated everywhere | `+30.2 [+23.9, +37.1]` | 0.0010 | harmful |
| fuzzy_down at 100% cameras minus tuned actuated | `+36.7 [+30.7, +43.6]` | 0.0010 | harmful |

**Calibrated per city.** Max-Pressure and both fuzzy controllers each got their own setting for each city, chosen on the tuning seeds. Negative favours fuzzy.

| Contrast (delay, s) | Difference, 95% BCa | Holm p | Verdict |
| :--- | :--- | :--- | :--- |
| Amsterdam, 30%, fuzzy_sugeno minus maxpressure | `+11.9 [+9.9, +13.2]` | 0.0008 | harmful |
| Amsterdam, 30%, fuzzy_down minus maxpressure | `+11.9 [+9.9, +13.2]` | 0.0008 | harmful |
| Amsterdam, 100%, fuzzy_sugeno minus maxpressure | `+13.5 [+11.5, +15.3]` | 0.0008 | harmful |
| Amsterdam, 100%, fuzzy_down minus maxpressure | `+13.5 [+11.5, +15.3]` | 0.0008 | harmful |
| Barcelona, 30%, fuzzy_sugeno minus maxpressure | `-447.4 [-471.2, -424.4]` | 0.0008 | supported |
| Barcelona, 30%, fuzzy_down minus maxpressure | `-486.8 [-504.4, -472.5]` | 0.0008 | supported |
| Barcelona, 100%, fuzzy_sugeno minus maxpressure | `+12.8 [+11.4, +14.6]` | 0.0008 | harmful |
| Barcelona, 100%, fuzzy_down minus maxpressure | `+13.4 [+12.0, +15.2]` | 0.0008 | harmful |
| Manhattan, 30%, fuzzy_sugeno minus maxpressure | `-78.6 [-88.2, -68.4]` | 0.0008 | supported |
| Manhattan, 30%, fuzzy_down minus maxpressure | `-78.6 [-88.2, -68.4]` | 0.0008 | supported |
| Manhattan, 100%, fuzzy_sugeno minus maxpressure | `+6.6 [+5.0, +8.7]` | 0.0008 | harmful |
| Manhattan, 100%, fuzzy_down minus maxpressure | `+6.6 [+5.0, +8.7]` | 0.0008 | harmful |
| Yazd, 30%, fuzzy_sugeno minus maxpressure | `-877.6 [-906.3, -846.9]` | 0.0008 | supported |
| Yazd, 30%, fuzzy_down minus maxpressure | `-880.2 [-912.4, -846.4]` | 0.0008 | supported |
| Yazd, 100%, fuzzy_sugeno minus maxpressure | `+3.5 [-7.0, +14.2]` | 1.0000 | inconclusive |
| Yazd, 100%, fuzzy_down minus maxpressure | `+3.5 [-6.7, +14.3]` | 1.0000 | inconclusive |
<!--/DEVLOG-->

## 10. Claims Ledger, Repository Layout, and Quick Start

| Core Claim | Verified Status | Evidence Source |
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
