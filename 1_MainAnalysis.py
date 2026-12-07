import pyreadr # to read .Rdata files
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
import numpy as np
from scipy.spatial import cKDTree # calculste the nearest predator
exec(open("Functions.py").read())

tolerance = pd.Timedelta(minutes=30)

#=======================#
####    read data    ####
#=======================#
unique_event_df = pd.read_csv("unique_event.txt_2026-11-23.txt", sep="\t")
unique_event_df["datetime"] = pd.to_datetime(unique_event_df["datetime"])
unique_event_df = unique_event_df.rename(columns={"platform": "vessel"})

# [Step1] extract predators echoes in LSSS
#------------------------------------------------------------------#
# 1. upper boundary 1m
# 2. deliniate predator school regions at 200kHz
#    (Conditions) sV threshold: -30 to -55dB 
#                        color: green-red
#                        Avoid: echoes which connect to the surface (1m)
# 3. export sV files incl.38,200kHz
# 4. export TS file at 38, 200kHz
# 5. If there are schools around the predator echoes but not delineated yet, include those and extract sV files.
#-------------------------------------------------------------------#

#== read predator data ==#
pred = pyreadr.read_r('predator.RData')
first_key = list(pred.keys())[0]
predator_df = pred[first_key]
predator_df["class"] = "predator"


# [Step2] extract schools 30mins before and after the predator echoes
# read data from .Rdata files that were already classified as Sandeel in Komiyama et al (2024).
# <required data> 
# School.RData (all schools from Komiyama et al 2024)
# sandeel.RData (newly detected schools)
# predator.RData (predator sV files)
# LDAresult_80TrainData_14var_excl.smallschools_alter.rf/sandeel.Rdata (sandeel schools detected by LDA from Komiyama et al 2024)

#== read school data ==#
school = pyreadr.read_r('C:/Data/School.RData')
first_key = list(school.keys())[0]
school_df = school[first_key]
school_df = school_df[(school_df["vessel"] != "EROS")
    & (school_df["category"] != "noise")
    ].copy()

#== add newly scrutinised sandeel schools ==#
sand_added = pyreadr.read_r('sandeel.RData')
first_key = list(sand_added.keys())[0]
added_df = sand_added[first_key]
school_df = pd.concat([school_df, added_df], ignore_index=True)
school_df["class"] = "school"

#== concate school_df and predator_df ==#
df = pd.concat([school_df, predator_df], ignore_index=True)
df["datetime"] = pd.to_datetime(df["YMD_time"])
df = df.dropna(subset=["class", "vessel", "datetime"])


#== calculate relative time of day ==#
df["sunrise"] = sunrise(df["Latitude"], df["Longitude"], df["datetime"], tz="UTC") 
df["sunset"] = sunset(df["Latitude"], df["Longitude"], df["datetime"], tz="UTC") 
df["rel_time"] = ((df["datetime"] - df["sunrise"]) / (df["sunset"] - df["sunrise"]))

#== calculate SV ==#
df['SV'] = 10*np.log10(df['sV_mean'])


#== Add column "type" : "sandeel" / "other" (based on LDA results) ==#
sandeel = pyreadr.read_r("C:/Data/LDAresult_80TrainData_14var_excl.smallschools_alter.rf/sandeel.Rdata")
first_key = list(sandeel.keys())[0]
sandeel_df = sandeel[first_key]
df["type"] = np.where(df["class"].eq("school") & df["id"].isin(sandeel_df["id"]), "sandeel", "other")
df["type"] = np.where(df["class"].eq("predator"), "predator", df["type"])


#== add column "predation" : "predation" / "non-predation" ==#
df.loc[df["class"].eq("school"), "predation"] = "non-predation"
for predator in df.loc[df["class"].eq("predator")].itertuples():
    start = predator.datetime - tolerance
    end = predator.datetime + tolerance

    mask = (
        df["class"].eq("school") &
        df["vessel"].eq(predator.vessel) &
        df["datetime"].between(start, end)
    )

    df.loc[mask, "predation"] = "predation"
