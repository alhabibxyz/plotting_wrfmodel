#!/bin/bash
#SBATCH --job-name=mdbz_thomp      # Nama job
#SBATCH --partition=DEV1                # Partition (queue) yang digunakan
#SBATCH --nodes=1                       # 1 node sudah cukup untuk Python
#SBATCH --ntasks=1                      # 1 task saja
#SBATCH --cpus-per-task=1              # Jumlah core CPU yang dipakai
#SBATCH --mem=32G                       # Alokasi memori
#SBATCH --time=06:00:00                 # Batas waktu (8 jam)
#SBATCH --output=mdbzthomp_%j.out # File untuk output
#SBATCH --error=mdbzthomp_%j.err  # File untuk error

# --------------------------
# Load module yang diperlukan
# --------------------------

source ~/miniconda3/etc/profile.d/conda.sh
conda activate wrf

# --------------------------
# Masuk ke direktori kerja
# --------------------------
cd /home/riset_2/WRF/plot/mdbz

# --------------------------
# Jalankan script Python
# --------------------------
echo "Job dimulai pada $(date)"
python -u mdbz_thomp.py
echo "Job selesai pada $(date)"
