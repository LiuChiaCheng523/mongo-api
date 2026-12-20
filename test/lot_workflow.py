from pathlib import Path

import pandas as pd

# 在 VS Code 修改這一行，按右上角 Run Python File。可選同組的一個或多個 Lot。
LOTS = ["Demo_01", "Demo_04", "Demo_07"]
# PCB_02: ["Demo_02", "Demo_05", "Demo_08"]
# PCB_03: ["Demo_03", "Demo_06", "Demo_09"]

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "test_data"
DEFECTS = ["N(10)", "N(20)", "N(31)", "N(32)", "N(91)"]


def top4_credit(counts, corners):
    # counts 的索引是 Strip 編號，值是被選為 Worst 的次數（含 0 次）。
    if len(counts) < 4:
        raise ValueError("每個 Lot 至少需要 4 種 Strip")
    ranked = counts.sort_index().sort_values(ascending=False, kind="stable")
    cutoff = ranked.iloc[3]
    solid = set(ranked[ranked > cutoff].index)
    tied = set(ranked[ranked == cutoff].index)
    remaining = 4 - len(solid)  # 確定入選者都占名額，包含非角落
    credit = len(solid & corners) + remaining * len(tied & corners) / len(tied)
    return ranked[ranked >= cutoff].index.tolist(), credit / 4


def analyze(lots):
    settings = pd.read_csv(DATA / "lot_corner_set.csv").set_index("Lot")
    if not lots or not set(lots) <= set(settings.index):
        raise ValueError("請輸入 lot_corner_set.csv 內的 Lot")
    config = settings.loc[lots].drop_duplicates()
    if len(config) != 1:
        raise ValueError("一次只能選相同料號及 corner_set 的 Lot")
    corners = {int(config.iloc[0][f"Corner{i}"]) for i in range(1, 5)}
    if len(corners) != 4:
        raise ValueError("需要 4 個不同角落")

    data = pd.read_csv(DATA / "lot_strip_test.csv")
    data = data[data["Lot"].isin(lots)].sort_values(["Lot", "Panel", "Strip"])
    if set(data["Lot"]) != set(lots):
        raise ValueError("部分 Lot 查無明細")

    results = []
    counts_by_lot = {}
    for lot, group in data.groupby("Lot"):
        if group["Week"].nunique() != 1 or not corners <= set(group["Strip"]):
            raise ValueError(f"{lot} 需對應單一 Week 並包含指定角落")
        # 每片最低 Yield 並列時全部標記，同片同一 Strip 只計一次。
        panel_min = group.groupby("Panel")["Yield"].transform("min")
        worst = group.loc[group["Yield"] == panel_min, ["Panel", "Strip"]].drop_duplicates()
        counts = worst["Strip"].value_counts().reindex(sorted(group["Strip"].unique()), fill_value=0)
        counts_by_lot[lot] = counts
        top4, rate = top4_credit(counts, corners)
        results.append({
            "Lot": lot, "Week": group["Week"].iloc[0], "corner_set": sorted(corners),
            "top4_worst_strip": top4, "rate_credit": round(rate, 8),
        })

    summary = pd.DataFrame(results).sort_values(["Week", "Lot"])
    worst_cum_df = pd.DataFrame(counts_by_lot).T.fillna(0).astype(int)
    worst_cum_df = worst_cum_df.loc[summary["Lot"]].sort_index(axis=1)
    total = worst_cum_df.sum()
    worst_cum_df.loc["total"] = total
    worst_cum_df = worst_cum_df.rename_axis("Lot").reset_index()
    total = total.sort_index().sort_values(ascending=False, kind="stable")
    frequency = total.rename_axis("Strip").reset_index(name="worst_count")

    # 合併所有選定 Lot 後取前三名，平手取小編號。加總這三個 Strip 在所有 Panel 的缺陷數。
    defects = data.groupby("Strip")[DEFECTS].sum().loc[total.index[:3]].reset_index()
    return summary, frequency, defects, worst_cum_df


if __name__ == "__main__":
    output = HERE / "output"
    output.mkdir(exist_ok=True)
    summary, frequency, defects, worst_cum_df = analyze(LOTS)
    tables = {"lot_summary": summary, "strip_counts": frequency,
              "top3_defects": defects, "worst_cum_df": worst_cum_df}
    for name, table in tables.items():
        print(f"\n{name}")
        print(table.to_string(index=False))
        table.to_csv(output / f"{name}.csv", index=False, encoding="utf-8-sig")