df.loc[df["class"].eq("predator"), "predation"] = "predation"


#== add column "predator_type" : "Dolphin" / "Seabird" ==# 
events = unique_event_df.copy()

# school
schools = df.copy()
schools["_row"] = range(len(schools))

left = (schools.loc[schools["class"].eq("school") & schools["predation"].eq("predation"), ["_row", "vessel", "datetime"]].sort_values(["datetime", "vessel"])) # schools only "predation"
right = (events[["vessel", "datetime", "predator_type"]].sort_values(["datetime", "vessel"]))

matched = pd.merge_asof(
    left,
    right,
    on="datetime",
    by="vessel",
    direction="nearest",
    #tolerance=pd.Timedelta(minutes=30)
)

df.loc[df["class"].eq("school"), "predator_type"] = "non-predation"

for row_number, predator_type in zip(matched["_row"], matched["predator_type"]):
    if pd.notna(predator_type):
        df.loc[row_number, "predator_type"] = predator_type

# predator rows
predators = df.copy()
predators["_row"] = range(len(schools))

left = (predators.loc[predators["class"].eq("predator") & predators["predation"].eq("predation"), ["_row", "vessel", "datetime"]].sort_values(["datetime", "vessel"])) # schools only "predation"
right = (events[["vessel", "datetime", "predator_type"]].sort_values(["datetime", "vessel"]))

matched = pd.merge_asof(
    left,
    right,
    on="datetime",
    by="vessel",
    direction="nearest",
    tolerance=pd.Timedelta(minutes=90)
)

df.loc[df["class"].eq("predator"), "predator_type"] = "unknown"

for row_number, predator_type in zip(matched["_row"], matched["predator_type"]):
    if pd.notna(predator_type):
        df.loc[row_number, "predator_type"] = predator_type



#== Add column "event" : "SD1032_TXX_dolphin" ==#
# for predation
mask = (df["class"].eq("predator") | ( df["class"].eq("school") & df["predation"].eq("predation")))
p = (df.loc[mask].sort_values(["vessel", "datetime"]).copy())
p["_type"] = p["predator_type"].fillna("unknown") # make sure there is no NA
time_gap = (p.groupby("vessel")["datetime"].diff().gt("1h"))
type_change = (p["_type"].ne(p.groupby("vessel")["_type"].shift()))
new_event = time_gap | type_change # First observation for each vessel starts a new event
p["event_no"] = new_event.cumsum()
event_start = p.groupby("event_no")["datetime"].transform("min")
p["event"] = (p["vessel"].astype(str)+ "_"+ event_start.dt.strftime("%m%d_T%H")+ "_"+ p["_type"])
df["event"] = pd.NA
df.loc[p.index, "event"] = p["event"]
# for non-predation
mask = (df["predation"].eq("non-predation"))
p = (df.loc[mask].sort_values(["vessel","class", "datetime"]).copy())
p["_type"] = p["predator_type"].fillna("unknown") # make sure there is no NA
p["date"] = p["datetime"].dt.strftime("%m%d")
bins = [-np.inf] + list(np.arange(0, 1.01, 0.1)) + [np.inf]
labels = (["BeforeSunrise"] + [f"{x:.1f}" for x in np.arange(0, 1.0, 0.1)] + ["AfterSunset"])
p["relative_time_group"] = pd.cut( p["rel_time"], bins=bins, labels=labels, right=False, include_lowest=True)
p["event"] = (p["vessel"].astype(str)+ "_"+ p["date"].astype(str)+ "_"+ p["relative_time_group"].astype(str)+ "_"+p["_type"])
df.loc[p.index, "event"] = p["event"]


# filter the dataframe 200kHz
filtered_df = df[df["Frequency"] == 200].copy()
filtered_df.groupby(["type"])["predation"].value_counts()
filtered_df.groupby(["event"])["class"].value_counts()
filtered_df.groupby(["class"])["predator_type"].value_counts()


#=====================#
####     plot      ####
#=====================#
#%matplotlib qt

