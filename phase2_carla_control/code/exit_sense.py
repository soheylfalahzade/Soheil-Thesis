"""Exit-link sensing for a 4-arm junction from the junction spec (no CARLA import; pure geometry, testable offline).
For each approach a (heading theta, stop-line midpoint m_a, junction centre c) the STRAIGHT-THROUGH exit corridor is the stretch of road beyond the junction in the heading of a:
  s = (p - c) . f   with f = (cos theta, sin theta);  l = (p - c) . n  with n = (-sin theta, cos theta)
  corridor: d0 <= s <= d0 + length  and  |l - l_a| <= half_w  and  |heading - theta| <= 45 deg,  where d0 = -(m_a - c) . f  (distance from the centre to the far stop line) and l_a = (m_a - c) . n.
Vehicles of ANY movement that sit in that corridor count (turning vehicles from other approaches use the same arm). Only the straight-through exit of each approach is measured: left/right
exits are not sensed (documented limitation). 'slow' = speed below `slow` m/s (a spill-back indicator); 'all' = every vehicle in the corridor."""
import math
from typing import Dict, Iterable, Tuple


def _wrap(d: float) -> float:
    return (d + 180.0) % 360.0 - 180.0


def corridors(spec: dict, cx: float, cy: float) -> Dict[str, Tuple[float, float, float, float, float]]:
    out = {}
    for a, info in spec["approaches"].items():
        th = math.radians(info["yaw"]); f = (math.cos(th), math.sin(th)); n = (-math.sin(th), math.cos(th))
        pts = info["stop_xy"]; mx = sum(p[0] for p in pts) / len(pts); my = sum(p[1] for p in pts) / len(pts)
        d0 = -((mx - cx) * f[0] + (my - cy) * f[1]); la = (mx - cx) * n[0] + (my - cy) * n[1]
        out[a] = (info["yaw"], d0, la, f[0], f[1])
    return out


def exit_counts(spec: dict, cx: float, cy: float, vehicles: Iterable[Tuple[float, float, float, float]],
                length: float = 40.0, half_w: float = 5.0, slow: float = 3.0, head_tol: float = 45.0) -> Dict[str, Tuple[int, int]]:
    """vehicles: iterable of (x, y, yaw_deg, speed_mps). Returns {approach: (n_slow, n_all)} for the straight-through exit corridor of each approach."""
    cor = corridors(spec, cx, cy)
    res = {a: [0, 0] for a in cor}
    for x, y, yaw, v in vehicles:
        dx, dy = x - cx, y - cy
        for a, (th, d0, la, fx, fy) in cor.items():
            s = dx * fx + dy * fy
            if s < d0 or s > d0 + length:
                continue
            l = -dx * fy + dy * fx
            if abs(l - la) > half_w or abs(_wrap(yaw - th)) > head_tol:
                continue
            res[a][1] += 1
            if v < slow:
                res[a][0] += 1
    return {a: (c[0], c[1]) for a, c in res.items()}
