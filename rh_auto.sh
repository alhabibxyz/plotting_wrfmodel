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
OUT_BASE=/scratch/riset_2/output/plot/rh_level/WRFRUC_12

mkdir -p ${STATE_DIR}

echo "========================================"
echo " RH CRON AUTO DISCOVERY $(date -u)"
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

# =========================================================
# DEFINISI RUN_ID BERDASARKAN wrfout_d03 PERTAMA
# =========================================================
FIRST_WRFOUT=$(ls -1 ${WRF_DIR}/wrfout_d03_* 2>/dev/null | sort | head -n 1)

if [ -z "$FIRST_WRFOUT" ]; then
  echo "[WAIT] wrfout_d03 belum ada → EXIT"
  exit 0
fi

# ekstrak waktu dari nama file
# contoh: wrfout_d03_2025-12-22_12:00:00
WRF_TIME=$(basename ${FIRST_WRFOUT} | sed 's/wrfout_d03_//')

YYYY=$(echo ${WRF_TIME} | cut -d'-' -f1)
MM=$(echo ${WRF_TIME} | cut -d'-' -f2)
DD=$(echo ${WRF_TIME} | cut -d'-' -f3 | cut -d'_' -f1)
HH=$(echo ${WRF_TIME} | cut -d'_' -f2 | cut -d':' -f1)

MONTH_NAME=$(date -d "${YYYY}-${MM}-01" +"%B")

export RUN_ID="${DD} ${MONTH_NAME} ${YYYY} ${HH} UTC"

export RUN_DATE=${run_date}
export RUN_CYCLE=${run_cycle}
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

echo "[INFO] Menunggu wrfout_d03 muncul ..."

while ! ls ${WRF_DIR}/wrfout_d03_* 1> /dev/null 2>&1; do
  echo "[WAIT] wrfout_d03 belum ada (waited ${WAITED}s)"
  sleep ${WAIT_INTERVAL}
  WAITED=$((WAITED + WAIT_INTERVAL))

  if [ ${WAITED} -ge ${MAX_WAIT} ]; then
    echo "[TIMEOUT] wrfout_d03 tidak muncul setelah ${MAX_WAIT}s → EXIT"
    exit 0
  fi
done

echo "[INFO] wrfout_d03 terdeteksi, lanjut plotting"

# =========================================================
# JALANKAN WATCHER (TANPA SLURM)
# =========================================================
echo "[INFO] Starting rh_level watcher (cron mode)..."
cd ${OUT_BASE}

#python -u rain_hourly.py
python -u RH_level.py

echo "[DONE] rh_level cron finished"

