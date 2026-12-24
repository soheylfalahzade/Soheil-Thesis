import json, hashlib, datetime, os
if os.path.exists("protocol_p2_v2_tuning.json"):
    raise SystemExit("protocol_p2_v2_tuning.json already exists - not overwriting")
P = {
 "name": "protocol_p2_v2_tuning",
 "frozen_at_local": datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
 "status": "FROZEN before the first tuning run. Tuning uses CARLA, clean regime, inflow 0.25, seeds below (DEV).",
 "tune_seeds": list(range(100, 110)),
 "budget_per_variant": {"random_search_evaluations": 24, "plus_default_point_idx0": True, "same_for_v3_and_v4": True},
 "rng_seed": 2026,
 "objective": {"minimise": "J = norm_stopped_s_per_veh + 0.1 * max_wait_s + 0.5 * amb_stopped_s (means over tune seeds)",
               "note": "weights are an arbitrary scalarisation chosen before tuning; all metrics are stored so the Pareto set can be inspected"},
 "variants": {
   "v3_fuzzy_tuned": {"defaults": {"q_scale": 1.0, "low_free": 0.25, "med_free": 0.6, "high_free": 1.0, "wait_long_free": 0.9,
                                   "switch_margin": 0.15, "min_green": 10.0, "max_green": 60.0},
                      "ranges": {"q_scale": [0.1, 1.15], "free_values_sorted_from": [[0.1, 0.5], [0.2, 0.8], [0.5, 1.0]],
                                 "wait_long_free": [0.3, 1.0], "switch_margin": [0.0, 0.3], "min_green": [6, 15], "max_green": [40, 90]}},
   "v4_mp_tuned": {"defaults": {"min_green": 10.0, "max_green": 60.0},
                   "ranges": {"min_green": [6, 20], "max_green": [30, 90]}}},
 "selection_after_tuning": "top 3 per variant by J are re-run on select seeds 130-149; one config per variant is frozen in protocol_p2_v2_params.json",
 "final_seeds_untouched": "1000-1029",
}
open("protocol_p2_v2_tuning.json", "w", encoding="utf-8", newline="\n").write(json.dumps(P, indent=1))
open("protocol_p2_v2_tuning.sha256", "w").write(hashlib.sha256(open("protocol_p2_v2_tuning.json", "rb").read()).hexdigest())
print("frozen", open("protocol_p2_v2_tuning.sha256").read())