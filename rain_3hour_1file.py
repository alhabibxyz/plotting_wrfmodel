# -*- coding: utf-8 -*-
"""
Realtime Plot Curah Hujan Akumulasi 3 Jam WRF
Plot berjalan mengikuti WRF yang sedang running
"""
import yaml
from ftplib import FTP

import os
import glob
import time as pytime
import numpy as np
import matplotlib.pyplot as plt
import xarray as xr
import pandas as pd
import matplotlib.image as mpimg
import matplotlib.patches as mpatches

from matplotlib.ticker import MultipleLocator
from matplotlib.colors import ListedColormap, BoundaryNorm, LightSource
from matplotlib.ticker import FuncFormatter
import cartopy.crs as ccrs
import cartopy.feature as cfeature
import cartopy.io.shapereader as shpreader
from cartopy.feature import ShapelyFeature
from cartopy.mpl.ticker import LongitudeFormatter, LatitudeFormatter

# =========================================================
# KONFIGURASI OTOMATIS (ENV)
# RUN_ID diambil dari wrfout PERTAMA (initial time)
# =========================================================
WRF_DIRECTORY = os.environ.get(
    "WRF_DIR", "/home/riset_2/WRF/run12_WRFRUC"
)

wrf_files_init = sorted(
    glob.glob(os.path.join(WRF_DIRECTORY, "wrfout_d03_*"))
)

if not wrf_files_init:
    raise RuntimeError("Tidak ditemukan file wrfout_d03_*")

# FILE PERTAMA = INITIAL TIME
wrf_init = wrf_files_init[0]
fname_init = os.path.basename(wrf_init)
time_str_init = fname_init.replace("wrfout_d03_", "")

dt_init = pd.to_datetime(time_str_init, format="%Y-%m-%d_%H:%M:%S")

# RUN_ID FINAL
RUN_ID = dt_init.strftime("%d %B %Y %H UTC")
RUN_ID_FMT = RUN_ID   # langsung siap pakai

OUT_BASE = os.environ.get(
    "OUT_BASE", "/scratch/riset_2/output/plot/rain_hourly/WRFRUC_12"
)



# =========================================================
# OUTPUT DIR
# =========================================================
save_dir = os.path.join(OUT_BASE, RUN_ID)
os.makedirs(save_dir, exist_ok=True)

CHECK_INTERVAL = 900
STATE_FILE = os.path.join(save_dir, "LAST_TS.txt")

START_TS = 12
ACC_STEP = 3

# =========================================================
# Naming web mas Efan
# =========================================================
MODEL_NAME = "WRFRUC"
DOMAIN_NAME = "TMCBARAT"
PARAM_NAME  = "RR03"
LEVEL_NAME  = "SFC"

# Initial time format YYYYMMDDHHMM
INITIAL_TIME_STR = dt_init.strftime("%Y%m%d%H%M")

print("[INFO] Rainfall 3-hour accumulation plot watcher started")
print(f"[INFO] RUN_ID (initial wrfout) = {RUN_ID}")

# =========================================================
# FORMAT RUN_ID
# =========================================================
def format_run_id(run_id):
    try:
        dt = pd.to_datetime(run_id, format="%Y%m%d%H")
        return dt.strftime("%d %B %Y %H UTC")
    except Exception:
        return run_id

RUN_ID_FMT = format_run_id(RUN_ID)

# =========================================================
# LOAD LAST PLOTTED TIMESTEP
# =========================================================
if os.path.exists(STATE_FILE):
    with open(STATE_FILE) as f:
        last_plotted = int(f.read().strip())
else:
    last_plotted = START_TS - ACC_STEP

# =========================================================
# COLORMAP HUJAN
# =========================================================
# lev = [0, 0.1, 0.5, 1, 3, 5, 7, 10, 14, 17, 20, 50, 1000]

# colors = [
#     '#e8e8e7',# 0–0.1
#     '#bcf1bc',  # 0–0.1
#     '#87f386',  # 0.1–0.5
#     '#67f321',  # 0.5–1
#     '#a3ed1a',  # 1–3
#     '#f1f11f',  # 3–5
#     '#eed115',  # 5–7
#     '#eaa81b',  # 7–10
#     '#ec8d1c',  # 10–14
#     '#e9651e',  # 14–17
#     '#ed241d',  # 17–20
#     '#e618b4',  # 20–50
#     '#e719b5'   # >50 (EXTREME)
# ]

