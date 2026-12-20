#%%
import pandas as pd
#from fastapi import FastAPI
#from pydantic import BaseModel
import pandas as pd
import json
# %%
data = pd.read_csv(r"C:\Users\bruce\Python\API\test_data\lot_strip_test.csv")
corners_df = pd.read_csv(r"C:\Users\bruce\Python\API\test_data\lot_corner_set.csv")

# %%
lots = ["Demo_01", "Demo_04", "Demo_07"]
defects = ["N(10)", "N(20)", "N(31)", "N(32)", "N(91)"]
corners = corners_df[corners_df["Lot"] == lots[0]]
corners = [corners[i].iloc[0] for i in corners.columns[2:6]]

# %%
def top4_credit(counts, corners):
    ranked = counts.sort_index().sort_values(
        ascending=False, kind="stable"
    )

    cutoff = ranked.iloc[3]

    solid = set(ranked[ranked > cutoff].index)
    tied = set(ranked[ranked == cutoff].index)

    remaining = 4 - len(solid)

    # 並列數量剛好等於剩餘名額，全部確定入選
    if len(tied) == remaining:
        solid.update(tied)
        tied = set()
        remaining = 0

    solid_corners = solid & corners
    tied_corners = tied & corners

    # 計算期望值
    credit = len(solid_corners)

    if tied:
        credit += remaining * len(tied_corners) / len(tied)

    return (
        ranked[ranked >= cutoff].index.tolist(),
        sorted(solid_corners),
        credit / 4
    )

# %%
def analyze(data, lots, corners):
    new_data = data[data["Lot"].isin(lots)]
    results = []
    counts_by_lot = {}
    for lot, group in new_data.groupby("Lot"):
        print(lot)
        panel_min = group.groupby("Panel")["Yield"].transform("min")
        worst = group.loc[group["Yield"] == panel_min, ["Panel", "Strip"]].drop_duplicates()
        counts = worst["Strip"].value_counts().reindex(sorted(group["Strip"].unique()), fill_value=0)
        counts_by_lot[lot] = counts

        top4, solid_corners, rate = top4_credit(counts, set(corners))
        results.append({
            "Lot": lot, "Week": group["Week"].iloc[0], "corner_set": sorted(set(corners)),
            "top4_worst_strip": top4, "solid_corners": solid_corners, "rate_credit": round(rate, 8),
        })

    summary = pd.DataFrame(results).sort_values(["Week", "Lot"])
    worst_cum_df = pd.DataFrame(counts_by_lot).T.fillna(0).astype(int)
    worst_cum_df = worst_cum_df.loc[summary["Lot"]].sort_index(axis=1)
    total = worst_cum_df.sum()
    worst_cum_df.loc["total"] = total
    worst_cum_df = worst_cum_df.rename_axis("Lot").reset_index()
    total = total.sort_index().sort_values(ascending=False, kind="stable")

    defects_df = new_data.groupby("Strip")[defects].sum().loc[total.index[:3]].reset_index()
    return summary, defects_df, worst_cum_df

    
# %%
summary, defects_df, worst_cum_df = analyze(data, lots, corners)

def df_to_records(df):
    return json.loads(df.to_json(orient="records"))
# %%
def df_to_records(df):
    return json.loads(df.to_json(orient="records"))

@app.post("/api")
def api(get_info: QueryInput):

    lots = get_info.lots
    corners = get_info.corners

    data = pd.read_csv("lot_strip_test.csv")

    summary, defects_df, worst_cum_df = analyze(data, lots, corners)

    return {
        "status": "success",
        "lots": lots,
        "corners": corners,
        "data": {
            "summary": df_to_records(summary),
            "defects": df_to_records(defects_df),
            "worst_cum": df_to_records(worst_cum_df)
        },
        "message": "Job Finish !!"
    }

# %%
import requests
import pandas as pd

to_api_dict = {
    "lots": ["Demo_01", "Demo_04", "Demo_07"],
    "corners": [1, 5, 6, 10]
}

r = requests.post(
    "http://10.13.16.113:5002/api",
    json=to_api_dict,
    timeout=60
)

r.raise_for_status()

result = r.json()

#%%
defect_mapping= {
    "N(10)": "OPEN",
    "N(20)": "SILVER",
    "N(31)": "SHORT",
    "N(32)": "SPARK",
    "N(91)": "CONTACT"
}

#%%
{
    "status": "success",
    "lots": ["Demo_01", "Demo_04", "Demo_07"],
    "corners": [1, 5, 6, 10],
    "data": {
        "summary": [
            {
                "Lot": "Demo_01",
                "Week": 202641,
                "corner_set": [1, 5, 6, 10],
                "top4_worst_strip": [1, 5, 10, 2, 3, 4, 6, 7, 8, 9],
                "solid_corners": [1, 5, 10],
                "rate_credit": 0.78571429
            },
            {
                "Lot": "Demo_04",
                "Week": 202642,
                "corner_set": [1, 5, 6, 10],
                "top4_worst_strip": [1, 3, 5, 10],
                "solid_corners": [1, 5, 10],
                "rate_credit": 0.75
            },
            {
                "Lot": "Demo_07",
                "Week": 202643,
                "corner_set": [1, 5, 6, 10],
                "top4_worst_strip": [1, 3, 5, 2, 4, 6, 7, 8, 9, 10],
                "solid_corners": [1, 5],
                "rate_credit": 0.57142857
            }
        ],
        "defects": [
            {
                "Strip": 1,
                "N(10)": 4588,
                "N(20)": 3431,
                "N(31)": 5768,
                "N(32)": 4525,
                "N(91)": 1116
            },
            {
                "Strip": 5,
                "N(10)": 4018,
                "N(20)": 3026,
                "N(31)": 5036,
                "N(32)": 4138,
                "N(91)": 988
            },
            {
                "Strip": 3,
                "N(10)": 3592,
                "N(20)": 2764,
                "N(31)": 4467,
                "N(32)": 3653,
                "N(91)": 921
            }
        ],
        "worst_cum": [
            {"Lot":"Demo_01","1":2,"2":0,"3":0,"4":0,"5":1,"6":0,"7":0,"8":0,"9":0,"10":1},
            {"Lot":"Demo_04","1":1,"2":0,"3":1,"4":0,"5":1,"6":0,"7":0,"8":0,"9":0,"10":1},
            {"Lot":"Demo_07","1":2,"2":0,"3":1,"4":0,"5":1,"6":0,"7":0,"8":0,"9":0,"10":0},
            {"Lot":"total","1":5,"2":0,"3":2,"4":0,"5":3,"6":0,"7":0,"8":0,"9":0,"10":2}
        ]
    },
    "message": "Job Finish !!"
}