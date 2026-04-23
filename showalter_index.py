# -*- coding: utf-8 -*-
"""
Realtime Plot Showalter Index (SI)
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
# =========================================================
WRF_DIRECTORY = "/home/riset_2/WRF/run12_WRFRUC"

wrf_files_init = sorted(
    glob.glob(os.path.join(WRF_DIRECTORY, "wrfout_d02_*"))
)

if not wrf_files_init:
    raise RuntimeError("Tidak ditemukan file wrfout_d02_*")

wrf_init = wrf_files_init[0]
fname = os.path.basename(wrf_init)
time_str = fname.replace("wrfout_d02_", "")

dt_init = pd.to_datetime(time_str, format="%Y-%m-%d_%H:%M:%S")
RUN_ID = dt_init.strftime("%d %B %Y %H UTC")

OUT_BASE = os.environ.get(
    "OUT_BASE", "/scratch/riset_2/output/plot/showalter_index/WRFRUC_12"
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
PARAM_NAME  = "SI"
LEVEL_NAME  = "SFC"

# Initial time format YYYYMMDDHHMM
INITIAL_TIME_STR = dt_init.strftime("%Y%m%d%H%M")


print("[INFO] Showalter Index per 3 jam plot watcher started")
print(f"[INFO] RUN_ID = {RUN_ID}")

# =========================================================
# LOAD LAST STATE
# =========================================================
if os.path.exists(STATE_FILE):
    with open(STATE_FILE) as f:
        last_plotted = int(f.read().strip())
else:
    last_plotted = START_TS - ACC_STEP

# =========================================================
# COLORMAP SHOWALTER INDEX (SI)
# =========================================================
lev = [-99, -8, -7, -6, -5, -4, -3, -2, -1,
       0, 1, 2, 3, 4, 99]

colors = [
    "#731576", "#c70ad3", "#ff7bef", "#cc0a17",
    "#ff320a", "#ff910a", "#faf00a", "#0ad20a",
    "#41ff23", "#97ff90", "#645aff", "#a082ff",
    "#dddeff", "#f5f2ff"
]

cmap = ListedColormap(colors)
norm = BoundaryNorm(lev, cmap.N)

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
            si = np.full((ny, nx), np.nan)

            for j in range(ny):
                for k in range(nx):
                    try:
                        pres = p[:, j, k].values * units.hPa
                        temp = tc[:, j, k].values * units.degC
                        rh_  = rh[:, j, k].values * units.percent
                        td   = mpcalc.dewpoint_from_relative_humidity(temp, rh_)

                        si[j, k] = mpcalc.showalter_index(
                            pres, temp, td
                        ).magnitude.item()

                    except:
                        continue

            # =========================================================
            # INTERPOLASI NILAI SI (ISI NaN)
            # =========================================================
            valid = ~np.isnan(si)

            if np.any(valid):
                interp = NearestNDInterpolator(
                    np.column_stack((lon2d[valid], lat2d[valid])),
                    si[valid]
                )
                si = interp(lon2d, lat2d)

                # smoothing ringan agar tidak kasar
                si = gaussian_filter(si, sigma=0.6)

            # =========================================================
            # PLOTTING
            # =========================================================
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
                lon2d, lat2d, si,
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

            plt.text(0.07, 1.055, "Prediksi Showalter Index",
                     transform=ax.transAxes,
                     fontsize=12, fontweight="bold")

            plt.text(0.07, 1.02, "Wilayah Jabodetabek",
                     transform=ax.transAxes,
                     fontsize=9, fontweight="bold")

            plt.text(1.0, 1.055,
                     f"Berlaku: {waktu2:%d-%m-%Y %H:%M} UTC",
                     ha="right", transform=ax.transAxes,
                     fontsize=10, fontweight="bold")

            plt.text(1.0, 1.02,
                     f"Data Initial: {RUN_ID}",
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


            fig.text(0.299, 0.06, "Model: WRFRUC 0.333 KM (Pilot Project)", fontsize=10)
            fig.text(0.64, 0.06, "Sumber: Direktorat Meteorologi Publik", fontsize=10)

            # =========================================================
            # SAVE FILE 1 (FORMAT LAMA - DIPERTAHANKAN)
            # =========================================================

            save_path1 = os.path.join(
                save_dir,
                f"isi_Jakarta_wrfda_{waktu2:%Y%m%d%H%M%S}.png"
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

