source ~/miniconda3/etc/profile.d/conda.sh; conda activate traffic_env
cd /mnt/c/Users/Admin/Documents/phase2_bridge
rm -f t3c_done.txt
python run_t3c.py > t3c_log.txt 2>&1
echo finished > t3c_done.txt
