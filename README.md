<div align="center">

<img src="assets/banner.svg" width="100%" alt="Traffic signal control with camera perception"/>

# Keeping a city junction out of gridlock with a few cameras

Vehicle detection, a four-layer signal controller, and a district-scale test of what it can and cannot do.

</div>

<p align="center"><img src="assets/figures/phase2/carla_cam4.gif" width="95%" alt="Signals driven by four cameras"/></p>

## In short

- At one CARLA junction, four cameras can drive the signal with delay close to control from exact simulator positions.
- In four city districts with cameras on 30% of junctions, mean delay is `221 s` for the fuzzy controller, `210 s` for the downstream-aware variant, `288 s` for arrival-time control and `464 s` for Max-Pressure.
- At 30% cameras the fuzzy controller is only `17 s` below plain fixed timing (`237 s`) on average, so sparse cameras alone buy little.
- The fuzzy controller does not win everywhere. In Amsterdam it is slower than Max-Pressure at both camera budgets.
- Actuated control with loop sensors on every approach (`89 s`) beats the first camera-only controllers in the four cities.
- A revised rule `fuzzy_gp` has lower delay than Max-Pressure in 12 of 16 network and camera settings, including all 8 with cameras everywhere, and higher delay in 3, all with 30% cameras.
- The four-layer stack was tested at one junction. The district runs test controllers one at a time, not the whole stack.

