# -*- coding: utf-8 -*-
"""
Realtime Plot Curah Hujan Akumulasi 24 Jam (Daily)
Plot berjalan mengikuti WRF yang sedang running
"""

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
from matplotlib.colors import ListedColormap, BoundaryNorm

import cartopy.crs as ccrs
import cartopy.io.shapereader as shpreader
from cartopy.feature import ShapelyFeature
from cartopy.mpl.ticker import LongitudeFormatter, LatitudeFormatter

# =========================================================
# CONFIG
# =========================================================
WRF_DIRECTORY = "/home/riset_2/WRF/run12_WRFRUC"

OUT_BASE = "/scratch/riset_2/output/plot/rain_daily/WRFRUC_12"

CHECK_INTERVAL = 900
NO_NEW_FILE_TIMEOUT = 7200

# =========================================================
# DETEKSI INITIAL TIME
# =========================================================
wrf_files_init = sorted(glob.glob(os.path.join(WRF_DIRECTORY, "wrfout_d03_*")))
if not wrf_files_init:
    raise RuntimeError("wrfout_d03_* tidak ditemukan")

fname_init = os.path.basename(wrf_files_init[0]).replace("wrfout_d03_", "")
dt_init = pd.to_datetime(fname_init, format="%Y-%m-%d_%H:%M:%S")
RUN_ID = dt_init.strftime("%d %B %Y %H UTC")

save_dir = os.path.join(OUT_BASE, RUN_ID)
os.makedirs(save_dir, exist_ok=True)

STATE_FILE = os.path.join(save_dir, "LAST_DAY.txt")

# =========================================================
# COLORMAP DAILY (TIDAK DIUBAH)
# =========================================================
lev = [0, 1, 5, 10, 15, 20, 40, 50, 65, 80, 100, 150, 1000]

colors = [
    '#e8e8e7','#bcf1bc','#87f386','#67f321','#a3ed1a',
    '#f1f11f','#eed115','#eaa81b','#ec8d1c','#e9651e',
    '#ed241d','#e618b4','#e719b5'
]

cmap = ListedColormap(colors)
#norm = BoundaryNorm(lev, ncolors=cmap.N, clip=False)
norm = BoundaryNorm(lev, cmap.N)


# =========================================================
# RANGE DAY+1,2,3
# =========================================================
daily_ranges = [(12,36),(36,60),(60,84)]

# =========================================================
# LOAD LAST PLOTTED DAY
# =========================================================
if os.path.exists(STATE_FILE):
    with open(STATE_FILE) as f:
        last_done = int(f.read().strip())
else:
    last_done = 0



# =========================================================
# Naming web mas Efan
# =========================================================
MODEL_NAME = "WRFRUC"
DOMAIN_NAME = "TMCBARAT"
PARAM_NAME  = "RR24"
LEVEL_NAME  = "SFC"

# Initial time format YYYYMMDDHHMM
INITIAL_TIME_STR = dt_init.strftime("%Y%m%d%H%M")

print("[INFO] Realtime Daily Rainfall Watcher Started")
print(f"[INFO] RUN_ID = {RUN_ID}")

last_new_file_time = pytime.time()

