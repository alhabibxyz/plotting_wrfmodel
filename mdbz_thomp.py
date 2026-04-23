# -*- coding: utf-8 -*-
"""
Created on Sun Aug 10 09:35:57 2025

@author: Al Habib
"""

# -*- coding: utf-8 -*-
"""Max dBZ

"""

# Make sure the environment is good
import numpy as np
import pandas as pd
import cartopy
from cartopy import crs
from cartopy.feature import NaturalEarthFeature
import matplotlib
import matplotlib.pyplot as plt
from geopy.distance import geodesic
import metpy.calc as mpcalc
from metpy.units import units 
from matplotlib import pyplot
from netCDF4 import Dataset
import cartopy.crs as ccrs
import xarray as xr
#from mpl_toolkits.basemap import Basemap
from matplotlib.patches import Polygon
from matplotlib.colors import from_levels_and_colors
from cartopy.mpl.ticker import LongitudeFormatter, LatitudeFormatter
from matplotlib.ticker import MultipleLocator
import cartopy.feature as cfeature
from matplotlib.patches import Rectangle 
from scipy.ndimage import zoom
from skimage.transform import resize

from matplotlib.colors import LightSource
import datetime
import ephem  # Untuk menghitung posisi matahari
import cartopy.io.shapereader as shpreader
from cartopy.feature import ShapelyFeature
import cartopy.crs as ccrs
from matplotlib import colors

import wrf
from wrf import (getvar, interplevel, vertcross, smooth2d, interpline,
                 CoordPair, ALL_TIMES, to_np,
                 get_cartopy, latlon_coords,
                 cartopy_xlim, cartopy_ylim)

import os
# Environment settings
#os.environ['PROJ_LIB'] = r'C:\Users\Lenovo\anaconda3\envs\wrf-env\Library\share\proj'
#os.environ['BASEMAPDATA'] = r'C:\Users\Lenovo\anaconda3\envs\wrf-env\share\basemap'

#WRF_DIRECTORY = "/home/riset_2/WRF/spu06_1hr/"
WRF_DIRECTORY = "/scratch/riset_2/output/wrfout/analisis/spu_12/hamid/ruc3/dbz/24082025/"
#WRF_DIRECTORY = "/scratch/riset_2/output/wrfout/analisis/spu_12/hamid/3dvar/radv/24082025"
WRF_FILES = ['wrfout_d03_2025-08-24_12:00:00']
initial_time = "23-08-2025 12 UTC (ruc3hr_dbz)"
#outdir = "/scratch/riset_2/output/plot/mdbz/hamid/ruc3/radv/24082025/"
outdir = "/scratch/riset_2/output/plot/mdbz/hamid/ruc3/dbz/24082025/"
date='%d-%m-%Y (%H:%M'

start_index1 = 0 #36 #360 #72  # Indeks untuk pukul 13:00 WIB (karena data sudah dimulai dari sini)
num_plots1 = 1 #180 #540 #216  # Jumlah plot yang ingin ditampilkan+start_index1 = harus lebih dari start_index1
interval1 = 1 #10 menit
#outdir = "/home/riset_2/WRF/plot/mdbz/NSSL/23082025/"



_WRF_FILES = [os.path.abspath(os.path.expanduser(
    os.path.join(WRF_DIRECTORY, f))) for f in WRF_FILES]

# Check that the WRF files exist
for f in _WRF_FILES:
    if not os.path.exists(f):
        raise ValueError("{} does not exist. "
            "Check for typos or incorrect directory.")

# Create functions so that the WRF files only need
# to be specified using the WRF_FILES global above
def single_wrf_file():
    global _WRF_FILES
    return _WRF_FILES[0]

def multiple_wrf_files():
    global _WRF_FILES
    return _WRF_FILES

print("All tests passed!")

file_path = single_wrf_file() # Necessary due to single_wrf_file being a function

wrfin = Dataset(file_path)
nc = xr.open_dataset(file_path)
#print(nc)
#for var_name, var_data in nc.variables.items():
#     print(f"Variabel: {var_name}")
#     print(f"Dimensi: {var_data.dims}")
#     print(f"Shape: {var_data.shape}")
#     print("-" * 40)

"""## Def: Lat and Lon"""

lat1 = nc.variables['XLAT'][0,:,0].values
lon1 = nc.variables['XLONG'][0,0,:].values

# print('lat1', lat1)
# print('lon1', lon1)


"""## Get Variable"""

terrain = getvar(wrfin, "HGT", timeidx=0).values

from datetime import datetime, timedelta

