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
import matplotlib.gridspec as gridspec
#from scipy.spatial import ConvexHull
from matplotlib.lines import Line2D
import pyreadr # to read .Rdata files

exec(open("Functions.py").read())
#%matplotlib qt 

spdf = pyreadr.read_r('C:/Data/spdf.Rdata')
first_key = list(spdf.keys())[0]
spdf = spdf[first_key]



fig, ax = plt.subplots(figsize=(9, 9))
m = Basemap(projection='lcc', 
            llcrnrlon=0, urcrnrlon=10, 
            llcrnrlat=58, urcrnrlat=63,
            lat_0="60.0", lon_0=4.0,
            resolution = "i")
m.drawmapboundary(color='black', linewidth=1, fill_color="azure")
m.drawcoastlines(color='black')
# fill continents, set lake color.
m.fillcontinents(color='silver') #,lake_color='lavender'

plt.show()

handles, labels = [],[]
# Seaborn line plots on the provided axes, which is the Basemap
for group2 in sorted(plot_df['Group2'].unique()):
    subset = plot_df[plot_df['Group2'] == group2].copy().reset_index()
    subset = subset.sort_values(['Platform', 'Group', 'DateTime'])
    x, y = m_sf(subset['Longitude'].values, subset['Latitude'].values)
    subset['x'] = x
    subset['y'] = y
    sns.lineplot(x='x', y='y', data=subset, ax=ax, hue='Platform',  style='run', palette=color_palette_platform, linewidth=1.5, sort=False)
    handle, label = ax.get_legend_handles_labels() # Get legend entries that seaborn created
    filtered_zip = [(h, l) for h, l in zip(handle, label) if l in platform]
    handle, label =  [list(x) for x in zip(*filtered_zip)] if filtered_zip else ([], []) #unzip and convert to list
    handles = handles + handle
    labels = labels + label

# add trawl station
trawl_x, trawl_y = m_sf(trawl_subset['Longitude'].values, trawl_subset['Latitude'].values)
trawl_subset['x'] = trawl_x
trawl_subset['y'] = trawl_y
sns.scatterplot(data=trawl_subset, x="x", y="y", ax = ax, color="red", s=50, marker='s', label = 'Trawl station')
trawl_handle, trawl_label = ax.get_legend_handles_labels()


# show only hue (color) legend for Platform  (Seaborn typically orders legend entries as hue levels first, then style samples)
label_index = [(item, labels.index(item)) for item in platform if item in labels]
labels, indices = map(list, zip(*label_index))
labels = labels + [trawl_label[-1]]
handles = [handles[index] for index in indices]
handles = handles + [trawl_handle[-1]]
ax.legend(handles, labels, frameon=True, fontsize=20)


focus_lon = (7.313, 7.615)
focus_lat = (61.378, 61.194)

# Convert to map projection
x, y = m_sf(focus_lon, focus_lat)

# Plot focus point (optional)
#ax.plot(x, y, 'ro')

area_labels = [ 'Gaupnefjord', 'Aardalsfjord']

for xi, yi, label in zip(x, y, area_labels):
    ax.text(xi - 7000, yi - 1600,
            label,
            fontsize=20) #, bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="black")


# Get the current axes
ax = plt.gca()
# Add the scale bar
scalebar = ScaleBar(1, units="m", location='lower right', pad=0.5, sep=5, frameon=False, font_properties={"size": 20})  
ax.add_artist(scalebar)

plt.show()