# cmap = ListedColormap(colors)
# norm = BoundaryNorm(lev, cmap.N)
# =========================================================
# COLORMAP HUJAN (UPDATED)
# =========================================================

lev = [
    0.1, 0.5, 1, 3, 5, 8, 10, 12, 14, 16, 18, 20,
    25, 30, 35, 40, 45, 50, 60, 70, 80, 90, 100, 150, 1000
]

colors = [
    '#ddddff',  # 0.1–0.2
    '#bcbcff',  # 0.2–0.5
    '#9494fe',  # 0.5–1
    '#6060eb',  # 1–3
    '#4040be',  # 3–5
    '#21367c',  # 5–8
    '#008200',  # 8–10
    '#00b100',  # 10–12
    '#00db00',  # 12–14
    '#64f600',  # 14–16
    '#fff600',  # 16–18
    '#ffdc00',  # 18–20
    '#ffc200',  # 20–25
    '#ffaa00',  # 25–30
    '#ff9000',  # 30–35
    '#ff7600',  # 35–40
    '#f76200',  # 40–45
    '#ea4e00',  # 45–50
    '#de3c00',  # 50–60
    '#d02900',  # 60–70
    '#c31500',  # 70–80
    '#9d0300',  # 80–90
    '#5f0000',  # 90–100
    '#280000'   # 100–150
]

cmap = ListedColormap(colors)
#norm = BoundaryNorm(lev, len(colors))
norm = BoundaryNorm(lev, cmap.N)
# =========================================================
# STOP CONDITIONS (TAMBAHAN SAJA)
# =========================================================
MAX_TIMESTEP = 36              # contoh: wrfout terakhir
NO_NEW_FILE_TIMEOUT = 7200     # 2 jam (detik)
last_new_file_time = pytime.time()


