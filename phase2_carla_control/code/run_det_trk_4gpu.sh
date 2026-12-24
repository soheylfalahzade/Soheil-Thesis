#!/bin/bash
source ~/miniconda3/etc/profile.d/conda.sh
conda activate traffic_env
cd /mnt/c/Users/Admin/Documents/phase2_bridge
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export OMP_NUM_THREADS=2
export MKL_NUM_THREADS=2
FT=$HOME/carla_ft_runs/carla_ft/weights/best.pt
DEV=${1:-0}
mkdir -p v12
i=0
for P in 5621 5622 5623 5624; do
  if [ "$DEV" = "hybrid" ]; then
    [ $i -lt 2 ] && D=0 || D=cpu
  else
    D=$DEV
  fi
  python det_server_trk.py --weights "$FT" --port $P --imgsz 960 --device "$D" --conf 0.1 > "v12/det_trk_${P}.log" 2>&1 &
  i=$((i+1))
done
wait