# =========================================================
# LOOP REALTIME
# =========================================================
while True:

    try:
        wrf_files = sorted(glob.glob(os.path.join(WRF_DIRECTORY, "wrfout_d03_*")))

        if len(wrf_files) > 1:
            last_new_file_time = pytime.time()

        # Stop jika tidak ada file baru 2 jam
        if pytime.time() - last_new_file_time > NO_NEW_FILE_TIMEOUT:
            print("[STOP] Tidak ada wrfout baru selama 2 jam")
            break

        # Loop per day
        for idx,(start_h,end_h) in enumerate(daily_ranges, start=1):

            if idx <= last_done:
                continue

            # Pastikan file sudah tersedia
            if len(wrf_files) <= end_h:
                continue

            ds_start = xr.open_dataset(wrf_files[start_h])
            ds_end   = xr.open_dataset(wrf_files[end_h])

            rain_start = (ds_start["RAINC"] + ds_start["RAINNC"] + ds_start["RAINSH"]).values.squeeze()
            rain_end   = (ds_end["RAINC"]   + ds_end["RAINNC"]   + ds_end["RAINSH"]).values.squeeze()

            rain_24h = np.clip(rain_end - rain_start, 0, None)

            lat2d = ds_end["XLAT"].isel(Time=0).values
            lon2d = ds_end["XLONG"].isel(Time=0).values

            waktu1 = dt_init + pd.Timedelta(hours=start_h)
            waktu2 = dt_init + pd.Timedelta(hours=end_h)

            formatted_time = (
                f"{waktu2.strftime('%d-%m-%Y (%H:%M UTC)')}"
            )

            # =====================================================
            # ================== PLOT (TIDAK DIUBAH) ==================
            # =====================================================
            fig = plt.figure(figsize=(12,10), dpi=300)
            ax = plt.axes(projection=ccrs.PlateCarree())
            ax.set_extent([106.25,107.3,-6.95,-5.75])

            shapefile_path = "/home/riset_2/shp/provinsi/dissolved_provinsi"
            reader = shpreader.Reader(shapefile_path + ".shp")
            ax.add_feature(
                ShapelyFeature(reader.geometries(),ccrs.PlateCarree(),
                edgecolor="black",facecolor="none",linewidth=0.9),
                zorder=6)

            shapefile_path = "/home/riset_2/shp/kabupaten/dissolved_kabupaten"
            reader = shpreader.Reader(shapefile_path + ".shp")
            ax.add_feature(
                ShapelyFeature(reader.geometries(),ccrs.PlateCarree(),
                edgecolor="black",facecolor="none",linewidth=0.4),
                zorder=6)

            shapefile_kecamatan = "/home/riset_2/shp/kecamatan/Kecamatan_Indo"
            shp_kecamatan = shpreader.Reader(shapefile_kecamatan + ".shp")
            ax.add_feature(
                ShapelyFeature(shp_kecamatan.geometries(),ccrs.PlateCarree(),
                edgecolor="black",facecolor="none",linewidth=0.1),
                zorder=7)

            mesh = ax.contourf(
                lon2d, lat2d, rain_24h,
                levels=lev, cmap=cmap, norm=norm,
                transform=ccrs.PlateCarree()
            )

            gl = ax.gridlines(draw_labels=True, linestyle="--",
                              linewidth=1, color="gray", alpha=0.7)
            gl.top_labels=False
            gl.right_labels=False
            gl.xformatter=LongitudeFormatter(degree_symbol="°")
            gl.yformatter=LatitudeFormatter(degree_symbol="°")
            gl.xlocator=MultipleLocator(0.3)
            gl.ylocator=MultipleLocator(0.25)
            gl.xlabel_style = {'size': 13}
            gl.ylabel_style = {'size': 13}


            cbar = plt.colorbar(mesh, ax=ax, pad=0.02,
                                shrink=1, fraction=0.027,
                                ticks=lev[:1])

            plt.text(0.072,1.055,
                     "Prediksi Curah Hujan (Daily)",
                     transform=ax.transAxes,
                     fontsize=12,fontweight="bold")
            
            plt.text(0.072,1.02,
                     "Wilayah Jabodetabek",
                     transform=ax.transAxes,
                     fontsize=12,fontweight="bold")

            plt.text(1.0,1.055,
                     f"Valid: {formatted_time}",
                     ha="right",transform=ax.transAxes,
                     fontsize=12,fontweight="bold")

            plt.text(1.0,1.02,
                     f"Data Initial: {RUN_ID}",
                     ha="right",transform=ax.transAxes,
                     fontsize=10,fontweight="bold")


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


            fig.text(0.299,0.06,"Model: WRFRUC 0.333 KM (Pilot Project)",fontsize=10)
            fig.text(0.64,0.06,"Sumber: Direktorat Meteorologi Publik",fontsize=10)

            legend_items = [
                mpatches.Patch(color=colors[0], label="Berawan / Tidak Hujan"),
                mpatches.Patch(color=colors[4], label="Hujan Ringan (0.5–20 mm/hari)"),
                mpatches.Patch(color=colors[6], label="Hujan Sedang (20–50 mm/hari)"),
                mpatches.Patch(color=colors[9], label="Hujan Lebat (50–100 mm/hari)"),
                mpatches.Patch(color=colors[10], label="Hujan Sangat Lebat (100–150 mm/hari)"),
                mpatches.Patch(color=colors[11], label="Hujan Ekstrem (>150 mm/hari)")
            ]

            leg = ax.legend(handles=legend_items,title="LEGENDA",
                      loc="lower left",frameon=True,
                      fontsize=8,title_fontsize=11)
            
            leg.set_zorder(50)                 # legend di atas semua plot
            leg.get_frame().set_zorder(49)     # frame ikut naik

            leg.get_frame().set_facecolor("white")  # abu-abu pekat
            leg.get_frame().set_alpha(0.8)            # hampir solid

            # =========================================================
            # SAVE FILE 1 (FORMAT LAMA - DIPERTAHANKAN)
            # =========================================================

            save_path1 = os.path.join(
                save_dir,
                f"rr24_Jakarta_wrfda_{waktu2:%Y%m%d%H%M%S}.png"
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
                f"{idx}.png"
            )

            save_path2 = os.path.join(save_dir, save_filename2)

            plt.savefig(save_path2, bbox_inches="tight")

            ds_start.close()
            ds_end.close()
            print(f"[DEBUG] idx={idx}")
            print(f"[SAVED] {save_path2}")

            last_done = idx
            with open(STATE_FILE,"w") as f:
                f.write(str(last_done))

        pytime.sleep(CHECK_INTERVAL)

    except Exception as e:
        print("[ERROR]", e)
        pytime.sleep(CHECK_INTERVAL)
