#!/bin/bash
source ~/miniconda3/etc/profile.d/conda.sh
conda activate traffic_env
cd /mnt/c/Users/Admin/Documents/phase2_bridge
FT=$HOME/carla_ft_runs/carla_ft/weights/best.pt
test -f "$FT" || { echo "missing $FT"; exit 1; }
python det_server_trk.py --weights "$FT" --port 5611 --imgsz 960 --device 0 --conf 0.1 > v12/det_trk.log 2>&1 &
wait
