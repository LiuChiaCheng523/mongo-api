import logging
import os
from collections import defaultdict
from datetime import datetime, timezone
from functools import lru_cache
from math import isfinite

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

TABLE = "S1_Ost_Master_By_Strip"


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lots: list[str] = Field(min_length=1, max_length=100)
    corners: list[StrictInt] = Field(min_length=4, max_length=4)

    @field_validator("lots")
    @classmethod
    def check_lots(cls, values):
        if any(not v.strip() or v != v.strip() or len(v) > 128 for v in values):
            raise ValueError("Invalid lot")
        return list(dict.fromkeys(values))

    @field_validator("corners")
    @classmethod
    def check_corners(cls, values):
        if min(values) < 0 or len(set(values)) != 4:
            raise ValueError("Expected four distinct nonnegative integers")
        return values


def pipeline(lots, scale):
    valid = {"$and": [{"$isNumber": "$Yield"}, {"$gte": ["$Yield", 0]},
                      {"$lte": ["$Yield", scale]}]}
    return [
        {"$match": {"Lot": {"$in": lots}}},
        {"$project": {"_id": 0, "Lot": 1, "Part_No": 1, "Strip": 1,
                      "Week": 1, "valid": valid, "Yield": 1}},
        {"$group": {
            "_id": {k: "$" + k for k in ("Lot", "Part_No", "Strip", "Week")},
            "total": {"$sum": 1},
            "n": {"$sum": {"$cond": ["$valid", 1, 0]}},
            "ysum": {"$sum": {"$cond": ["$valid", "$Yield", 0]}},
        }},
        {"$project": {"_id": 0, "total": 1, "n": 1, "ysum": 1,
                      **{k: {"$ifNull": ["$_id." + k, ""]}
                         for k in ("Lot", "Part_No", "Strip", "Week")}}},
    ]


@lru_cache(maxsize=1)
def connection():
    from IBDI_utils import connect_to_mongo as driver
    factory = getattr(driver, "Mongo", None) or driver.mongo
    return factory(os.environ["MONGO_USER"], os.environ["MONGO_PASSWORD"],
                   os.environ["MONGO_HOST"], int(os.environ["MONGO_PORT"]),
                   os.environ["MONGO_DB"], os.environ["MONGO_REPLICA_SET"])


def fetch(stages, demo, scale):
    if demo:
        import mongomock
        table = mongomock.MongoClient().demo[TABLE]
        table.insert_many([
            dict(Lot="L001", Part_No="P01", Panel=panel, Strip=i,
                 Week=week, Yield=y * scale / 100)
            for panel, week, yields in [
                ("A", "2026-W01", [80, 90, 95, 99, 85, 100]),
                ("B", "2026-W02", [90, 92, 95, 99, 89, 100])]
            for i, y in zip([1, 2, 3, 5, 7, 10], yields)
        ])
        return list(table.aggregate(stages))
    frame = connection().mongo2dataframe(query=stages, table_name=TABLE)
    return frame.to_dict(orient="records")


def metric(pair):
    ysum, n = pair
    mean = ysum / n
    return {"samples": n, "yield_rate": round(mean, 8),
            "defect_rate": round(1 - mean, 8)}


def summarize(rows, q, scale):
    strips = defaultdict(lambda: defaultdict(lambda: [0.0, 0]))
    weeks = defaultdict(lambda: [0.0, 0])
    skipped = 0
    for row in rows:
        lot, part = row["Lot"], str(row["Part_No"]).strip()
        raw = str(row["Strip"]).strip()
        n = int(row["n"])
        skipped += int(row["total"])
        if not n or not part or not raw.isdecimal():
            continue
        strip = int(raw)
        ysum = float(row["ysum"]) / scale
        if not isfinite(ysum):
            continue
        skipped -= n
        week = str(row["Week"]).strip() or None
        for bucket in (strips[lot, part][strip], weeks[week]):
            bucket[0] += ysum
            bucket[1] += n

    results = []
    for (lot, part), data in sorted(strips.items()):
        def ranking(i):
            return data[i][0] / data[i][1], i

        def detail(i):
            return {"strip": i, "is_corner": i in q.corners, **metric(data[i])}

        top = sorted(data, key=ranking)[:4]
        hits = [i for i in top if i in q.corners]
        corner_data = [data[i] for i in hits]
        results.append({
            "lot": lot, "part_no": part, "worst_strip": detail(top[0]),
            "top4": [detail(i) for i in top],
            "top4_corner_share": len(hits) / len(top),
            "top4_corner_defect_rate": metric([sum(v) for v in zip(*corner_data)])[
                "defect_rate"] if hits else None,
            "corner_ranking": [detail(i) for i in sorted(
                set(data).intersection(q.corners), key=ranking)],
            "missing_corners": sorted(set(q.corners).difference(data)),
        })
    found = {r["lot"] for r in results}
    return {"results": results, "missing_lots": [x for x in q.lots if x not in found],
            "excluded_rows": skipped,
            "by_week": [{"week": k, **metric(weeks[k])}
                        for k in sorted(weeks, key=lambda x: (x is None, x))]}


def now():
    return datetime.now(timezone.utc).isoformat()


def failure(code, start=None):
    return {"message": {"status": "error", "message": code,
                        "start_time": start or now(), "end_time": now()}}


def run(q):
    start = now()
    demo = os.getenv("DEMO") == "1"
    try:
        scale = int(os.getenv("YIELD_SCALE", "1"))
        if scale not in (1, 100):
            raise ValueError("Invalid scale")
        rows = fetch(pipeline(q.lots, scale), demo, scale)
        summary = summarize(rows, q, scale)
    except Exception as exc:
        logging.error("Aggregation failed (%s)", type(exc).__name__)
        return failure("QUERY_FAILED", start), 503
    return {"message": {"status": "success", "demo": demo, "yield_scale": scale,
                        **summary, "start_time": start, "end_time": now(),
                        "message": "Job Finish !!"}}, 200
