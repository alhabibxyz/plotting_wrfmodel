# -*- coding: utf-8 -*-
"""
Realtime Plot K-Index (KI)
WRF realtime per 3 jam
"""

import yaml
from ftplib import FTP
from netCDF4 import Dataset
from scipy.interpolate import NearestNDInterpolator
from scipy.ndimage import gaussian_filter
import os
import glob
import time as pytime
import numpy as np
import matplotlib.pyplot as plt
import xarray as xr
import pandas as pd
import matplotlib.image as mpimg

from matplotlib.ticker import MultipleLocator
from matplotlib.colors import ListedColormap, BoundaryNorm

import cartopy.crs as ccrs
import cartopy.io.shapereader as shpreader
from cartopy.feature import ShapelyFeature
from cartopy.mpl.ticker import LongitudeFormatter, LatitudeFormatter

from wrf import getvar
import metpy.calc as mpcalc
from metpy.units import units
import warnings
warnings.filterwarnings(
    "ignore",
    message="Interpolation point out of data bounds encountered"
)


# =========================================================
# KONFIGURASI OTOMATIS (ENV)
# RUN_ID diambil dari wrfout PERTAMA (initial time)
# =========================================================
WRF_DIRECTORY = "/home/riset_2/WRF/run12_WRFRUC"

wrf_files_init = sorted(
    glob.glob(os.path.join(WRF_DIRECTORY, "wrfout_d02_*"))  # <<< MODIFIED
)

if not wrf_files_init:
    raise RuntimeError("Tidak ditemukan file wrfout_d02_*")

wrf_init = wrf_files_init[0]
fname = os.path.basename(wrf_init)
time_str = fname.replace("wrfout_d02_", "")  # <<< MODIFIED

dt_init = pd.to_datetime(time_str, format="%Y-%m-%d_%H:%M:%S")
RUN_ID = dt_init.strftime("%d %B %Y %H UTC")

OUT_BASE = os.environ.get(
    "OUT_BASE", "/scratch/riset_2/output/plot/ki_level/WRFRUC_12"
)


# =========================================================
# OUTPUT DIR
# =========================================================
save_dir = os.path.join(OUT_BASE, RUN_ID)
os.makedirs(save_dir, exist_ok=True)

CHECK_INTERVAL = 900
STATE_FILE = os.path.join(save_dir, "LAST_TS.txt")

START_TS = 12
ACC_STEP = 1

# =========================================================
# Naming web mas Efan
# =========================================================
MODEL_NAME = "WRFRUC"
DOMAIN_NAME = "TMCBARAT"
PARAM_NAME  = "KI"
LEVEL_NAME  = "SFC"

# Initial time format YYYYMMDDHHMM
INITIAL_TIME_STR = dt_init.strftime("%Y%m%d%H%M")

print("[INFO] K-Index per 3 jam plot watcher started")
print(f"[INFO] RUN_ID = {RUN_ID}")

RUN_ID_FMT = RUN_ID

# =========================================================
# LOAD LAST PLOTTED JAM
# =========================================================
if os.path.exists(STATE_FILE):
    with open(STATE_FILE) as f:
        last_plotted = int(f.read().strip())
else:
    last_plotted = START_TS - ACC_STEP

# =========================================================
# COLORMAP K-INDEX  <<< MODIFIED
# =========================================================
lev = [
    -99, 16, 18, 20, 22, 24, 26, 28, 30,
    33, 35, 36, 37, 38, 60
]

colors = [
    "#fafafa", "#96fa96", "#5afa5a", "#fff096",
    "#fae682", "#f5dc64", "#f0d23c", "#ebc814",
    "#dcb40a", "#cda000", "#ffdcc8", "#fa9682",
    "#f06450", "#e6321e"
]

cmap = ListedColormap(colors)
norm = BoundaryNorm(lev, cmap.N)

def fill_and_smooth_2d(field2d, sigma=1.0):
    data = field2d.copy()
    ny, nx = data.shape
    x, y = np.meshgrid(np.arange(nx), np.arange(ny))
    mask = ~np.isnan(data)

    if np.any(~mask):
        interp = NearestNDInterpolator(
            list(zip(x[mask], y[mask])), data[mask]
        )
        data[~mask] = interp(x[~mask], y[~mask])

    return gaussian_filter(data, sigma=sigma)

# =========================================================
# STOP CONDITIONS
# =========================================================
MAX_TIMESTEP = 36              # jumlah timestep final wrfout_d03
NO_NEW_FILE_TIMEOUT = 7200     # 2 jam (detik)
last_new_file_time = pytime.time()

