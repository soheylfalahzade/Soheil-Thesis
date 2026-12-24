import os, shutil

def patch_once(path, old, new, label):
    txt = open(path, encoding="utf-8").read()
    if new in txt:
        print(f"ALREADY PATCHED: {path} [{label}]")
        return
    c = txt.count(old)
    assert c == 1, f"{path} [{label}]: expected 1 anchor match, got {c}"
    open(path, "w", encoding="utf-8", newline="\n").write(txt.replace(old, new, 1))
    print(f"PATCHED: {path} [{label}]")

for fn in ("perception_noise.py", "carla_adapter.py"):
    bak = fn + ".bak_pre_v5"
    if not os.path.exists(bak):
        shutil.copy2(fn, bak)

patch_once("perception_noise.py", "from typing import Dict, Iterable, List, Tuple",
           "from typing import Dict, Iterable, List, Optional, Tuple", "import Optional")
patch_once("perception_noise.py", "    conf: float\n    is_fake: bool = False",
           "    conf: float\n    is_fake: bool = False\n    dist_m: Optional[float] = None\n    speed: Optional[float] = None", "Observation fields")

patch_once("carla_adapter.py",
           '        for o in seen:\n            per.setdefault(o.lane, []).append((o, gt.get(o.vid, dict(dist_m=30.0, speed=5.0))))',
           '        for o in seen:\n            _inf = dict(dist_m=o.dist_m, speed=o.speed) if (o.dist_m is not None and o.speed is not None) else gt.get(o.vid, dict(dist_m=30.0, speed=5.0))\n            per.setdefault(o.lane, []).append((o, _inf))',
           "read_obs est dist/speed")
patch_once("carla_adapter.py",
           '                    if o.vid in gt:\n                        wait = max(wait, t - self.wait_since.setdefault(o.vid, t))',
           '                    if o.vid in gt or (o.dist_m is not None and not o.is_fake):\n                        wait = max(wait, t - self.wait_since.setdefault(o.vid, t))',
           "wait_since est tracks")

shutil.copy2("carla_runner_v4.py", "carla_runner_v5.py")
patch_once("carla_runner_v5.py",
           '    if name in ("v1_mp_ev", "v2_fuzzy_dq", "v3_fuzzy_tuned"):\n        from fuzzy_variants import make_variant_policy\n        return make_variant_policy(name, cfg)\n    raise SystemExit("unknown policy: " + name)',
           '    if name in ("v1_mp_ev", "v2_fuzzy_dq", "v3_fuzzy_tuned"):\n        from fuzzy_variants import make_variant_policy\n        return make_variant_policy(name, cfg)\n    if name in ("bmp_fixed", "fuzzy_bmp"):\n        from adaptive_controllers import make_adaptive_policy\n        return make_adaptive_policy(name, cfg)\n    raise SystemExit("unknown policy: " + name)',
           "make_policy adaptive")
patch_once("carla_runner_v5.py",
           '            from vision_bridge_trk import TrackObserver, TrkClient\n            from vision_bridge_trk2 import CountingTrackObserver',
           '            from vision_bridge_trk import TrackObserver, TrkClient\n            from vision_bridge_trk2 import CountingTrackObserver\n            from vision_bridge_est import FullVisionTrackObserver',
           "import FullVisionTrackObserver")
patch_once("carla_runner_v5.py",
           '            if args.track_port:\n                vo = (CountingTrackObserver if args.count_diag else TrackObserver)(world, carla, _cam, _qq, TrkClient(args.det_host, args.track_port), cam_matrix(1280, 720, args.fov),\n                                   1280, 720, target_lane=args.amb_approach, det_conf=args.det_conf, warmup=args.warmup,\n                                   log_path=args.det_log)',
           '            if args.track_port:\n                if args.est_queue:\n                    _wp_t = world.get_map().get_waypoint(carla.Location(_tgt["stop_xy"][0][0], _tgt["stop_xy"][0][1], 0.0), project_to_road=True, lane_type=carla.LaneType.Driving)\n                    _z_rd = float(_wp_t.transform.location.z) if _wp_t is not None else 0.0\n                    vo = FullVisionTrackObserver(world, carla, _cam, _qq, TrkClient(args.det_host, args.track_port), cam_matrix(1280, 720, args.fov), 1280, 720, target_lane=args.amb_approach, det_conf=args.det_conf, warmup=args.warmup, log_path=args.det_log, stop_xy=_tgt["stop_xy"], approach_yaw=_tgt["yaw"], z_road=_z_rd)\n                else:\n                    vo = (CountingTrackObserver if args.count_diag else TrackObserver)(world, carla, _cam, _qq, TrkClient(args.det_host, args.track_port), cam_matrix(1280, 720, args.fov), 1280, 720, target_lane=args.amb_approach, det_conf=args.det_conf, warmup=args.warmup, log_path=args.det_log)',
           "select FullVisionTrackObserver")
patch_once("carla_runner_v5.py",
           '    ap.add_argument("--count-diag", action="store_true", help="T4b: with --track-port, add counting diagnostics (cnt_*); controller path unchanged")',
           '    ap.add_argument("--count-diag", action="store_true", help="T4b: with --track-port, add counting diagnostics (cnt_*); controller path unchanged")\n    ap.add_argument("--est-queue", action="store_true", help="Use FullVisionTrackObserver to estimate A0 queue/dist/speed purely from ByteTrack")',
           "add --est-queue")