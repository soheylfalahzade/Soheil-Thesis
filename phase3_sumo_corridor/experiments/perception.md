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