date_list2 = []
for xx in np.arange (start_index1,num_plots1,interval1):
    rain = getvar(wrfin, "QCLOUD",xx)
    #prec_slice = r9.isel(Time=xx)
    # date_list = pd.to_datetime(rain['Time'].values)+ np.timedelta64(7, 'h')
    date_list = pd.to_datetime(rain['Time'].values)
    print(date_list)
    waktu1 = date_list.strftime(date)
    date_list2.append(waktu1)

"""## Def Levels and Color"""

dbz_levels = np.arange(5., 70., 5.)

dbz_rgb = np.array([[4, 233, 231], [1, 159, 244], [3, 0, 244],
                    [2, 253, 2], [1, 197, 1], [0, 142, 0],
                    [253, 248, 2], [229, 188, 0], [253, 149, 0],
                    [253, 0, 0], [212, 0, 0], [188, 0, 0],
                    [248, 0, 253]], dtype=np.float32) / 255.0

dbz_map, dbz_norm = from_levels_and_colors(dbz_levels, dbz_rgb,
                                           extend="max")


hgt_levels = np.arange(0., 2600., 100.)

ls = LightSource(azdeg=180, altdeg=60)
terrain = zoom(terrain, 5, order=3)  # Interpolasi cubic (halus)


#X1-X2#
"""## Plot mdBZ"""
start_index = start_index1  # Indeks untuk pukul 13:00 WIB (karena data sudah dimulai dari sini)
num_plots = num_plots1  # Jumlah plot yang ingin ditampilkan
interval = interval1 #1 menit

