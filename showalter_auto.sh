# =========================================================
# ENV & BASE
# =========================================================
#source ~/.bashrc
source ~/miniconda3/etc/profile.d/conda.sh
conda activate wrf

BASE=/home/riset_2/WRF/run12_WRFRUC
IFS_BASE=/scratch/cawofcst_prod/data/ecmwf3
STATE_DIR=${BASE}/.state
WRF_DIR=${BASE}
OUT_BASE=/scratch/riset_2/output/plot/showalter_index/WRFRUC_12

mkdir -p ${STATE_DIR}

echo "========================================"
echo " Showalter_Index CRON AUTO DISCOVERY $(date -u)"
echo "========================================"

run_date=""
run_cycle=""
IFS_DIR=""

# =========================================================
# AUTO DISCOVERY (SAMA DENGAN WRF)
# =========================================================
for day_offset in 0 1; do
  check_date=$(date -u -d "-${day_offset} day" +"%Y%m%d")

  for cycle in 18 12 06 00; do
    candidate_dir=${IFS_BASE}/${check_date}${cycle}/converted

    if [ -d "$candidate_dir" ]; then
      if ls ${candidate_dir}/ecmwf* 1> /dev/null 2>&1; then
        run_date=$check_date
        run_cycle=$cycle
        IFS_DIR=$candidate_dir
        break 2
      fi
    fi
  done
done

# =========================================================
# VALIDASI
# =========================================================
if [ -z "$run_cycle" ]; then
  echo "[WARN] Tidak ada RUN IFS valid → EXIT"
  exit 0
fi

export RUN_DATE=${run_date}
export RUN_CYCLE=${run_cycle}
export RUN_ID=${run_date}${run_cycle}
export IFS_DIR=${IFS_DIR}
export WRF_DIR=${WRF_DIR}
export OUT_BASE=${OUT_BASE}

echo "RUN TERPILIH : ${RUN_ID}"
echo "WRF DIR      : ${WRF_DIR}"
echo "OUT BASE     : ${OUT_BASE}"

# =========================================================
# CLEANUP OUTPUT LAMA (>7 HARI)
# =========================================================
echo "[INFO] Cleanup output plotting lebih dari 7 hari..."

if [ -d "${OUT_BASE}" ]; then
  find "${OUT_BASE}" -mindepth 1 -maxdepth 1 -type d -mtime +7 -print -exec rm -rf {} \;
else
  echo "[WARN] OUT_BASE tidak ditemukan, skip cleanup"
fi

echo "[INFO] Cleanup selesai"

# =========================================================
# TUNGGU wrfout_d02 (WAIT MODE)
# =========================================================
WAIT_INTERVAL=1800     # 30 menit
MAX_WAIT=21600        # 6 jam (optional safety)
WAITED=0

echo "[INFO] Menunggu wrfout_d02 muncul ..."

while ! ls ${WRF_DIR}/wrfout_d02_* 1> /dev/null 2>&1; do
  echo "[WAIT] wrfout_d02 belum ada (waited ${WAITED}s)"
  sleep ${WAIT_INTERVAL}
  WAITED=$((WAITED + WAIT_INTERVAL))

  if [ ${WAITED} -ge ${MAX_WAIT} ]; then
    echo "[TIMEOUT] wrfout_d02 tidak muncul setelah ${MAX_WAIT}s → EXIT"
    exit 0
  fi
done

echo "[INFO] wrfout_d02 terdeteksi, lanjut plotting"

# =========================================================
# JALANKAN WATCHER (TANPA SLURM)
# =========================================================
echo "[INFO] Starting showalter_index watcher (cron mode)..."
cd ${OUT_BASE}

#python -u rain_hourly.py
python -u showalter_index.py

echo "[DONE] showalter_index cron finished"