# =========================================================
# LOOP
# =========================================================
while True:
    try:
        wrf_files = sorted(
            glob.glob(os.path.join(WRF_DIRECTORY, "wrfout_d02_*"))
        )

        # ===============================
        # CEK FILE BARU (RESET TIMER)
        # ===============================
        if len(wrf_files) > (last_plotted + 1):
            last_new_file_time = pytime.time()

        for i in range(
            max(last_plotted + ACC_STEP, START_TS),
            len(wrf_files),
            ACC_STEP
        ):
            wrf_file = wrf_files[i]
            fname = os.path.basename(wrf_file)
            time_str = fname.replace("wrfout_d02_", "")
            waktu2 = pd.to_datetime(time_str, format="%Y-%m-%d_%H:%M:%S")

            ds = Dataset(wrf_file)

            p  = getvar(ds, "pressure", timeidx=0)
            tc = getvar(ds, "tc", timeidx=0)
            rh = getvar(ds, "rh", timeidx=0)

            lat2d = getvar(ds, "lat", timeidx=0).values
            lon2d = getvar(ds, "lon", timeidx=0).values

            nz, ny, nx = p.shape
            ki = np.full((ny, nx), np.nan)

            for j in range(ny):
                for k in range(nx):
                    try:
                        pres = p[:, j, k].values * units.hPa
                        temp = tc[:, j, k].values * units.degC
                        rh_  = rh[:, j, k].values * units.percent
                        td   = mpcalc.dewpoint_from_relative_humidity(temp, rh_)
                        ki[j, k] = mpcalc.k_index(pres, temp, td).m
                    except:
                        continue

            ki = fill_and_smooth_2d(ki, sigma=1.0)

            fig = plt.figure(figsize=(12, 10), dpi=300)
            ax = plt.axes(projection=ccrs.PlateCarree())
            ax.set_extent([106.25, 107.3, -6.95, -5.75])

            for shp_path, lw, z in [
                ("/home/riset_2/shp/provinsi/dissolved_provinsi", 0.9, 6),
                ("/home/riset_2/shp/kabupaten/dissolved_kabupaten", 0.4, 6),
                ("/home/riset_2/shp/kecamatan/Kecamatan_Indo", 0.1, 7),
            ]:
                reader = shpreader.Reader(shp_path + ".shp")
                ax.add_feature(
                    ShapelyFeature(
                        reader.geometries(),
                        ccrs.PlateCarree(),
                        edgecolor="black",
                        facecolor="none",
                        linewidth=lw
                    ),
                    zorder=z
                )

            mesh = ax.contourf(
                lon2d, lat2d, ki,
                levels=lev, cmap=cmap, norm=norm,
                transform=ccrs.PlateCarree()
            )

            plt.colorbar(
                mesh, ax=ax,
                pad=0.02, fraction=0.027,
                ticks=lev[1:-1]
            )

            gl = ax.gridlines(draw_labels=True, linestyle="--",
                              linewidth=1, color="gray", alpha=0.7)
            gl.top_labels = False
            gl.right_labels = False
            gl.xformatter = LongitudeFormatter(degree_symbol="°")
            gl.yformatter = LatitudeFormatter(degree_symbol="°")
            gl.xlocator = MultipleLocator(0.3)
            gl.ylocator = MultipleLocator(0.25)
            gl.xlabel_style = {'size': 13}
            gl.ylabel_style = {'size': 13}

            
            plt.text(0.07, 1.055, "Prediksi K-Index",
                     transform=ax.transAxes,
                     fontsize=12, fontweight="bold")
            
            plt.text(0.07, 1.02, f"Wilayah Jabodetabek",
                     transform=ax.transAxes,
                     fontsize=9, fontweight="bold")


            plt.text(1.0, 1.055,
                     f"Berlaku: {waktu2:%d-%m-%Y %H:%M} UTC",
                     ha="right", transform=ax.transAxes,
                     fontsize=10, fontweight="bold")

            plt.text(1.0, 1.02,
                     f"Data Initial: {RUN_ID_FMT}",
                     ha="right", transform=ax.transAxes,
                     fontsize=9, fontweight="bold")
            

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



            fig.text(0.299, 0.06, "Model: WRFRUC 0.333 KM (Pilot Project)",
                     fontsize=10)

            fig.text(0.64, 0.06, "Sumber: Direktorat Meteorologi Publik",
                     fontsize=10)


            # =========================================================
            # SAVE FILE 1 (FORMAT LAMA - DIPERTAHANKAN)
            # =========================================================

            save_path1 = os.path.join(
                save_dir,
                f"iki_Jakarta_wrfda_{waktu2:%Y%m%d%H%M%S}.png"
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
   
            last_plotted = i
            with open(STATE_FILE, "w") as f:
                f.write(str(last_plotted))

            ds.close()
            
        # =================================================
        # STOP CONDITION 1: SEMUA TIMESTEP SUDAH DIPLOT
        # =================================================
        #if last_plotted >= (MAX_TIMESTEP - 1):
        #    print("[STOP] Semua timestep wrfout_d02 sudah diplot")
        #    break
    
        # =================================================
        # STOP CONDITION 2: TIDAK ADA wrfout_d03 BARU
        # =================================================
        #idle_time = pytime.time() - last_new_file_time
        #if idle_time >= NO_NEW_FILE_TIMEOUT:
        #    print("[STOP] Tidak ada wrfout_d02 baru selama 2 jam → EXIT")
        #    break

        pytime.sleep(CHECK_INTERVAL)

    except Exception as e:
        print("[ERROR]", e)
        pytime.sleep(CHECK_INTERVAL)