for i in range(start_index, num_plots, interval):
    max_dbz = getvar(wrfin, "mdbz", timeidx=i)
   # ua = getvar(wrfin, "ua", timeidx=i)
   # va = getvar(wrfin, "va", timeidx=i)

    ua = getvar(wrfin, "ua", timeidx=i)
    va = getvar(wrfin, "va", timeidx=i)
    #UV 10 METER
    u10 = getvar(wrfin, "U10", timeidx=i)
    v10 = getvar(wrfin, "V10", timeidx=i)
    # Ambil waktu sesuai index loop
    # Ambil waktu langsung dari variabel wrf
    time_val = getvar(wrfin, "Times", timeidx=i)
    formatted_time = pd.to_datetime(str(to_np(time_val)))
    formatted_time = formatted_time.strftime("%d-%m-%Y %H:%M")

    
    fig = plt.figure(figsize=(14, 10), dpi=300)
    ax = plt.axes(projection=ccrs.PlateCarree())
    # Set batas peta
    ax.set_extent([106.3, 107.3, -6.95, -5.8])

    x, y = np.meshgrid(lon1, lat1)

    # Tambahkan fitur peta
    #ax.add_feature(cfeature.COASTLINE, linewidth=1.5)
    ax.add_feature(cfeature.BORDERS, linestyle=":", linewidth=1.2)
    ax.add_feature(cfeature.LAND, facecolor="lightgray")
    ax.add_feature(cfeature.OCEAN, facecolor="azure", zorder=2)
    ax.add_feature(cfeature.LAKES, facecolor="azure", edgecolor="black", zorder=3)
    
    # Path shapefile
    shapefile_path = "/home/riset_2/shp/kabupaten/dissolved_kabupaten"

    # Baca shapefile
    reader = shpreader.Reader(shapefile_path + ".shp")
    shp_feature = ShapelyFeature(reader.geometries(),
                             ccrs.PlateCarree(),
                             edgecolor="black",   # warna garis tepi
                             facecolor="none",    # transparan isi
                             linewidth=0.7,
                             linestyle="-")      # bisa solid / putus2

    # Tambahkan ke plot
    ax.add_feature(shp_feature, zorder=6)
    

    shapefile_kecamatan = "/home/riset_2/shp/kecamatan/Kecamatan_Indo"
    shp_kecamatan = shpreader.Reader(shapefile_kecamatan + ".shp")


     # Tambahkan gridlines seperti Basemap
    gl = ax.gridlines(draw_labels=True, linewidth=1, color='gray', alpha=0.7, linestyle='--')
    gl.top_labels = False
    gl.right_labels = False
    gl.xlabel_style = {'size': 23}
    gl.ylabel_style = {'size': 23}
    gl.xlocator = MultipleLocator(0.3)
    gl.ylocator = MultipleLocator(0.25)

    # Terrain shading (hillshade tetap bisa)
   # hillshade = ls.shade(terrain, vert_exag=50, fraction=1.2,
   #                      cmap=plt.cm.gray_r, blend_mode='overlay')
   # ax.imshow(hillshade, extent=[lon1.min(), lon1.max(), lat1.min(), lat1.max()],
   #           origin='lower', alpha=0.75, transform=ccrs.PlateCarree())
    # --- Terrain shading biasa (semakin tinggi semakin gelap) ---
   # norm = colors.PowerNorm(0.4, vmin=np.nanmin(terrain), 
   #                     vmax=np.nanmax(terrain)) 
    vmin = np.nanmin(terrain)
    vmax = np.nanmax(terrain) * 0.5   # makin kecil, makin cepat hitam
    norm = colors.PowerNorm(gamma=0.5, vmin=vmin, vmax=vmax)

    ax.imshow(terrain, extent=[lon1.min(), lon1.max(), lat1.min(), lat1.max()],
            origin='lower', cmap='gray_r', norm=norm,  # atau "gray_r"
            transform=ccrs.PlateCarree(), alpha=0.75, zorder=2)

    # Plot reflectivity (CMAX)
    tb_contourf = ax.contourf(x, y, max_dbz, levels=dbz_levels,
                              cmap=dbz_map, norm=dbz_norm, extend='max',
                              transform=ccrs.PlateCarree(), zorder=3)

    ax.add_geometries(shp_kecamatan.geometries(), crs=ccrs.PlateCarree(),
                  edgecolor='gray', facecolor='none', linewidth=0.3, zorder=4)

    # Colorbar
    cbar = fig.colorbar(tb_contourf, ax=ax, orientation='vertical',
                        fraction=0.032, pad=0.02, shrink=0.8)
    
    cbar.ax.tick_params(labelsize=20)
    cbar.set_label('Reflectivity (dBZ)', weight='bold', fontsize=20)

    # Vector angin (pakai lon/lat langsung, bukan bm(x,y))
    #vecplot = ax.quiver(lon1[::13], lat1[::13],
    #                    ua[0][::13, ::13].values, va[0][::13, ::13].values,
    #                    scale=150, width=0.002, headwidth=4,
    #                    transform=ccrs.PlateCarree(), zorder=5)
    #plt.quiverkey(
    #    vecplot,
    #    X=0.91, Y=0.07,  # bisa bebas >1 atau <0
    #    U=5,
    #    label='5 m/s',
    #    labelpos='E',
    #    coordinates='figure',
    #    fontproperties={'size': 16}
    #)
    #UV 10 METER PLOT
    vecplot = ax.quiver(
            lon1[::13], lat1[::13],
            u10[::13, ::13].values, v10[::13, ::13].values,
            scale=150, width=0.002, headwidth=4,
            transform=ccrs.PlateCarree(), zorder=5
    )

    plt.quiverkey(
        vecplot,
        X=0.91, Y=0.07,
        U=5,
        label='5 m/s',
        labelpos='E',
        coordinates='figure',
        fontproperties={'size': 16}
    )
    # Tambahkan tulisan di atasnya
    plt.text(
        0.93, 0.1, "Surface wind",   # Y=0.14 lebih tinggi dari Y=0.1
        ha='center', va='bottom',
        transform=plt.gcf().transFigure,
        fontsize=13,fontweight='bold'
    )

    # Tambahkan teks kiri atas
    plt.text(
        0.0, 1.02,
        f"Prediksi mdBZ \nWilayah Jabodetabek",
        ha='left', va='bottom',
        transform=ax.transAxes,
        fontsize=15, fontweight='bold'
    )
    
    # Tambahkan teks kanan atas
    plt.text(
        1.0, 1.02,
        f"Berlaku: {formatted_time} UTC\nData Initial: {initial_time}",
        ha='right', va='bottom',
        transform=ax.transAxes,
        fontsize=15, fontweight='bold'
    )
    
    #Pastikan direktori ada, jika belum ada maka buat
    #outdir = "/home/riset_2/WRF/plot/stability_idx/"
    #outdir = "D:/HPC BMKG/domain Jabodetabek/"
    os.makedirs(outdir, exist_ok=True)
    
    # Gunakan nama file sesuai waktu yang diplot
    safe_time = formatted_time.replace(":", "-").replace(" ", "_")
    outfile = os.path.join(outdir, f"mdBZ_{safe_time}UTC.png")
    
    # Simpan figure ke PNG
    plt.tight_layout()
    plt.savefig(outfile, dpi=300, bbox_inches='tight')
    
    print(f"Plotting mdBZ saved: {outfile}")

    
    #plt.show()
