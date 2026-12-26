<div align="center">

<img src="assets/banner.svg" width="100%" alt="Traffic signal control with camera perception"/>

# Can a traffic signal trust what its cameras see?

One question followed across three scales: a detector, one intersection, and a city district.

</div>

<p align="center"><img src="assets/figures/phase2/carla_cam4.gif" width="95%" alt="Signals driven by four cameras"/></p>

[The problem](#the-problem) · [Seeing](#1-seeing-the-vehicles) · [One junction](#2-one-junction) · [A district](#3-a-district) · [Stress](#4-pushing-until-it-breaks) · [What holds](#what-holds-and-what-does-not) · [Run it](#run-it)

## The problem

A signal that reacts to traffic needs to know where the vehicles are. Cameras are cheap, but they miss hidden cars, fail in fog, can be delayed or fed false data, and cover only some junctions. An ambulance adds a second demand: let it through without punishing everyone else.

The work started with a simple guess: a better detector plus a fuzzy controller should be enough. Most of what follows is about where that guess failed.

```mermaid
flowchart LR
    A["1. Detect"] --> B["2. Control one junction"] --> C["3. Control a district"] --> D["4. Break it on purpose"]
```

All results come from simulation and image datasets. Nothing has been tested on a real road.

## 1. Seeing the vehicles

**First problem: the test score could not be trusted.** Near-identical images can land in both training and test data. Images were therefore grouped by a 64-bit difference hash before splitting. One group alone makes up 67.2% of the emergency holdout, which limits what that holdout can show.

**Second problem: the accurate detector was slow.** RT-DETR-l needs `27.05 ms` per frame and YOLOv8n `5.73 ms` (`p95` `6.58 ms`). A cascade calls the heavy model only when the light one is unsure:

```math
E(x) = \mathbb{1}\left[\exists b \in B_L(x): lo \le s(b) < hi\right]
```

Mean latency fell to `12.84`, `13.07` and `13.08 ms` at the three risk levels. The price: `p95` rose from `28.56` to `34.22`, `34.18` and `33.70 ms`.

**Third problem: more models did not mean better results.** Stacking three detectors helped on a COCO subset (`+0.0197 [+0.0061, +0.0311]` mAP50) and did nothing on the emergency images (`+0.0003 [-0.0088, +0.0081]`), where one detector dominates.

For the simulator, a YOLOv8n model was fine-tuned on CARLA frames: mAP50 `0.940`, mAP50-95 `0.852`, precision `0.947`, recall `0.895`.

<p align="center"><img src="assets/figures/phase1/fig_pipeline.png" width="95%" alt="Detection pipeline"/></p>

<details><summary>Detection figures</summary>
<p align="center">
<img src="assets/figures/phase1/fig_latency_tradeoff.png" width="49%" alt="Latency trade-off"/>
<img src="assets/figures/phase1/fig_holdout_paired.png" width="49%" alt="Holdout contrasts"/>
<img src="assets/figures/phase1/fig_training_curves.png" width="49%" alt="Training curves"/>
<img src="assets/figures/phase1/fig_failure_cases.png" width="49%" alt="Failure cases"/>
<img src="assets/figures/phase1/fig_similarity.png" width="49%" alt="Hash similarity audit"/>
<img src="assets/figures/phase1/fig_gradcam.png" width="49%" alt="Grad-CAM maps"/>
</p>
</details>

## 2. One junction

**The first controllers lost.** In CARLA, queue pressure (`v4`) gave `7.01 s` mean delay and stop-bar actuated control `9.53 s` under steady demand. What helped was a change of question: not "how long is the queue" but "when will the next vehicle arrive". The `va_g` controller extends green by arrival time and reached `5.07 s` (`10.67 s` under varying demand, against `13.19 s` for stop-bar). The smallest of its planned wins, against Webster timing, is marginal (Holm p `0.0475`).

<p align="center"><img src="assets/figures/phase2/fig_p2_e17b_controllers.png" width="95%" alt="Controller comparison"/></p>

**Then each risk got its own layer.**

| Layer | Job |
| :--- | :--- |
| L0 safety shell | rolls back late or failed decisions; enforces minimum green, yellow and all-red |
| L1 `va_g` | arrival-time green extension |
| L2 `fva_fe` | priority for one or two ambulances |
| L3 `va_s` | falls back to queue pressure when a camera goes quiet |

Two findings were less flattering than hoped. The trust layer cuts blackout delay (`-2.01 s [-2.75, -1.30]`), but a plain threshold does as well as the fuzzy one. Fuzzy ambulance arbitration beats plain preemption (`-4.37 s [-7.23, -1.84]`), but in the first test it was not separable from non-fuzzy priority (`-0.42 s [-2.40, +1.32]`). A gap-out of 5 s was worse than 3 s (`+1.03 s [+0.18, +2.02]`).

**Finally, the simulator state was removed.** Four cameras with ByteTrack replaced it. In the first test (E18) the light clear cell differed by `+0.56 [+0.28, +0.87]` s, the busy fog cell by `+1.49 [-0.74, +3.72]` s, and the mean over 16 runs was `+0.93 s [+0.12, +1.72]`. Four seeds per cell was too few, so the camera and ambulance tests were repeated on fresh seeds (E19). The camera gap stayed within the 2 s margin in all four cells (pooled `+0.06 s [-0.24, +0.37]`). Fuzzy priority again beat plain preemption (`-5.42 s [-6.81, -3.77]`) and again showed no gain over non-fuzzy priority (`+0.27 s [-0.33, +1.50]`). All 120 ambulances crossed.

<details><summary>E19 contrasts</summary>

{{E19}}

</details>

<p align="center"><img src="assets/figures/phase2/carla_ev.gif" width="95%" alt="Ambulance priority run"/></p>

## 3. A district

A city cannot put a camera everywhere. The CARLA error profile was injected into SUMO on four OpenStreetMap districts, with cameras on 30% or all of the signals and a full drain period so that trips finish.

Here the fuzzy controller met its limit. It does not beat SUMO's actuated control, and against Max-Pressure the answer depends on the city and camera budget. The full counts are in the summary below. Actuated control senses every approach directly, so the comparison is not camera for camera.

<p align="center">
<img src="assets/figures/phase3/sumo_amsterdam.gif" width="80%" alt="Amsterdam under two controllers"/>
<img src="assets/figures/phase3/full_city_delay.png" width="90%" alt="Delay by city"/>
</p>

<details><summary>Full district study: tables, contrasts, ambulance, demand, estimators, safety</summary>

{{SUMO_BLOCK}}

<p align="center"><img src="assets/figures/phase3/full_forest.png" width="90%" alt="Paired contrasts"/></p>
</details>

## 4. Pushing until it breaks

Average delay says little about failure. A further `{{runs}}` runs on the four districts changed one thing at a time.

### When does flow turn into a jam?

{{F_demand}}

<p align="center"><img src="assets/figures/phase3/stress_demand.png" width="98%" alt="Delay against demand"/></p>
<p align="center"><img src="assets/figures/phase3/stress_demand.gif" width="85%" alt="Light and heavy demand"/></p>

<details><summary>Table</summary>

{{demand}}

</details>

### What if the picture is late?

Sensor readings were delayed by a random 0 to 1, 2 or 5 s. Exponential smoothing of the queue count was tested as a simple form of memory. {{F_latency}}

<details><summary>Table</summary>

{{latency}}

</details>

### Is fog worse when it covers neighbours together?

Independent noise at each camera is convenient but unrealistic. A Gaussian field with spatial and time correlation was compared with independent noise of the same strength. {{F_fog}}

<details><summary>Table</summary>

{{fog}}

</details>

### What if someone lies to the cameras?

Phantom vehicles were added to the counts of attacked cameras. The check caps a count when traffic on that road is moving fast, which needs an independent speed source. This tests the controller's input, not the image detector. {{F_inject}}

<details><summary>Table</summary>

{{inject}}

</details>

False ambulance alarms of 1 to 15 s were also injected. Asking for more confirmations is the obvious countermeasure. {{F_fake_ev}}

<details><summary>Table</summary>

{{fake_ev}}

</details>

### How much does ambulance priority cost others?

{{F_pareto}}

<p align="center"><img src="assets/figures/phase3/stress_pareto.png" width="70%" alt="Ambulance time against ordinary delay"/></p>

<details><summary>Non-dominated settings</summary>

{{pareto}}

</details>

## What holds, and what does not

| Claim | Status |
| :--- | :--- |
| Cascade halves mean detector latency | holds; `p95` is worse |
| Stacking beats the best detector on emergency images | does not hold |
| Arrival-time control beats queue pressure and actuated control at one CARLA junction | holds for straight-only traffic |
| The safety shell blocks unsafe transitions | holds in simulation |
| Fuzzy logic is needed for the trust layer | does not hold |
| Fuzzy ambulance arbitration beats non-fuzzy priority | does not hold |
| Four cameras can replace simulator state at this junction | holds within a 2 s margin (E19) |
| Fuzzy control beats actuated control in a district | does not hold |
| Fuzzy control beats Max-Pressure in a district | depends on city and camera budget |

Limits: one CARLA junction without pedestrians or protected turns; synthetic demand in compact districts; teleports in SUMO hide part of the worst jams; no field data.

Reports: [CARLA](reports/carla/REPORT_E19.md), [district study](reports/sumo/REPORT_FULL.md), [stress study](reports/sumo/REPORT_STRESS.md). Raw rows: [district](phase3_sumo_corridor/results/runs_full.csv), [stress](phase3_sumo_corridor/results/runs_stress.csv).

## Run it

```text
phase1_perception/       data audit, training, cascade, results
phase2_carla_control/    CARLA runners, controllers, offline tests
phase3_sumo_corridor/    rcc package, experiment scripts, run tables
reports/                 experiment reports
tests/                   checks on this page
```

```bash
pip install -r requirements.txt
python tests/test_readme.py
(cd phase3_sumo_corridor && pip install -e . && python -m pytest)
```

Datasets, weights and simulators are not included.