[Problem](#1-the-gridlock-problem) · [Method](#2-methodology) · [Results](#3-results) · [Claims](#4-claims-and-evidence) · [Limitations](#5-limitations) · [Future work](#6-future-work) · [Run it](#7-run-it) · [Full record](#8-full-record)

## 1. The gridlock problem

A junction jams when vehicles arrive faster than green time can clear them. In a district the queue then reaches the junction upstream, which cannot discharge into a full road even on green. Three things make this harder with cameras: most junctions have none, the ones that do see only part of the queue, and an ambulance may need the green at the worst moment.

The first answer was a fuzzy controller over measured queues. Testing showed where that was not enough, and each failure added a layer or a correction.

<p align="center"><img src="assets/figures/phase3/stress_demand.gif" width="85%" alt="The same network under light and heavy demand"/></p>

## 2. Methodology

### 2.1 Four layers at one junction

```mermaid
flowchart TB
    C[Cameras and tracker] --> L3[L3 sensor trust]
    L3 --> L1[L1 arrival-time actuation]
    C --> L2[L2 ambulance priority]
    L1 --> L0[L0 safety shell]
    L2 --> L0
    L0 --> S[Signal heads]
```

#### L0: safety shell

The controller only proposes a phase. The shell changes the lights. If the proposal raises an error or arrives after the 150 ms deadline, the shell falls back to the current green, or to the next phase in the cycle once maximum green has passed:

```math
p_{t} = \begin{cases} p_{\mathrm{ctrl}} & \text{valid and on time} \\ p_{t-1} & \text{failed and } \tau < G_{\max} \\ \mathrm{next}(p_{t-1}) & \text{failed and } \tau \ge G_{\max} \end{cases}
```

A change is allowed only after minimum green, and always passes through yellow and all-red:

```math
\tau \ge G_{\min} \;\Rightarrow\; \text{green} \to \text{yellow (3 s)} \to \text{all red (2 s)} \to \text{new green}
```

#### L1: arrival-time actuation

A stopped vehicle within detector range, or a moving one that will reach the line within the passage time, keeps the green:

```math
\mathrm{call}(\phi) = \exists i \in \phi: \; d_i \le D \;\wedge\; \left( v_i < 0.5 \;\lor\; \frac{d_i}{\max(v_i, v_{\min})} \le h \right)
```

The green moves when the other side has demand and either maximum green is reached, or minimum green has passed, the current phase has no call and no vehicle is in the dilemma zone.

#### L2: ambulance priority with TSK rules

Priority starts when the spare time before the ambulance arrives falls below a margin:

```math
\mathrm{slack} = \frac{d}{\max(v,2)} - \left( t_{\mathrm{switch}} + 1.5 + 2 n_q \right) \le M
```

The margin is a zero-order TSK system over detector confidence (c) and cross-traffic cost (k), with memberships ramping from 0 to 1 over confidence 0.6 to 0.9 and 1 to 5 moving vehicles:

```math
M = \frac{6\,(1-c) + 3\,c\,(1-k) + 1.5\,c\,k}{(1-c) + c\,(1-k) + c\,k}
```

| If | then margin |
| :--- | :--- |
| confidence is low | 6 s |
| confidence is high and cross traffic is cheap | 3 s |
| confidence is high and cross traffic is costly | 1.5 s |

#### L3: sensor trust

The camera list of approaching vehicles is checked against an independent stop-line count. Trust (T) falls with disagreement or silence, and the switch decision is a weighted vote of the arrival-time rule (a) and a queue-pressure rule (q):

```math
\mathrm{switch} \iff T\,a + (1-T)\,q \ge 0.5
```

### 2.2 District controllers

**Sugeno green split.** With served queue and strongest competing queue mapped to a membership that rises over a span:

```math
\mu(q) = \min\left(1, \max\left(0, \frac{q - q_{lo}}{s}\right)\right)
```

```math
g = \frac{(1-\mu_s)(1-\mu_c)(G_{\min}+2) + (1-\mu_s)\mu_c G_{\min} + \mu_s(1-\mu_c)G_{\max} + \mu_s \mu_c \frac{G_{\min}+G_{\max}}{2}}{(1-\mu_s)(1-\mu_c) + (1-\mu_s)\mu_c + \mu_s(1-\mu_c) + \mu_s \mu_c}
```

**Downstream discount** used by `fuzzy_down`, from the exit-road occupancy (o):

```math
r(o) = \min\left(1, \max\left(0, \frac{o - 0.55}{0.30}\right)\right), \qquad q' = q\,(1 - r(o))
```

**Max-Pressure** picks the phase with the largest difference between incoming and outgoing queues and switches only if the gain exceeds a margin.

**`fuzzy_gp`** values a phase as discounted incoming queue minus a share (w) of the exit queue, and moves the green when a rival beats it by a fuzzy margin that shrinks with green age. An empty green ends at once; a junction without cameras keeps the plain Sugeno rule.

```math
V_p = q_p\,(1 - r(o_p)) - w\,q^{out}_p
```

```math
\Delta = \left[(1-\mu_s)(1-\mu_c) + \mu_s(1-\mu_c) H + \mu_s \mu_c \frac{H}{2}\right]\left(1 - \frac{\tau}{G_{\max}}\right)
```

## 3. Results

### 3.1 Perception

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

### 3.2 One junction

Arrival-time control (`va_g`) beat its baselines on straight-only traffic. The safety shell held under injected faults. The trust layer helped during camera blackout, but a plain threshold did as well as fuzzy trust. Fuzzy priority beat plain preemption and showed no gain over non-fuzzy priority.

<p align="center"><img src="assets/figures/phase2/fig_p2_e17b_controllers.png" width="95%" alt="Junction controller comparison"/></p>
<p align="center"><img src="assets/figures/phase2/carla_ev.gif" width="95%" alt="Ambulance priority run"/></p>

### 3.3 Four districts

<p align="center"><img src="assets/figures/final/city_30.png" width="95%" alt="Delay by city with 30 percent cameras"/></p>
<p align="center"><img src="assets/figures/final/city_100.png" width="95%" alt="Delay by city with cameras everywhere"/></p>

With 30% cameras the fuzzy controllers are far ahead of camera-only Max-Pressure in Barcelona, Manhattan and Yazd, and behind it in Amsterdam. Keeping loop actuation at junctions without cameras cuts delay sharply, yet still does not beat loops everywhere: in these runs, cameras did not add value where loops already existed.

<p align="center"><img src="assets/figures/final/forest.png" width="95%" alt="Paired contrasts"/></p>

### 3.4 Why Amsterdam is lost

With cameras everywhere, the fuzzy controller there switches `116` times per junction per hour for `103.2 s` delay; Max-Pressure switches `57` times for `62.7 s`. Every switch costs yellow and all-red time. Calibrating the fuzzy thresholds city by city did not remove the gap, so the searched parameters are not enough. Switch count alone does not explain it: the later `fuzzy_gp` rule switches more than Max-Pressure there and still has lower delay. The likely cause is that `fuzzy_sugeno` holds a preset green after its queue has cleared. This was not isolated by a separate test. Minimum green, yellow and all-red times were not tuned.

### 3.5 Light, medium and heavy load

From the separate demand sweep (default settings, not the tuned ones). Light is one departure every 5 to 6 s, medium 3 to 4 s, heavy 1.5 to 2.5 s.

<p align="center"><img src="assets/figures/final/load.png" width="95%" alt="Delay against demand"/></p>

| Comparison (first minus second) | Delay change (s), 95% BCa | Holm p | Reading |
| :--- | :--- | :--- | :--- |
| light load: fuzzy minus maxpressure, 30% | `-278.4 [-343.2, -216.3]` | 0.0006 | lower delay |
| light load: fuzzy minus maxpressure, 100% | `-5.0 [-15.0, +3.0]` | 0.7586 | inconclusive |
| light load: fuzzy 30% minus fixed timing | `-10.7 [-27.8, +4.2]` | 0.7586 | inconclusive |
| light load: fuzzy 100% minus actuated | `+35.2 [+27.9, +44.5]` | 0.0006 | **higher delay** |
| medium load: fuzzy minus maxpressure, 30% | `-284.7 [-358.7, -218.0]` | 0.0006 | lower delay |
| medium load: fuzzy minus maxpressure, 100% | `-9.3 [-22.2, +1.0]` | 0.6265 | neutral (within margin) |
| medium load: fuzzy 30% minus fixed timing | `+3.6 [-14.6, +19.5]` | 0.7586 | inconclusive |
| medium load: fuzzy 100% minus actuated | `+40.8 [+34.5, +48.7]` | 0.0006 | **higher delay** |
| heavy load: fuzzy minus maxpressure, 30% | `-318.5 [-411.5, -237.2]` | 0.0006 | lower delay |
| heavy load: fuzzy minus maxpressure, 100% | `-21.7 [-38.6, -8.3]` | 0.0396 | lower delay |
| heavy load: fuzzy 30% minus fixed timing | `+10.7 [-6.3, +26.9]` | 0.7586 | inconclusive |
| heavy load: fuzzy 100% minus actuated | `+49.9 [+43.1, +59.0]` | 0.0006 | **higher delay** |

### 3.6 Ambulance priority against ordinary delay

These settings were compared in congested 30% camera networks, so they show the trade-off and are not a recommendation.

<p align="center"><img src="assets/figures/final/pareto.png" width="70%" alt="Ambulance time against ordinary delay"/></p>

### 3.7 A revised rule: fuzzy_gp

The rule was designed after the results above and tried first on the synthetic grids, so neither network set is untouched; only the test seeds are new. Tuning chose an exit-queue weight of zero, so the final rule uses no exit-queue subtraction and the ablation below is identical by construction. It still discounts a queue whose exit road is nearly full. Against `actuated` with full cameras it is lower in 3 of 8 networks, higher in 3 and within the margin in 2.

<p align="center"><img src="assets/figures/final/gp_30.png" width="95%" alt="fuzzy_gp with 30 percent cameras"/></p>
<p align="center"><img src="assets/figures/final/gp_100.png" width="95%" alt="fuzzy_gp with cameras everywhere"/></p>

1728 test runs on 24 new seeds, eight networks. Settings were chosen on city tuning seeds only.

| Network | Cameras | fuzzy_gp | maxpressure | fuzzy_sugeno | actuated (all sensed) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Amsterdam | 30% | 58.8 | 64.2 | 107.0 | 65.8 |
| Amsterdam | 100% | 59.1 | 64.2 | 106.9 | 65.8 |
| Barcelona | 30% | 221.4 | 230.7 | 157.5 | 35.2 |
| Barcelona | 100% | 33.9 | 41.0 | 52.1 | 35.2 |
| Manhattan | 30% | 133.2 | 196.6 | 126.9 | 35.9 |
| Manhattan | 100% | 40.5 | 47.8 | 48.8 | 35.9 |
| Yazd | 30% | 527.6 | 1376.9 | 490.7 | 216.3 |
| Yazd | 100% | 236.1 | 299.1 | 299.4 | 216.3 |
| bottleneck_hub | 30% | 54.0 | 52.7 | 82.6 | 58.4 |
| bottleneck_hub | 100% | 44.3 | 50.2 | 71.8 | 58.4 |
| diagonal_grid | 30% | 144.7 | 99.3 | 102.9 | 185.8 |
| diagonal_grid | 100% | 40.2 | 45.7 | 61.9 | 185.8 |
| grid_5x5 | 30% | 143.9 | 93.4 | 105.5 | 37.9 |
| grid_5x5 | 100% | 41.1 | 42.9 | 64.5 | 37.9 |
| rect_7x4 | 30% | 34.7 | 44.4 | 44.1 | 26.2 |
| rect_7x4 | 100% | 24.9 | 28.5 | 31.7 | 26.2 |

**`fuzzy_gp` minus `maxpressure`.** Lower delay with support in 12 of 16 cells, higher with support in 3.

| Cell | Difference (s), 95% BCa | Holm p | Verdict |
| :--- | :--- | :--- | :--- |
| Amsterdam, 30% | `-5.4 [-6.5, -4.3]` | 0.0008 | supported |
| Amsterdam, 100% | `-5.1 [-6.7, -3.9]` | 0.0008 | supported |
| Barcelona, 30% | `-9.3 [-33.0, +8.2]` | 0.3952 | inconclusive |
| Barcelona, 100% | `-7.2 [-8.0, -6.3]` | 0.0008 | supported |
| Manhattan, 30% | `-63.4 [-74.4, -53.8]` | 0.0008 | supported |
| Manhattan, 100% | `-7.2 [-8.8, -5.7]` | 0.0008 | supported |
| Yazd, 30% | `-849.3 [-878.0, -813.4]` | 0.0008 | supported |
| Yazd, 100% | `-63.0 [-72.4, -53.5]` | 0.0008 | supported |
| bottleneck_hub, 30% | `+1.3 [+0.3, +2.3]` | 0.0469 | harmful |
| bottleneck_hub, 100% | `-5.8 [-7.5, -4.2]` | 0.0008 | supported |
| diagonal_grid, 30% | `+45.5 [+41.4, +49.5]` | 0.0008 | harmful |
| diagonal_grid, 100% | `-5.5 [-6.5, -4.6]` | 0.0008 | supported |
| grid_5x5, 30% | `+50.4 [+47.1, +53.9]` | 0.0008 | harmful |
| grid_5x5, 100% | `-1.7 [-2.9, -0.6]` | 0.0258 | supported |
| rect_7x4, 30% | `-9.7 [-11.1, -7.9]` | 0.0008 | supported |
| rect_7x4, 100% | `-3.6 [-4.3, -2.9]` | 0.0008 | supported |

**`fuzzy_gp` minus `fuzzy_sugeno`.** Lower delay with support in 11 of 16 cells, higher with support in 5.

| Cell | Difference (s), 95% BCa | Holm p | Verdict |
| :--- | :--- | :--- | :--- |
| Amsterdam, 30% | `-48.2 [-51.8, -44.2]` | 0.0008 | supported |
| Amsterdam, 100% | `-47.8 [-51.4, -44.8]` | 0.0008 | supported |
| Barcelona, 30% | `+63.9 [+52.2, +71.2]` | 0.0008 | harmful |
| Barcelona, 100% | `-18.2 [-20.9, -15.9]` | 0.0008 | supported |
| Manhattan, 30% | `+6.4 [+4.0, +8.7]` | 0.0008 | harmful |
| Manhattan, 100% | `-8.2 [-10.2, -6.7]` | 0.0008 | supported |
| Yazd, 30% | `+36.9 [+26.3, +48.6]` | 0.0008 | harmful |
| Yazd, 100% | `-63.3 [-72.7, -54.2]` | 0.0008 | supported |
| bottleneck_hub, 30% | `-28.6 [-31.8, -26.2]` | 0.0008 | supported |
| bottleneck_hub, 100% | `-27.4 [-31.9, -24.1]` | 0.0008 | supported |
| diagonal_grid, 30% | `+41.8 [+38.1, +45.4]` | 0.0008 | harmful |
| diagonal_grid, 100% | `-21.8 [-23.3, -20.4]` | 0.0008 | supported |
| grid_5x5, 30% | `+38.4 [+34.8, +42.0]` | 0.0008 | harmful |
| grid_5x5, 100% | `-23.4 [-26.2, -20.9]` | 0.0008 | supported |
| rect_7x4, 30% | `-9.4 [-10.4, -8.2]` | 0.0008 | supported |
| rect_7x4, 100% | `-6.8 [-8.0, -5.9]` | 0.0008 | supported |

**`fuzzy_gp` minus `actuated`, full cameras.** Lower delay with support in 3 of 8 cells, higher with support in 3.

| Cell | Difference (s), 95% BCa | Holm p | Verdict |
| :--- | :--- | :--- | :--- |
| Amsterdam, 100% | `-6.7 [-8.4, -5.1]` | 0.0004 | supported |
| Barcelona, 100% | `-1.3 [-2.7, -0.0]` | 0.0605 | non-inferior |
| Manhattan, 100% | `+4.6 [+3.3, +6.2]` | 0.0004 | harmful |
| Yazd, 100% | `+19.7 [+10.5, +26.6]` | 0.0006 | harmful |
| bottleneck_hub, 100% | `-14.1 [-17.1, -12.5]` | 0.0004 | supported |
| diagonal_grid, 100% | `-145.6 [-151.1, -140.6]` | 0.0004 | supported |
| grid_5x5, 100% | `+3.2 [+2.2, +4.3]` | 0.0004 | harmful |
| rect_7x4, 100% | `-1.2 [-2.5, -0.3]` | 0.0556 | non-inferior |

**Effect of the exit-queue term (`fuzzy_gp` minus the same rule without it).** Lower delay with support in 0 of 16 cells, higher with support in 0.

| Cell | Difference (s), 95% BCa | Holm p | Verdict |
| :--- | :--- | :--- | :--- |
| Amsterdam, 30% | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| Amsterdam, 100% | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| Barcelona, 30% | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| Barcelona, 100% | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| Manhattan, 30% | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| Manhattan, 100% | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| Yazd, 30% | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| Yazd, 100% | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| bottleneck_hub, 30% | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| bottleneck_hub, 100% | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| diagonal_grid, 30% | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| diagonal_grid, 100% | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| grid_5x5, 30% | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| grid_5x5, 100% | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| rect_7x4, 30% | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |
| rect_7x4, 100% | `+0.0 [+0.0, +0.0]` | 1.0000 | non-inferior |

## 4. Claims and evidence

District rows use the tuned settings on 24 test seeds, pooled over four cities. Intervals are BCa bootstrap with Holm correction inside each table. Negative favours the first arm.

| Comparison (first minus second) | Delay change (s), 95% BCa | Holm p | Reading |
| :--- | :--- | :--- | :--- |
| 30% cameras: fuzzy_sugeno minus maxpressure | `-243.6 [-326.1, -176.2]` | 0.0006 | lower delay |
| 30% cameras: fuzzy_down minus fuzzy_sugeno | `-10.5 [-17.6, -5.0]` | 0.0026 | lower delay |
| 30% cameras: va_g minus fuzzy_sugeno | `+67.6 [+56.7, +80.2]` | 0.0006 | **higher delay** |
| 30% cameras: fuzzy_sugeno minus fixed timing | `-16.5 [-25.9, -6.7]` | 0.0039 | lower delay |
| 30% cameras: fuzzy_sugeno minus actuated | `+132.2 [+115.3, +150.9]` | 0.0006 | **higher delay** |
| 100% cameras: fuzzy_sugeno minus maxpressure | `+12.8 [+8.4, +17.2]` | 0.0006 | **higher delay** |
| 100% cameras: fuzzy_down minus fuzzy_sugeno | `+0.1 [-0.4, +0.7]` | 1.0000 | neutral (within margin) |
| 100% cameras: va_g minus fuzzy_sugeno | `+1.3 [-3.3, +5.4]` | 1.0000 | inconclusive |
| 100% cameras: fuzzy_sugeno minus fixed timing | `-112.2 [-120.7, -105.1]` | 0.0006 | lower delay |
| 100% cameras: fuzzy_sugeno minus actuated | `+36.6 [+30.6, +43.5]` | 0.0006 | **higher delay** |
| loops plus 30% cameras minus 30% cameras only (fuzzy_sugeno) | `-102.0 [-118.3, -86.4]` | 0.0006 | lower delay |
| loops plus 30% cameras minus actuated everywhere (fuzzy_sugeno) | `+30.2 [+23.9, +37.1]` | 0.0006 | **higher delay** |

**Per city, each controller calibrated for that city:**

| Comparison (first minus second) | Delay change (s), 95% BCa | Holm p | Reading |
| :--- | :--- | :--- | :--- |
| Amsterdam, 30% cameras: fuzzy_sugeno minus maxpressure | `+11.9 [+9.9, +13.2]` | 0.0004 | **higher delay** |
| Amsterdam, 100% cameras: fuzzy_sugeno minus maxpressure | `+13.5 [+11.5, +15.3]` | 0.0004 | **higher delay** |
| Barcelona, 30% cameras: fuzzy_sugeno minus maxpressure | `-447.4 [-471.2, -424.4]` | 0.0004 | lower delay |
| Barcelona, 100% cameras: fuzzy_sugeno minus maxpressure | `+12.8 [+11.4, +14.6]` | 0.0004 | **higher delay** |
| Manhattan, 30% cameras: fuzzy_sugeno minus maxpressure | `-78.6 [-88.2, -68.4]` | 0.0004 | lower delay |
| Manhattan, 100% cameras: fuzzy_sugeno minus maxpressure | `+6.6 [+5.0, +8.7]` | 0.0004 | **higher delay** |
| Yazd, 30% cameras: fuzzy_sugeno minus maxpressure | `-877.6 [-906.3, -846.9]` | 0.0004 | lower delay |
| Yazd, 100% cameras: fuzzy_sugeno minus maxpressure | `+3.5 [-7.0, +14.2]` | 0.5179 | inconclusive |

**Junction and perception claims:**

| Claim | Evidence | Reading |
| :--- | :--- | :--- |
| Cascade halves mean detector latency | 27.05 to 12.84-13.08 ms; p95 rises | holds, with a cost |
| Stacking beats the best detector on emergency images | +0.0003 [-0.0088, +0.0081] mAP50 | neutral |
| Trust layer lowers blackout delay | -2.01 s [-2.75, -1.30] | holds; fuzziness not needed |
| Fuzzy priority beats plain preemption (new seeds) | -5.42 s [-6.81, -3.77] | holds |
| Fuzzy priority beats non-fuzzy priority (new seeds) | +0.27 s [-0.33, +1.50] | **does not hold** |
| fuzzy_gp beats Max-Pressure, cameras everywhere | 8 of 8 networks, new seeds | holds in simulation |
| fuzzy_gp beats Max-Pressure, 30% cameras | 4 of 8 lower, 3 higher, 1 inconclusive | **does not hold in general** |
| fuzzy_gp beats actuated control | 3 lower, 3 higher, 2 within margin | **does not hold in general** |
| The exit-queue term helps fuzzy_gp | tuned weight was zero | **does not hold** |
| Four cameras replace simulator state | pooled +0.06 s [-0.24, +0.37] | holds within 2 s in clear, fog, night and heavy rain (simulator) |

## 5. Limitations

- Everything is simulation or image data. No field test.
- One CARLA junction with straight-only traffic, no pedestrians and no protected turns.
- Demand is synthetic and each city is a small district.
- `actuated` senses every approach, bypasses the safety shell, and its gap setting had no effect under the simulation library used, so it is effectively untuned.
- SUMO removes long jams (teleports), which understates delay in the worst cells.
- `fuzzy_gp` was designed after seeing results on these networks, and with 30% cameras it is slower than the plain fuzzy rule in several of them.
- The full four-layer stack has not been run at district scale.
- One image group holds 67.2% of the emergency holdout.

## 6. Future work

1. Run the whole layered stack at district scale, so that the architecture claim is tested as one system.
2. Test on measured demand counts and on networks never looked at during design.
3. Add pedestrians, protected turns and a yellow and all-red sensitivity test.
4. Give `actuated` a working, tuned detector setup.
5. Validate detection on night and rain footage from real cameras.

## 7. Run it

```bash
pip install -r requirements.txt
python tests/test_final.py
(cd phase3_sumo_corridor && pip install -e . && python -m pytest)
```

Datasets, weights and simulators are not included.

## 8. Full record

### Development log: what was added, why, and what happened

Each entry gives the reason for the step, what was done, and the result, including the results that went against the idea.

#### Perception

**1. Leakage audit.** *Why:* traffic images repeat, so a random split can test on near-copies of training images. *What:* grouping by difference hash and sequence key before splitting. *Result:* one group holds 67.2% of the emergency holdout, so holdout scores carry that limit.

**2. Light-to-heavy cascade.** *Why:* RT-DETR-l is accurate but takes `27.05 ms`. *What:* escalate only uncertain frames. *Result:* mean `12.84-13.08 ms`; `p95` got worse (`33.70-34.22 ms` against `28.56 ms`).

**3. Stacking three detectors.** *Why:* to recover missed emergency vehicles. *Result:* helped on a COCO subset (`+0.0197`), not on emergency images (`+0.0003`, interval crosses zero). It was not adopted for control.

**4. CARLA fine-tuning.** *Why:* real-image weights do not match simulator frames. *Result:* mAP50 `0.940` on the simulator validation split.

#### One junction (CARLA)

**5. Queue pressure first.** *Why:* the simplest adaptive rule. *Result:* `7.01 s`, behind Webster fixed timing at `6.75 s`. Subtracting the exit queue also made delay worse at an isolated junction.

**6. Arrival-time actuation (`va_g`).** *Why:* stopped-vehicle counts cut off moving platoons. *Result:* `5.07 s` steady and `10.67 s` varying demand, ahead of stop-bar actuation.

**7. Gap-out sweep.** *Why:* the 3 s value could have been luck. *Result:* 5 s is worse (`+1.03 s`); 2 to 4 s are not separable.

**8. Safety shell.** *Why:* a controller can crash or answer late. *Result:* no unsafe transitions under injected faults.

**9. Sensor trust layer.** *Why:* cameras go quiet. *Result:* `-2.01 s` under blackout; a plain threshold did as well as fuzzy logic.

**10. Ambulance priority.** *Why:* emergency vehicles need green without stalling others. *Result:* all crossed; better than plain preemption, no gain over non-fuzzy priority.

**11. Four cameras instead of simulator state.** *Why:* results on perfect positions do not show that cameras can drive the signal. *Result:* `+0.93 s` over 16 runs.

**12. More seeds (E19).** *Why:* 4 seeds per cell is too few. *Result:* gap within the 2 s margin in all four cells; `-5.42 s` against plain preemption; `+0.27 s` against non-fuzzy priority.

#### A district (SUMO)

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

**18. fuzzy_gp (1,728 test runs).** *Why:* the Sugeno rule keeps a preset green and lost to Max-Pressure with full cameras. *What:* a fuzzy switching margin, an immediate end to an empty green, and the plain rule where there is no camera. *Result:* lower delay than Max-Pressure in 12 of 16 settings and higher in 3; the exit-queue weight tuned to zero.

**17. Fair tuning, downstream-aware fuzzy, loops plus cameras.**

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

### All junction experiments

#### E17

Stage status: {"A": "done", "B": "done", "C": "done"}

**Stage A - tuning of va_g on dev seeds 7500-7507 (level busy, straight-only)**

| config | override | mean delay_ng (both scenarios) | stat | nsd | lock runs (stat / nsd) | p95_ng (stat / nsd) |
|---|---|---|---|---|---|---|
| base | {} | 11.37 | 8.90 | 13.85 | 0 / 3 | 39.2 / 50.4 |
| mg45 | {"max_green": 45.0} | 10.79 | 8.66 | 12.92 | 0 / 3 | 38.2 / 39.6 |
| mg30 | {"max_green": 30.0} | 9.12 | 6.72 | 11.52 | 1 / 0 | 28.9 / 36.9 |
| mg20 | {"max_green": 20.0} | 8.25 | 5.40 | 11.10 | 0 / 0 | 19.6 / 37.0 |
| mg30p2 | {"max_green": 30.0, "passage": 2.0} | 8.74 | 5.71 | 11.76 | 0 / 1 | 23.1 / 42.2 |

**Chosen (lowest mean delay_ng): mg20 {"max_green": 20.0}**



**Stage B - confirmation on fresh seeds 7600-7615; tuned va_g = mg20 {"max_green": 20.0}**

**stationary busy**

| arm | runs | delay_ng mean | median | p90 | p95_ng | stuck/run | lock runs | undrained | switches/h |
|---|---|---|---|---|---|---|---|---|---|
| tuned | 16 | 5.07 | 4.62 | 6.7 | 18.0 | 0.50 | 2 | 3 | 212 |
| base | 16 | 6.60 | 6.25 | 9.9 | 29.9 | 1.25 | 1 | 9 | 201 |
| act_sb | 16 | 9.53 | 9.05 | 13.9 | 44.9 | 1.88 | 3 | 8 | 172 |
| v4 | 16 | 7.01 | 6.25 | 10.7 | 21.0 | 0.75 | 2 | 7 | 261 |
| webster_avg | 16 | 6.75 | 6.32 | 8.3 | 21.1 | 0.12 | 1 | 10 | 238 |

**non-stationary demand**

| arm | runs | delay_ng mean | median | p90 | p95_ng | stuck/run | lock runs | undrained | switches/h |
|---|---|---|---|---|---|---|---|---|---|
| tuned | 16 | 10.67 | 10.84 | 13.4 | 39.8 | 1.00 | 3 | 3 | 167 |
| base | 16 | 12.21 | 12.33 | 15.0 | 41.9 | 1.12 | 6 | 4 | 105 |
| act_sb | 16 | 13.19 | 13.04 | 17.5 | 45.9 | 1.06 | 5 | 3 | 86 |
| v4 | 16 | 12.66 | 12.67 | 14.3 | 37.4 | 1.19 | 3 | 8 | 196 |
| webster_avg | 16 | 11.46 | 11.00 | 13.8 | 33.8 | 0.00 | 1 | 4 | 241 |

**Pre-declared primary contrasts (delay_ng_mean, paired; Holm over 4; X better when mean < 0 and Holm p < 0.05)**

- **tuned - webster_avg (nsd)**: mean -0.78 [-1.57, +0.11] | median -0.78 [-1.93, -0.01] | first better in 75% (n=16), p=0.0475, Holm p=0.0475 -> **supported**
- **tuned - act_sb (stat)**: mean -4.46 [-7.44, -2.22] | median -2.88 [-6.27, -1.04] | first better in 88% (n=16), p=0.0001, Holm p=0.0004 -> **supported**
- **tuned - v4 (nsd)**: mean -1.99 [-3.03, -0.93] | median -2.33 [-3.70, +0.48] | first better in 69% (n=16), p=0.0015, Holm p=0.0030 -> **supported**
- **tuned - v4 (stat)**: mean -1.93 [-2.95, -1.00] | median -1.53 [-2.69, -1.08] | first better in 81% (n=16), p=0.0006, Holm p=0.0019 -> **supported**

**Descriptive**

- tuned - base (stat): mean -1.53 [-2.62, -0.58] | median -0.61 [-2.63, +0.00] | first better in 69% (n=16)
- tuned - base (nsd): mean -1.54 [-2.51, -0.53] | median -1.82 [-2.57, -0.13] | first better in 75% (n=16)
- tuned - webster_avg (stat): mean -1.68 [-2.13, -1.16] | median -1.94 [-2.31, -1.33] | first better in 88% (n=16)
- tuned - act_sb (nsd): mean -2.52 [-3.82, -1.36] | median -1.95 [-3.83, -0.59] | first better in 94% (n=16)


**Stage C - camera lists in the control loop (va_g mg20 {"max_green": 20.0}; camera approach A0 from ByteTrack ground-plane tracks, other approaches API; straight-only)**

| level | weather | n | delay_ng API | delay_ng camera | camera - API (mean [CI] / median) | listed vehicles A0 cam / API | count MAE | stopped count equal | tracker p99 ms | lock runs API / cam |
|---|---|---|---|---|---|---|---|---|---|---|
| light | ClearNoon | 6 | 2.74 | 2.87 | +0.13 [-0.02, +0.29] / +0.03 | 1.61 / 1.76 | 0.33 | 0.80 | 161 | 0 / 0 |
| light | Fog | 6 | 2.74 | 2.90 | +0.16 [-0.05, +0.34] / +0.20 | 1.20 / 1.84 | 0.78 | 0.71 | 162 | 0 / 0 |
| busy | ClearNoon | 6 | 5.23 | 5.71 | +0.48 [-0.09, +1.06] / +0.19 | 2.66 / 2.94 | 0.49 | 0.64 | 204 | 1 / 1 |
| busy | Fog | 6 | 5.23 | 7.81 | +2.58 [+0.68, +5.99] / +1.07 | 2.03 / 3.35 | 1.45 | 0.58 | 165 | 1 / 0 |

Pooled over all cells (paired, n=24): camera - API mean +0.84 [+0.24, +1.82] | median +0.26 [+0.10, +0.72] | first better in 21% (n=24)

(descriptive; the camera sees only A0; ground-plane tracks from the simulator camera, detector fine-tuned on CARLA images)

#### E17_A

| config | override | mean delay_ng (both scenarios) | stat | nsd | lock runs (stat / nsd) | p95_ng (stat / nsd) |
|---|---|---|---|---|---|---|
| base | {} | 11.37 | 8.90 | 13.85 | 0 / 3 | 39.2 / 50.4 |
| mg45 | {"max_green": 45.0} | 10.79 | 8.66 | 12.92 | 0 / 3 | 38.2 / 39.6 |
| mg30 | {"max_green": 30.0} | 9.12 | 6.72 | 11.52 | 1 / 0 | 28.9 / 36.9 |
| mg20 | {"max_green": 20.0} | 8.25 | 5.40 | 11.10 | 0 / 0 | 19.6 / 37.0 |
| mg30p2 | {"max_green": 30.0, "passage": 2.0} | 8.74 | 5.71 | 11.76 | 0 / 1 | 23.1 / 42.2 |

**Chosen (lowest mean delay_ng): mg20 {"max_green": 20.0}**

#### E17_B

**stationary busy**

| arm | runs | delay_ng mean | median | p90 | p95_ng | stuck/run | lock runs | undrained | switches/h |
|---|---|---|---|---|---|---|---|---|---|
| tuned | 16 | 5.07 | 4.62 | 6.7 | 18.0 | 0.50 | 2 | 3 | 212 |
| base | 16 | 6.60 | 6.25 | 9.9 | 29.9 | 1.25 | 1 | 9 | 201 |
| act_sb | 16 | 9.53 | 9.05 | 13.9 | 44.9 | 1.88 | 3 | 8 | 172 |
| v4 | 16 | 7.01 | 6.25 | 10.7 | 21.0 | 0.75 | 2 | 7 | 261 |
| webster_avg | 16 | 6.75 | 6.32 | 8.3 | 21.1 | 0.12 | 1 | 10 | 238 |

**non-stationary demand**

| arm | runs | delay_ng mean | median | p90 | p95_ng | stuck/run | lock runs | undrained | switches/h |
|---|---|---|---|---|---|---|---|---|---|
| tuned | 16 | 10.67 | 10.84 | 13.4 | 39.8 | 1.00 | 3 | 3 | 167 |
| base | 16 | 12.21 | 12.33 | 15.0 | 41.9 | 1.12 | 6 | 4 | 105 |
| act_sb | 16 | 13.19 | 13.04 | 17.5 | 45.9 | 1.06 | 5 | 3 | 86 |
| v4 | 16 | 12.66 | 12.67 | 14.3 | 37.4 | 1.19 | 3 | 8 | 196 |
| webster_avg | 16 | 11.46 | 11.00 | 13.8 | 33.8 | 0.00 | 1 | 4 | 241 |

**Pre-declared primary contrasts (delay_ng_mean, paired; Holm over 4; X better when mean < 0 and Holm p < 0.05)**

- **tuned - webster_avg (nsd)**: mean -0.78 [-1.57, +0.11] | median -0.78 [-1.93, -0.01] | first better in 75% (n=16), p=0.0475, Holm p=0.0475 -> **supported**
- **tuned - act_sb (stat)**: mean -4.46 [-7.44, -2.22] | median -2.88 [-6.27, -1.04] | first better in 88% (n=16), p=0.0001, Holm p=0.0004 -> **supported**
- **tuned - v4 (nsd)**: mean -1.99 [-3.03, -0.93] | median -2.33 [-3.70, +0.48] | first better in 69% (n=16), p=0.0015, Holm p=0.0030 -> **supported**
- **tuned - v4 (stat)**: mean -1.93 [-2.95, -1.00] | median -1.53 [-2.69, -1.08] | first better in 81% (n=16), p=0.0006, Holm p=0.0019 -> **supported**

**Descriptive**

- tuned - base (stat): mean -1.53 [-2.62, -0.58] | median -0.61 [-2.63, +0.00] | first better in 69% (n=16)
- tuned - base (nsd): mean -1.54 [-2.51, -0.53] | median -1.82 [-2.57, -0.13] | first better in 75% (n=16)
- tuned - webster_avg (stat): mean -1.68 [-2.13, -1.16] | median -1.94 [-2.31, -1.33] | first better in 88% (n=16)
- tuned - act_sb (nsd): mean -2.52 [-3.82, -1.36] | median -1.95 [-3.83, -0.59] | first better in 94% (n=16)

#### E17_C

| level | weather | n | delay_ng API | delay_ng camera | camera - API (mean [CI] / median) | listed vehicles A0 cam / API | count MAE | stopped count equal | tracker p99 ms | lock runs API / cam |
|---|---|---|---|---|---|---|---|---|---|---|
| light | ClearNoon | 6 | 2.74 | 2.87 | +0.13 [-0.02, +0.29] / +0.03 | 1.61 / 1.76 | 0.33 | 0.80 | 161 | 0 / 0 |
| light | Fog | 6 | 2.74 | 2.90 | +0.16 [-0.05, +0.34] / +0.20 | 1.20 / 1.84 | 0.78 | 0.71 | 162 | 0 / 0 |
| busy | ClearNoon | 6 | 5.23 | 5.71 | +0.48 [-0.09, +1.06] / +0.19 | 2.66 / 2.94 | 0.49 | 0.64 | 204 | 1 / 1 |
| busy | Fog | 6 | 5.23 | 7.81 | +2.58 [+0.68, +5.99] / +1.07 | 2.03 / 3.35 | 1.45 | 0.58 | 165 | 1 / 0 |

Pooled over all cells (paired, n=24): camera - API mean +0.84 [+0.24, +1.82] | median +0.26 [+0.10, +0.72] | first better in 21% (n=24)

(descriptive; the camera sees only A0; ground-plane tracks from the simulator camera, detector fine-tuned on CARLA images)

#### E17_GAP

**Level light**

| passage (s) | n | delay_ng mean | median | p95_ng | lock runs | switches/h | vs 3s (mean [95% CI]) |
|---|---|---|---|---|---|---|---|
| 2.0 | 12 | 2.92 | 2.88 | 12.0 | 0 | 277 | mean +0.25 [-0.13, +0.70] | median -0.07 [-0.27, +0.57] | first better in 50% (n=12) |
| 3.0 | 12 | 2.66 | 2.52 | 11.6 | 0 | 256 | ref |
| 4.0 | 12 | 2.53 | 2.59 | 11.8 | 0 | 245 | mean -0.13 [-0.42, +0.04] | median +0.00 [-0.10, +0.05] | first better in 42% (n=12) |
| 5.0 | 12 | 2.48 | 2.40 | 11.7 | 0 | 237 | mean -0.18 [-0.48, +0.04] | median -0.05 [-0.22, +0.13] | first better in 50% (n=12) |

**Level busy**

| passage (s) | n | delay_ng mean | median | p95_ng | lock runs | switches/h | vs 3s (mean [95% CI]) |
|---|---|---|---|---|---|---|---|
| 2.0 | 12 | 5.88 | 5.45 | 24.0 | 0 | 238 | mean -0.04 [-0.98, +0.73] | median +0.32 [-0.83, +0.91] | first better in 42% (n=12) |
| 3.0 | 12 | 5.92 | 4.95 | 23.8 | 0 | 212 | ref |
| 4.0 | 12 | 6.15 | 5.40 | 24.1 | 4 | 212 | mean +0.23 [-0.59, +1.05] | median +0.14 [-0.81, +1.04] | first better in 33% (n=12) |
| 5.0 | 12 | 6.95 | 5.46 | 34.3 | 0 | 197 | mean +1.03 [+0.18, +2.02] | median +0.54 [-0.23, +1.86] | first better in 42% (n=12) |

#### E18

Status: {"T3b": {"state": "done", "at": "2026-12-23 00:10:57"}, "T1b": {"state": "done", "at": "2026-12-23 08:12:42"}, "Fb": {"state": "done", "at": "2026-12-23 10:42:11"}, "Cam4": {"state": "done", "at": "2026-12-23 15:56:24"}}

**Stage T3b - strict SafetyShell (rollback + independent L0 gate, busy, seeds 8000-8009)**

| variant | n | delay_ng mean | failovers/run | exc | dl_miss | violations (jump/short_y/short_g) |
|---|---|---|---|---|---|---|
| shell0 | 10 | 4.55 | 0.0 | 0 | 0 | 0 / 0 / 0 |
| shell2 | 10 | 4.71 | 10.7 | 56 | 51 | 0 / 0 / 0 |
| shell10 | 10 | 4.65 | 53.0 | 289 | 241 | 0 / 0 / 0 |


**Stage T1b - full-approach blackout TrustVA (min_d=0.0, busy, seeds 8100-8111)**

| arm | n | delay_ng mean | median | p95_ng | lock | trust_mean | fallback_share |
|---|---|---|---|---|---|---|---|
| va_g | 11 | 9.02 | 8.56 | 41.8 | 0 | - | - |
| va_t | 12 | 7.15 | 6.46 | 33.2 | 0 | 0.63 | 0.37 |
| va_s | 12 | 7.07 | 6.21 | 32.3 | 0 | 0.66 | 0.34 |
| act_sb | 12 | 12.33 | 11.35 | 53.2 | 1 | - | - |

- va_s - va_g: mean -2.01 [-2.75, -1.30] | median -2.22 [-2.53, -0.54] | first better in 100% (n=11)
- va_s - va_t: mean -0.08 [-0.31, +0.14] | median +0.00 [-0.30, +0.12] | first better in 42% (n=12)
- va_t - va_g: mean -1.90 [-2.50, -1.30] | median -2.12 [-2.60, -1.17] | first better in 100% (n=11)
- va_s - act_sb: mean -5.26 [-6.40, -4.28] | median -4.85 [-5.97, -3.68] | first better in 100% (n=12)


**Stage Fb - clean emergency scenarios (probe distances: {'A0': 45, 'A1': 60})**

**Fb1: Single EV (busy, seeds 8200-8209)**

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

**Fb2: Two opposing EVs (A0+A1 simultaneously, light, seeds 8250-8257)**

| arm | n | both crossed | EV sum stop | EV gap | delay_ng mean |
|---|---|---|---|---|---|
| fuzzy | 8 | 8/8 | 10.38 | 6.38 | 4.81 |
| va_g_em | 8 | 8/8 | 10.38 | 5.12 | 2.69 |
| va_g_fe | 8 | 8/8 | 10.38 | 5.12 | 2.69 |
| fva_fe | 8 | 8/8 | 10.75 | 5.50 | 2.50 |
| preempt | 8 | 8/8 | 11.88 | 6.62 | 8.01 |


**Stage Cam4 - 100% ZERO-API 4-camera ByteTrack closed-loop (device=0, A0-A3 arr/queue/wait_s from cameras)**

| level | weather | n | delay_ng API | delay_ng 4-CAM | 4-CAM - API (mean [CI]) | q_MAE | arr_MAE | stop_recall | trk_4cam p99 ms | lock API/CAM |
|---|---|---|---|---|---|---|---|---|---|---|
| light | ClearNoon | 4 | 2.41 | 2.97 | +0.56 [+0.28, +0.87] | 0.10 | 0.21 | 0.44 | 349 | 0 / 0 |
| light | Fog | 4 | 2.41 | 3.79 | +1.38 [+0.58, +2.04] | 0.16 | 0.37 | 0.26 | 341 | 0 / 0 |
| busy | ClearNoon | 4 | 6.16 | 6.42 | +0.27 [-1.53, +2.32] | 0.22 | 0.34 | 0.54 | 406 | 0 / 1 |
| busy | Fog | 4 | 6.16 | 7.65 | +1.49 [-0.74, +3.72] | 0.33 | 0.58 | 0.44 | 384 | 0 / 1 |

Pooled over all cells (n=16): 4-CAM - API mean +0.93 [+0.12, +1.72] | median +0.68 [+0.06, +1.71] | first better in 25% (n=16)

#### E18_Cam4

| level | weather | n | delay_ng API | delay_ng 4-CAM | 4-CAM - API (mean [CI]) | q_MAE | arr_MAE | stop_recall | trk_4cam p99 ms | lock API/CAM |
|---|---|---|---|---|---|---|---|---|---|---|
| light | ClearNoon | 4 | 2.41 | 2.97 | +0.56 [+0.28, +0.87] | 0.10 | 0.21 | 0.44 | 349 | 0 / 0 |
| light | Fog | 4 | 2.41 | 3.79 | +1.38 [+0.58, +2.04] | 0.16 | 0.37 | 0.26 | 341 | 0 / 0 |
| busy | ClearNoon | 4 | 6.16 | 6.42 | +0.27 [-1.53, +2.32] | 0.22 | 0.34 | 0.54 | 406 | 0 / 1 |
| busy | Fog | 4 | 6.16 | 7.65 | +1.49 [-0.74, +3.72] | 0.33 | 0.58 | 0.44 | 384 | 0 / 1 |

Pooled over all cells (n=16): 4-CAM - API mean +0.93 [+0.12, +1.72] | median +0.68 [+0.06, +1.71] | first better in 25% (n=16)

#### E18_Fb

**Fb1: Single EV (busy, seeds 8200-8209)**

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

**Fb2: Two opposing EVs (A0+A1 simultaneously, light, seeds 8250-8257)**

| arm | n | both crossed | EV sum stop | EV gap | delay_ng mean |
|---|---|---|---|---|---|
| fuzzy | 8 | 8/8 | 10.38 | 6.38 | 4.81 |
| va_g_em | 8 | 8/8 | 10.38 | 5.12 | 2.69 |
| va_g_fe | 8 | 8/8 | 10.38 | 5.12 | 2.69 |
| fva_fe | 8 | 8/8 | 10.75 | 5.50 | 2.50 |
| preempt | 8 | 8/8 | 11.88 | 6.62 | 8.01 |

#### E18_T1b

| arm | n | delay_ng mean | median | p95_ng | lock | trust_mean | fallback_share |
|---|---|---|---|---|---|---|---|
| va_g | 11 | 9.02 | 8.56 | 41.8 | 0 | - | - |
| va_t | 12 | 7.15 | 6.46 | 33.2 | 0 | 0.63 | 0.37 |
| va_s | 12 | 7.07 | 6.21 | 32.3 | 0 | 0.66 | 0.34 |
| act_sb | 12 | 12.33 | 11.35 | 53.2 | 1 | - | - |

- va_s - va_g: mean -2.01 [-2.75, -1.30] | median -2.22 [-2.53, -0.54] | first better in 100% (n=11)
- va_s - va_t: mean -0.08 [-0.31, +0.14] | median +0.00 [-0.30, +0.12] | first better in 42% (n=12)
- va_t - va_g: mean -1.90 [-2.50, -1.30] | median -2.12 [-2.60, -1.17] | first better in 100% (n=11)
- va_s - act_sb: mean -5.26 [-6.40, -4.28] | median -4.85 [-5.97, -3.68] | first better in 100% (n=12)

#### E18_T3b

| variant | n | delay_ng mean | failovers/run | exc | dl_miss | violations (jump/short_y/short_g) |
|---|---|---|---|---|---|---|
| shell0 | 10 | 4.55 | 0.0 | 0 | 0 | 0 / 0 / 0 |
| shell2 | 10 | 4.71 | 10.7 | 56 | 51 | 0 / 0 / 0 |
| shell10 | 10 | 4.65 | 53.0 | 289 | 241 | 0 / 0 / 0 |

#### E19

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

#### E20

12 seeds per cell, 2 s margin.

| Comparison (first minus second) | Delay change (s), 95% BCa | Holm p | Reading |
| :--- | :--- | :--- | :--- |
| cameras minus simulator state, light load, ClearNight | `+0.4 [-0.1, +1.0]` | 0.8125 | neutral (within margin) |
| cameras minus simulator state, light load, HardRainNoon | `+0.3 [-0.2, +0.9]` | 1.0000 | neutral (within margin) |
| cameras minus simulator state, busy load, ClearNight | `-0.3 [-1.5, +0.9]` | 1.0000 | neutral (within margin) |
| cameras minus simulator state, busy load, HardRainNoon | `-0.2 [-1.2, +1.4]` | 1.0000 | neutral (within margin) |

### District study, 10,880 runs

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

### Stress study, 8,320 runs

#### Demand sweep

Demand was raised step by step. With cameras or detectors on every signal: `actuated` stays below 5% jammed runs down to 1.5 s; `fixed` stays below 5% jammed runs down to 1.5 s; `fuzzy_sugeno` stays below 5% jammed runs down to 1.5 s; `maxpressure` first jams in more than 5% of runs at one departure every 2.5 s.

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

#### Late sensors

For `fuzzy_sugeno`, a delay of up to 5 s changes mean delay by `+1.2 [-1.7, +4.2]` s without smoothing and `-4.5 [-7.8, -1.0]` s with a smoothing weight of 0.2.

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

#### Correlated fog

At strength 1.0, `fuzzy_sugeno` under correlated fog differs from independent noise by `+0.5 [-2.0, +3.0]` s.

| Controller | Fog strength | Independent noise vs clear | Correlated fog vs clear | Correlated minus independent |
| :--- | :--- | :--- | :--- | :--- |
| fuzzy_sugeno | 0.5 | `+6.9 [+3.8, +10.0]` | `+7.1 [+4.0, +10.5]` | `+0.2 [-2.4, +3.0]` |
| fuzzy_sugeno | 1.0 | `+13.9 [+10.0, +17.9]` | `+14.3 [+10.3, +18.3]` | `+0.5 [-2.0, +3.0]` |
| maxpressure | 0.5 | `-5.1 [-8.4, -2.1]` | `-4.5 [-7.7, -1.8]` | `+0.6 [-2.1, +3.2]` |
| maxpressure | 1.0 | `-2.1 [-7.4, +2.8]` | `-3.0 [-8.1, +1.4]` | `-0.8 [-4.4, +2.4]` |

#### Phantom vehicles

With a quarter of the cameras attacked, `fuzzy_sugeno` delay changes by `+10.5 [+7.6, +13.6]` s without the check and `+8.7 [+5.8, +11.8]` s with it.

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

#### False ambulance calls

At the highest false alarm rate, going from 2 to 8 confirmations changes wrong priority time from `2987` to `1075 s` and ambulance time from `788.7` to `855.4 s`.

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

#### Priority settings



| Confidence threshold | Confirmations | Downstream block level | Ambulance time (s) | Ordinary delay (s) |
| :--- | :--- | :--- | :--- | :--- |
| 0.6 | 1.0 | 0.7 | 832.3 | 488.4 |
