# -*- coding: utf-8 -*-
"""
Realtime Plot Wind Barbs 925 hPa
WRF realtime per 3 jam
"""

import yaml
from ftplib import FTP
from ftplib import FTP_TLS
import os
import paramiko
import ssl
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

from wrf import getvar, interplevel

# =========================================================
# KONFIGURASI OTOMATIS (ENV)
# =========================================================
WRF_DIRECTORY = "/home/riset_2/WRF/run12_WRFRUC"

wrf_files_init = sorted(
    glob.glob(os.path.join(WRF_DIRECTORY, "wrfout_d03_*"))
)

if not wrf_files_init:
    raise RuntimeError("Tidak ditemukan file wrfout_d03_*")

wrf_init = wrf_files_init[0]
fname = os.path.basename(wrf_init)
time_str = fname.replace("wrfout_d03_", "")

dt_init = pd.to_datetime(time_str, format="%Y-%m-%d_%H:%M:%S")
RUN_ID = dt_init.strftime("%d %B %Y %H UTC")

OUT_BASE = os.environ.get(
    "OUT_BASE", "/scratch/riset_2/output/plot/wb925/WRFRUC_12"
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

MODEL_NAME = "WRFRUC"
DOMAIN_NAME = "TMCBARAT"
PARAM_NAME = "WIND"
INITIAL_TIME_STR = dt_init.strftime("%Y%m%d%H%M")

print("[INFO] Wind 925 hPa plot watcher started")
print(f"[INFO] RUN_ID = {RUN_ID}")

RUN_ID_FMT = RUN_ID

if os.path.exists(STATE_FILE):
    with open(STATE_FILE) as f:
        last_plotted = int(f.read().strip())
else:
    last_plotted = START_TS - ACC_STEP

# =========================================================
# COLORMAP WIND SPEED (m/s)
# =========================================================
lev = [
    -1, 0, 5, 10, 15, 20, 25, 34,
    48, 64, 80, 100, 120, 200
]

colors = [
    "#eff8fd", "#ccf0fe", "#9cdbfc", "#acffa7",
    "#7ede78", "#e6e675", "#fecb00", "#ff7d4b",
    "#e5270d", "#be0000", "#990000", "#7f00a0",
    "#ff647f"
]

cmap = ListedColormap(colors)
norm = BoundaryNorm(lev, cmap.N)

# =========================================================
# LOOP
# =========================================================
# =========================================================
# STOP CONDITIONS
# =========================================================
MAX_TIMESTEP = 36              # jumlah timestep final wrfout_d03
NO_NEW_FILE_TIMEOUT = 7200     # 2 jam (detik)
last_new_file_time = pytime.time()

while True:
    try:
        wrf_files = sorted(
            glob.glob(os.path.join(WRF_DIRECTORY, "wrfout_d03_*"))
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
            time_str = fname.replace("wrfout_d03_", "")
            waktu2 = pd.to_datetime(time_str, format="%Y-%m-%d_%H:%M:%S")

            ds = Dataset(wrf_file)

            # ================== WIND VARIABLES ==================
            ua = getvar(ds, "ua", timeidx=0)
            va = getvar(ds, "va", timeidx=0)
            p  = getvar(ds, "pressure", timeidx=0)

            lat2d = getvar(ds, "lat", timeidx=0).values
            lon2d = getvar(ds, "lon", timeidx=0).values

            pressure_levels = [925, 850, 700, 500]
            
            for plevel in pressure_levels:

                ulev = interplevel(ua, p, plevel).values
                vlev = interplevel(va, p, plevel).values
                wspd = np.sqrt(ulev**2 + vlev**2)
            
                # ================= INTERPOLASI NAN =================
                valid = ~np.isnan(wspd)
            
                if np.any(valid):
                    points = np.column_stack((lon2d[valid], lat2d[valid]))
            
                    interp_u = NearestNDInterpolator(points, ulev[valid])
                    ulev = interp_u(lon2d, lat2d)
            
                    interp_v = NearestNDInterpolator(points, vlev[valid])
                    vlev = interp_v(lon2d, lat2d)
            
                    wspd = np.sqrt(ulev**2 + vlev**2)
                    wspd = gaussian_filter(wspd, sigma=0.6)
            
                # ================== PLOT ==================
                fig = plt.figure(figsize=(12, 10), dpi=300)
                ax = plt.axes(projection=ccrs.PlateCarree())
                ax.set_extent([106.25, 107.3, -6.95, -5.75])
            
                # shapefile tetap sama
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
                    lon2d, lat2d, wspd,
                    levels=lev, cmap=cmap, norm=norm,
                    transform=ccrs.PlateCarree()
                )
            
                ax.barbs(
                    lon2d[::12, ::12],
                    lat2d[::12, ::12],
                    ulev[::12, ::12],
                    vlev[::12, ::12],
                    length=5,
                    color="blue",
                    transform=ccrs.PlateCarree()
                )
            
                plt.text(
                    0.07, 1.055,
                    f"Prediksi Angin Lapisan {plevel} mb",
                    transform=ax.transAxes,
                    fontsize=12, fontweight="bold"
                )


                plt.text(0.07, 1.02, f"Wilayah Jabodetabek",
                     transform=ax.transAxes,
                     fontsize=9, fontweight="bold")


                plt.text(
                    1.0, 1.055,
                    f"Berlaku: {waktu2:%d-%m-%Y %H:%M} UTC",
                    ha="right",
                    transform=ax.transAxes,
                    fontsize=10,
                    fontweight="bold"
                )
            
                plt.text(
                    1.0, 1.02,
                    f"Data Initial: {RUN_ID_FMT}",
                    ha="right",
                    transform=ax.transAxes,
                    fontsize=9,
                    fontweight="bold"
                )
            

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
    
                plt.colorbar(
                    mesh, ax=ax,
                    pad=0.02,
                    fraction=0.027,
                    ticks=lev[1:-1]
                )


           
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
    
                # ================= SAVE 1 (format lama) =================
                save_path = os.path.join(
                    save_dir,
                    f"wb{plevel}_Jakarta_wrfda_{waktu2:%Y%m%d%H%M%S}.png"
                )
                
                plt.savefig(save_path, bbox_inches="tight")
                print(f"[SAVED] {save_path}")
                
                
                # ================= SAVE 2 (format standar metadata) =================
                valid_time_str = waktu2.strftime("%Y%m%d%H%M")
                LEVEL_NAME = f"{plevel}"
                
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
                
                last_plotted = i
                with open(STATE_FILE, "w") as f:
                    f.write(str(last_plotted))
    
            ds.close()
    
    
        pytime.sleep(CHECK_INTERVAL)

    except Exception as e:
        print("[ERROR]", e)
        pytime.sleep(CHECK_INTERVAL)