# =========================================================
# LOOP (MODIFIED: 1 wrfout = 1 timestep)
# =========================================================
while True:
    try:
        wrf_files = sorted(
            glob.glob(os.path.join(WRF_DIRECTORY, "wrfout_d03_*"))
        )
        
        # ===============================
        # RESET TIMER JIKA ADA FILE BARU
        # ===============================
        if len(wrf_files) > (last_plotted + 1):
            last_new_file_time = pytime.time()
        
        # ===============================
        # STOP JIKA WRF SUDAH SELESAI
        # ===============================
        if last_plotted >= MAX_TIMESTEP:
            print("[STOP] Semua timestep wrfout_d03 sudah diplot")
            break
        
        # ===============================
        # STOP JIKA TIDAK ADA FILE BARU
        # ===============================
        if pytime.time() - last_new_file_time > NO_NEW_FILE_TIMEOUT:
            print("[STOP] Tidak ada wrfout_d03 baru selama 2 jam")
            break


        # Minimal harus ada data sampai timestep ke-12
        if len(wrf_files) <= START_TS:
            pytime.sleep(CHECK_INTERVAL)
            continue

        # Loop mulai dari wrfout ke-12
        for i in range(max(last_plotted + ACC_STEP, START_TS), len(wrf_files), ACC_STEP):

            wrf_now = wrf_files[i]
            wrf_prev = wrf_files[i - ACC_STEP]

            # --- Buka file sekarang & sebelumnya ---
            ds_now = xr.open_dataset(wrf_now)
            ds_prev = xr.open_dataset(wrf_prev)

            # --- Total Rain ---
            rain_now = (
                ds_now["RAINC"] +
                ds_now["RAINNC"] +
                ds_now["RAINSH"]
            ).values.squeeze()

            rain_prev = (
                ds_prev["RAINC"] +
                ds_prev["RAINNC"] +
                ds_prev["RAINSH"]
            ).values.squeeze()

            # --- Akumulasi 3 jam ---
            rain_3h = np.clip(rain_now - rain_prev, 0, None)

            # --- Koordinat & terrain (ambil dari file sekarang) ---
            lat2d = ds_now["XLAT"].isel(Time=0).values
            lon2d = ds_now["XLONG"].isel(Time=0).values
            terrain2d = ds_now["HGT"].isel(Time=0).values

            # --- Waktu dari nama file ---
            fname = os.path.basename(wrf_now)
            time_str = fname.replace("wrfout_d03_", "")
            waktu2 = pd.to_datetime(time_str, format="%Y-%m-%d_%H:%M:%S")

            fig = plt.figure(figsize=(12, 10), dpi=300)
            ax = plt.axes(projection=ccrs.PlateCarree())
            ax.set_extent([106.25, 107.3, -6.95, -5.75])
            
            # ax.add_feature(cfeature.LAND, facecolor="lightgray")
            # ax.add_feature(cfeature.OCEAN, facecolor="azure", zorder=2)
            # ax.add_feature(cfeature.LAKES, facecolor="azure", zorder=2)
            # Path shapefile
            shapefile_path = "/home/riset_2/shp/provinsi/dissolved_provinsi"

            # Baca shapefile
            reader = shpreader.Reader(shapefile_path + ".shp")
            shp_feature = ShapelyFeature(reader.geometries(),
                          ccrs.PlateCarree(),
                          edgecolor="black",   # warna garis tepi
                          facecolor="none",    # transparan isi
                          linewidth=0.9,
                          linestyle="-")      # bisa solid / putus2

            # Tambahkan ke plot
            ax.add_feature(shp_feature, zorder=6)
            
            
            # Path shapefile
            shapefile_path = "/home/riset_2/shp/kabupaten/dissolved_kabupaten"

            # Baca shapefile
            reader = shpreader.Reader(shapefile_path + ".shp")
            shp_feature = ShapelyFeature(reader.geometries(),
                          ccrs.PlateCarree(),
                          edgecolor="black",   # warna garis tepi
                          facecolor="none",    # transparan isi
                          linewidth=0.4,
                          linestyle="-")      # bisa solid / putus2

            # Tambahkan ke plot
            ax.add_feature(shp_feature, zorder=6)


            shapefile_kecamatan = "/home/riset_2/shp/kecamatan/Kecamatan_Indo"
            shp_kecamatan = shpreader.Reader(shapefile_kecamatan + ".shp")
            shp_feature = ShapelyFeature(shp_kecamatan.geometries(),
                          ccrs.PlateCarree(),
                          edgecolor="black",   # warna garis tepi
                          facecolor="none",    # transparan isi
                          linewidth=0.1,
                          linestyle="-")      # bisa solid / putus2

            # Tambahkan ke plot
            ax.add_feature(shp_feature, zorder=7)


            mesh = ax.contourf(
                lon2d, lat2d, rain_3h,
                levels=lev, cmap=cmap, norm=norm,
                transform=ccrs.PlateCarree()
            )

            # Gridlines
            gl = ax.gridlines(
                    draw_labels=True, linestyle="--",
                    linewidth=1, color="gray", alpha=0.7
            )
            gl.top_labels = False
            gl.right_labels = False
            gl.xformatter = LongitudeFormatter(degree_symbol="°")
            gl.yformatter = LatitudeFormatter(degree_symbol="°")
            gl.xlocator = MultipleLocator(0.3)
            gl.ylocator = MultipleLocator(0.25)
            gl.xlabel_style = {'size': 13}
            gl.ylabel_style = {'size': 13}

            # cbar = plt.colorbar(
            #                     mesh,
            #                     ax=ax,
            #                     pad=0.02,
            #                     shrink=1,      # pendek
            #                     fraction=0.027,   # ramping
            #                     ticks=lev[:-1]  # hilangkan 1000 di label
            #                 )
            def cbar_formatter(x, pos):
                if float(x).is_integer():
                    return f"{int(x)}"
                else:
                    return f"{x:.1f}"

            #cbar = plt.colorbar(
            #    mesh,
            #    ax=ax,
            #    pad=0.02,
            #    shrink=1,
            #    fraction=0.027,
            #ticks=lev
            #)
            cbar = plt.colorbar(
                mesh,
                ax=ax,
                pad=0.02,
                shrink=0.75,      # hampir full height
                aspect=30,        # makin kecil → makin panjang
                ticks=lev[:-1]
            )

            cbar.ax.yaxis.set_major_formatter(FuncFormatter(cbar_formatter))
            # ================== TEXT ==================
            plt.text(0.07, 1.055, f"Prediksi Curah Hujan Per 3 Jam",
                    transform=ax.transAxes,
                    fontsize=12, fontweight="bold")
            
            plt.text(0.07, 1.02, f"Wilayah Jabodetabek",
                    transform=ax.transAxes,
                    fontsize=8, fontweight="bold")

            plt.text(1.0, 1.055, f"Berlaku: {waktu2:%d-%m-%Y %H:%M} UTC",
                    ha="right", transform=ax.transAxes,
                    fontsize=10, fontweight="bold")

            plt.text(1.0, 1.02, f"Data Initial: {RUN_ID_FMT}",
                     ha="right", transform=ax.transAxes,
                     fontsize=8, fontweight="bold")

            # ================== LOGO ==================
            def resize_image(img, scale):
                h, w = img.shape[:2]
                new_h = int(h * scale)
                new_w = int(w * scale)
            
                y_idx = (np.linspace(0, h - 1, new_h)).astype(int)
                x_idx = (np.linspace(0, w - 1, new_w)).astype(int)
            
                return img[np.ix_(y_idx, x_idx)]
            
            # ================== LOGO ==================
            logo_bmkg = mpimg.imread("/home/riset_2/shp/Logo-BMKG.png")
            logo_wrfda = mpimg.imread("/home/riset_2/shp/Logo-WRFRUC.png")
            
            logo_bmkg_small = resize_image(logo_bmkg, 0.125)
            logo_wrfda_small = resize_image(logo_wrfda, 0.25)
            offset_down = 295
            offset_down_wrfda = 305

            fig.figimage(
                logo_bmkg_small,
                xo=210,
                yo=fig.bbox.ymax - logo_bmkg_small.shape[0] - 20 - offset_down,
                zorder=50
            )
            
            fig.figimage(
                logo_wrfda_small,
                xo=2290,
                yo=fig.bbox.ymax - logo_wrfda_small.shape[0] - 20 - offset_down_wrfda,
                zorder=50
            )


            fig.text(0.2, 0.06, "Model: WRFRUC 0.333 KM (Pilot Project)",
                         fontsize=10)
    
            fig.text(0.55, 0.06, "Sumber: Direktorat Meteorologi Publik",
                         fontsize=10)

            # ================== LEGENDA ==================
            # legend_items = [
            #     mpatches.Patch(color=colors[0], label="Berawan / Tidak Hujan"),
            #     mpatches.Patch(color=colors[4], label="Hujan Ringan (0.1–5 mm/jam)"),
            #     mpatches.Patch(color=colors[6], label="Hujan Sedang (5–10 mm/jam)"),
            #     mpatches.Patch(color=colors[9], label="Hujan Lebat (10–20 mm/jam)"),
            #     mpatches.Patch(color=colors[10], label="Hujan Sangat Lebat (20–50 mm/jam)"),
            #     mpatches.Patch(color=colors[11], label="Hujan Ekstrem (>50 mm/jam)")
            # ]
            
            # leg = ax.legend(handles=legend_items, title="LEGENDA",
            #           loc="lower left", frameon=True,
            #           fontsize=8, title_fontsize=11)
            
            # leg.set_zorder(50)                 # legend di atas semua plot
            # leg.get_frame().set_zorder(49)     # frame ikut naik

            # leg.get_frame().set_facecolor("white")  # abu-abu pekat
            # leg.get_frame().set_alpha(0.8)            # hampir solid
            
            # =========================================================
            # SAVE FILE 1 (FORMAT LAMA - DIPERTAHANKAN)
            # =========================================================
            save_path1 = os.path.join(
                save_dir,
                f"rr03_Jakarta_wrfda_{waktu2:%Y%m%d%H%M%S}.png"
            )
            
            plt.savefig(save_path1, bbox_inches="tight")
            print(f"[SAVED] {save_path1}")
            
            # =========================================================
            # SAVE FILE 2 (FORMAT OPERASIONAL BARU)
            # =========================================================
            
            valid_time_str = waktu2.strftime("%Y%m%d%H%M")
            
            save_filename2 = (
                f"{MODEL_NAME}."
                f"{DOMAIN_NAME}."
                f"{PARAM_NAME}."
                f"{LEVEL_NAME}."
                f"{INITIAL_TIME_STR}."
                f"{i}.png"
            )
            
            save_path2 = os.path.join(save_dir, save_filename2)
            
            plt.savefig(save_path2, bbox_inches="tight")
            print(f"[SAVED] {save_path2}")
            
            plt.close()

            last_plotted = 1
            with open(STATE_FILE, "w") as f:
                f.write(str(last_plotted))

            ds_now.close()
            ds_prev.close()

        pytime.sleep(CHECK_INTERVAL)

    except Exception as e:
        print("[ERROR]", e)
        pytime.sleep(CHECK_INTERVAL)
