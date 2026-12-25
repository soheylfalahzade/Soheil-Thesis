"""Idempotent patch of rcc/sim.py: drain period, departure delay, teleports, unfinished trips, FCD trace, libsumo."""
import sys
from pathlib import Path
p = Path(sys.argv[1]); t = p.read_text(encoding="utf-8")
if "drain_max_s" in t:
    sys.exit(0)
def sub(old, new, n=1):
    global t
    assert t.count(old) == n, (old, t.count(old)); t = t.replace(old, new)
sub("    net_cache_dir: str | None = None\n", "    net_cache_dir: str | None = None\n    drain_max_s: float = 0.0\n    fcd_path: str | None = None\n")
sub("    import traci\n", "    import traci\n    import traci.constants as tc\n    use_lib = os.environ.get(\"RCC_LIBSUMO\") == \"1\"\n    if use_lib:\n        import libsumo as traci\n")
sub("        label = f\"rcc_{uuid.uuid4().hex[:10]}\"\n        traci.start([", "        label = f\"rcc_{uuid.uuid4().hex[:10]}\"\n        cmd = [")
sub("            \"--tripinfo-output\", str(trip_p),\n        ], label=label)\n        conn = traci.getConnection(label)\n",
    "            \"--tripinfo-output\", str(trip_p),\n            \"--tripinfo-output.write-unfinished\", \"true\",\n        ]\n"
    "        if spec.fcd_path:\n            cmd += [\"--fcd-output\", spec.fcd_path, \"--device.fcd.period\", \"6\"]\n"
    "        if use_lib:\n            traci.start(cmd)\n            conn = traci\n        else:\n            traci.start(cmd, label=label)\n            conn = traci.getConnection(label)\n")
sub("traci.constants.TRAFFICLIGHT_TYPE_ACTUATED", "tc.TRAFFICLIGHT_TYPE_ACTUATED")
sub("        step = 0\n        while step < int(spec.duration_s):\n            conn.simulationStep()\n",
    "        step = 0\n        teleports = 0\n        while step < int(spec.duration_s) or (step < int(spec.drain_max_s) and conn.simulation.getMinExpectedNumber() > 0):\n"
    "            conn.simulationStep()\n            teleports += conn.simulation.getStartingTeleportNumber()\n")
sub("        undrained = int(conn.vehicle.getIDCount())\n", "        undrained = int(conn.simulation.getMinExpectedNumber())\n        sim_end_s = step\n")
sub("                dur = float(ti.attrib.get(\"duration\", 0.0))\n",
    "                dur = float(ti.attrib.get(\"duration\", 0.0))\n                done = float(ti.attrib.get(\"arrival\", -1.0)) >= 0.0\n"
    "                delay = loss + float(ti.attrib.get(\"departDelay\", 0.0))\n")
sub("                    ev_crossed = True\n                    continue\n                all_losses.append(loss)\n",
    "                    ev_crossed = done\n                    continue\n                delays.append(delay)\n                all_losses.append(loss)\n")
sub("        oth_losses: list[float] = []\n", "        oth_losses: list[float] = []\n        delays: list[float] = []\n")
sub("            \"undrained\": undrained,\n", "            \"undrained\": undrained,\n            \"delay_s\": float(np.mean(delays)) if delays else 0.0,\n"
    "            \"delay_p95_s\": float(np.percentile(delays, 95)) if delays else 0.0,\n            \"teleports\": teleports,\n            \"sim_end_s\": sim_end_s,\n")
sub("    finally:\n        if conn is not None:", "    finally:\n        shutil.rmtree(tmp, ignore_errors=True) if conn is None else None\n        if conn is not None:")
p.write_text(t, encoding="utf-8")