#============================================================================================================================#
# histogram
plot_df = filtered_df[(filtered_df["class"] == "school") & (filtered_df["type"] == "sandeel")].copy()
plt.figure();sns.histplot(data=plot_df,  x='meanDepth', hue='predation', palette= 'Set2', alpha=0.5); plt.show()
plt.figure();sns.histplot(data=plot_df,  x='SV', hue='predation', palette= 'Set2', alpha=0.5); plt.show()
#============================================================================================================================#




#============================================================================================================================#
# boxplot sV_mean, meanDepth,
plot_df = filtered_df[(filtered_df["class"] == "school") & (filtered_df["type"] == "sandeel")].copy()

plt.figure()
sns.boxplot(data=plot_df, 
            x="predator_type", y="SV", log_scale = False, 
            #order=["non-predation", "predation"]
           )
plt.show()



plt.figure()
sns.boxplot(data=plot_df, 
            x="predator_type", y="nor_Depth", log_scale = False, 
            #order=["non-predation", "predation"]
           )
plt.gca().invert_yaxis()
plt.show()
#============================================================================================================================#

#============================================================================================================================#
# scatterplot nor_Depth vs relative time,
plot_df = filtered_df[(filtered_df["class"] == "school") 
    & (filtered_df["type"] == "sandeel")
    & (filtered_df["predator_type"] != "non-predation")
    ].copy()

plt.figure()
sns.scatterplot(data=plot_df,
                x="rel_time", y="nor_Depth",
                hue = "predator_type", #style = "predator_group",
                legend = True,
           )
plt.gca().invert_yaxis()
plt.show()
#============================================================================================================================#



#============================================================================================================================#
# plot school depth vs predator depth
plot_df = filtered_df[(filtered_df["predation"] == "predation") 
    #& (filtered_df["type"].isin(["sandeel", "predator"]))
    ].copy()


sns.relplot(data=plot_df, kind="scatter", x="rel_time", y="nor_Depth", #nor_DepthStop
    hue = "class",  col="event", size = "school_area", style = "type", 
    col_wrap=4, height=3.5,   
    facet_kws={"sharex": False, "sharey": True}
)
plt.gca().invert_yaxis()
plt.show()



#============================================================================================================================#


#============================================================================================================================#
# plot per event mean
shared = (filtered_df.groupby("event").agg(
        datetime=("datetime", "mean"),
        rel_time=("rel_time", "mean"),
        Latitude=("Latitude", "mean"),
        Longitude=("Longitude", "mean")))

perevent_df = filtered_df.groupby(['event', 'class']).agg(
    nor_Depth=('nor_Depth', 'mean'),
    nor_DepthStart=('nor_DepthStart', 'mean'),
    nor_DepthStop=('nor_DepthStop', 'mean'),
    school_area=('school_area', 'mean'),
    count = ("id", "size"),
    sV=("sV_mean", "mean")
).reset_index()

perevent_df["SV"] = 10 * np.log10(perevent_df["sV"])

value_cols = ["nor_Depth", "nor_DepthStart", "nor_DepthStop", "school_area", "sV", "SV"]

wide_df = perevent_df.pivot_table(
    index="event",
    columns="class",
    values=value_cols,)

wide_df.columns = [f"{class_name}_{variable}" for variable, class_name in wide_df.columns]
wide_df = shared.join(wide_df).reset_index()
wide_df['predator_type'] = wide_df['event'].str.split('_').str[-1]

plt.figure()
sns.scatterplot(data = wide_df, x = 'predator_nor_Depth', y = 'school_nor_Depth', hue = 'predator_type')
plt.show()



plt.figure()
sns.scatterplot(data = wide_df, x = "rel_time", y = "school_nor_Depth", hue = "predator_type")
plt.gca().invert_yaxis()
plt.show()


plt.figure()
sns.boxplot(data = wide_df, x = 'predator_type', y = 'school_nor_Depth')
plt.gca().invert_yaxis(); plt.show()

plt.figure()
sns.violinplot(data = wide_df, x = 'predator_type', y = 'school_nor_Depth', color = '0.8')
sns.stripplot(data = wide_df, x = 'predator_type', y = 'school_nor_Depth',  hue = "predator_type", jitter = True)
plt.ylim(0, 1); plt.gca().invert_yaxis(); plt.show()




