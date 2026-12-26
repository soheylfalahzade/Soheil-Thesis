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

**18. fuzzy_gp (1,728 test runs).** *Why:* the Sugeno rule keeps a preset green and lost to Max-Pressure with full cameras. *What:* a fuzzy switching margin, an immediate end to an empty green, and the plain rule where there is no camera. *Result:* lower delay than Max-Pressure in 12 of 16 settings and higher in 3; the exit-queue weight tuned to zero.
