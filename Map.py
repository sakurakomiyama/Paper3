import pandas as pd
import matplotlib.dates as mdates
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from scipy.interpolate import UnivariateSpline
from scipy.ndimage import gaussian_filter1d
from scipy import stats
from scipy.stats import gaussian_kde
from datetime import datetime # for "to_csv_wdatetime" function
import os
# specially for map
from mpl_toolkits.basemap import Basemap
from matplotlib_scalebar.scalebar import ScaleBar
import matplotlib.image as mpimg
from matplotlib.patches import Rectangle, ConnectionPatch
from matplotlib.patches import Polygon
from matplotlib.collections import PatchCollection # for spdf
import matplotlib.gridspec as gridspec
#from scipy.spatial import ConvexHull
from matplotlib.lines import Line2D
import pyreadr # to read .Rdata files

exec(open("Functions.py").read())
exec(open("Functions.py").read(), globals()) # import also packages used in Function.py 
%matplotlib qt 

#== load data ==#
spdf = pyreadr.read_r('C:/Data/spdf.Rdata')
first_key = list(spdf.keys())[0]
spdf = spdf[first_key]
gps = pyreadr.read_r('C:/Data/gps.Rdata')
first_key = list(gps.keys())[0]
gps = gps[first_key]
gps = gps[gps['vessel'].isin(['SD1031', 'SD1032'])].copy()
event_df = pd.read_csv('per_event.txt_2026-12-07.txt', sep = '\t')
event_df = event_df[~event_df['predator_type'].isin(['non-predation'])]
#===============#


# plot map #
#===============#
fig, ax = plt.subplots(figsize=(9, 9))
m = Basemap(projection='lcc', 
            llcrnrlon=0, urcrnrlon=10, 
            llcrnrlat=56, urcrnrlat=61.5,
            lat_0="60.0", lon_0=4.0,
            resolution = "i")
m.drawmapboundary(color='black', linewidth=1, fill_color="azure")
m.drawcoastlines(color='black')
m.fillcontinents(color='silver') #,lake_color='lavender'
m.drawparallels(np.arange(56.,62.,1.),labels=[1,0,0,0], color='darkgrey', dashes=[6,6], labelstyle='None', linewidth=0.2, fontsize=10) # draw parallels #, dashes=[1,1]
m.drawmeridians(np.arange(0.,10.,1.),labels=[0,0,0,1], color='darkgrey', dashes=[6,6], labelstyle='None', linewidth=0.2, fontsize=10) # draw meridians

plt.text(*m(7, 60), 'Norway', fontsize=25, fontweight='bold', color='#AFAFAF') #*: unpack the coordinates

# Add sandeel fishing grounds
sandeel_bank = []
for poly_id, group in spdf.groupby('id'):    
    x, y = m(group['long'].values, group['lat'].values) # Convert lat/lon arrays to map projection coordinates
    xy = list(zip(x, y))    
    sandeel_bank.append(Polygon(xy, closed=True))
collection = PatchCollection(sandeel_bank,facecolor='coral', edgecolor='darkred', linewidth=1, alpha=0.2, zorder=2)  #zorder: Ensures polygons render on top of continents
ax.add_collection(collection)

# Add Saildrone tracks
for vessel, group_df in gps.groupby('vessel'):  
  x, y = m(group_df['Longitude'].values, group_df['Latitude'].values) # Convert lat/lon arrays to map projection coordinates
  m.plot(x, y, marker='None', linewidth=0.4, label=str(vessel), color = {'SD1031': '#F8766D', 'SD1032': '#00BFC4'}.get(vessel, 'gray'))

# Add predator-prey events
styles = {'Dolphin': {'marker': 'x', 'color': 'red'}, 'Seabird': {'marker': 'o', 'facecolors': "none", 'edgecolors':"red"}}
for predator_type, group in event_df.groupby('predator_type'):
    x, y = m(group['Longitude'].values, group['Latitude'].values) # Convert lat/lon arrays to map projection coordinates
    m.scatter(x, y, label=str(predator_type), **styles[predator_type], linewidths=1.5, zorder=5)
    
plt.legend(loc='lower left')
plt.savefig("Figures/map.png", dpi=300, bbox_inches="tight")
plt.show()
#===============#