#======================#
####     Stats      ####
#======================#
import statsmodels.api as sm
from statsmodels.formula.api import ols
from statsmodels.graphics.tsaplots import plot_acf # check autocorrelation
from pygam import LinearGAM, s

# data autocorrelation
plt.figure();plot_acf(filtered_df['nor_Depth'], lags=30);plt.show()
plt.figure();plot_acf(wide_df['nor_Depth_school'], lags=30);plt.show()

# fit GAM to see diurnal pattern, smooth term
dat = wide_df[(wide_df['predator_type'] == "non-predation")].sort_values("datetime_school").reset_index(drop=True)
gam = LinearGAM(s(0, n_splines=10)).fit(dat[["rel_time_school"]].values, dat["nor_Depth_school"].values)
#print(gam.summary())


# plot GAM result
X = np.linspace(dat["rel_time_school"].min(), dat["rel_time_school"].max(), 200).reshape(-1, 1)
pred = gam.predict(X)
conf = gam.prediction_intervals(X, width=0.95)
plt.plot(X.ravel(), pred, label="GAM fit")
plt.fill_between(X.ravel(), conf[:, 0], conf[:, 1], alpha=0.3)
plt.xlabel("relative_time (0 = sunrise, 1 = sunset)")
plt.ylabel("predicted depth")
plt.gca().invert_yaxis()
plt.legend()
plt.show()


# check residual autocorrelation
resid = dat["nor_Depth_school"].values - gam.predict(dat[["rel_time_school"]].values)
plt.figure();plot_acf(resid, lags=30);plt.show()



















#=================================#
####          TEST CODE        ####
#=================================#
model_1w = ols("score ~ C(method)", data=df).fit()
print(sm.stats.anova_lm(model_1w, typ=2))






















#===========================================#
####   based on closeness to predator     ####
#===========================================#
# find the nearest predator school 
import polars as pl # for faster merge .join_asof()
schools = school_df.reset_index(names="school_id").sort_values(["datetime", "vessel"])
left_pl = pl.from_pandas(schools).sort("datetime")
predators = predator_df[["vessel", "datetime", "Latitude", "Longitude", "meanDepth"]].reset_index(names="predator_id").sort_values(["datetime", "vessel"])
right_pl = pl.from_pandas(predators).sort("datetime")

#nearest = pd.merge_asof(schools, predators[["predator_id", "vessel", "datetime", "Latitude", "Longitude", "meanDepth"]], on="datetime", direction="nearest", by = "vessel", suffixes=("_school", "_predator"))

nearest = left_pl.join_asof(
    right_pl.with_columns(pl.col("datetime").alias("datetime_predator")),
    on="datetime",
    by="vessel",
    strategy="nearest",
    suffix="_predator"
).to_pandas()


nearest["predator_time_diff"] = (nearest["datetime"] - nearest["datetime_predator"]).abs()
# add to school_df
school_df["nearest_predator_id"] = (nearest.set_index("school_id")["predator_id"].reindex(school_df.index))
school_df["predator_time_diff"] = (nearest.set_index("school_id")["predator_time_diff"].reindex(school_df.index))
school_df["predator_time_diff_min"] = (school_df["predator_time_diff"].dt.total_seconds() / 60) # convert to minuites


# filter the dataframe 200kHz
school200_df = school_df[school_df["Frequency"] == 200].copy()
school200_df.groupby(["type"])["predation"].value_counts()
school200_df['SV'] = 10*np.log10(school200_df['sV_mean'])

#=============================================================================================================================#
# plot
plot_df = school200_df[school200_df["type"] == "sandeel"].copy()
plt.figure()
sns.scatterplot(data=plot_df,
                x="predator_time_diff_min", y="nor_DepthStop",
                hue = "predator_group", #style = "predator_group",
                legend = True,
           )
plt.gca().invert_yaxis()
plt.xlim(0, 1000)
plt.show()