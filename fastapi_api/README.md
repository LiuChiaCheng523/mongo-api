# FastAPI 版 PCB Strip 良率查詢

這是供 MCP 工具呼叫的 HTTP API。Uvicorn 提供 HTTP 服務。FastAPI 以 Pydantic 驗證請求，同步路由在執行緒池內查詢。啟動後可到 http://127.0.0.1:5000/docs 試送請求。 兩版擇一啟動，預設都使用 5000 埠。

## 用 Python 3.11 試跑

在本文件所在目錄開啟終端機。若只取得 Markdown，先依下方檔名儲存四個程式與相依套件檔案。示範模式以 mongomock 在記憶體中建立兩片 Panel，執行相同的聚合管線。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DEMO = "1"
.\.venv\Scripts\python.exe main_api.py
```

另開 PowerShell，在相同目錄呼叫服務。

```powershell
$env:API_URL = "http://127.0.0.1:5000/api"
.\.venv\Scripts\python.exe trigger_api.py
```

Linux 可用以下指令。最後一行請在相同目錄的第二個終端機執行。

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
DEMO=1 .venv/bin/python main_api.py
# 第二個終端機
API_URL=http://127.0.0.1:5000/api .venv/bin/python trigger_api.py
```

## AI Agent 使用手冊

將工具命名為 `query_strip_yield`，由現有 MCP Server 將工具參數原樣轉送至 `POST /api`，使用 `Content-Type: application/json`。此服務本身不處理 MCP 協定。容器外部使用 `http://主機:5002/api`。

```json
{"lots":["L001"],"corners":[1,10,5,7]}
```

- lots 為 1 至 100 個批號字串，每個最多 128 字元，保留前導零，不含首尾空白。重複值只查一次。
- corners 為四個不同的非負整數。先依料號確認角落位置，若位置未知請先向使用者確認。不同配置分開呼叫。若要比較不同料號的週別趨勢，請依料號分批。
- 僅傳這兩個欄位。建議連線逾時 5 秒、讀取逾時 60 秒。若逾時可縮小批次。合併各批週資料時用 samples 加權，先確保批號不重複。

### 解讀回應

先讀取最外層的 `message` 物件，檢查 status 為 success。demo 為 true 時只可用於測試。start_time、end_time 為 UTC。比率乘以 100 即為百分比。以下為示範結果摘要。

| 欄位 | 意義 | L001 |
| --- | --- | --- |
| results[].lot、part_no | 每個批號及料號各一組 | L001、P01 |
| worst_strip | 跨 Panel 平均良率最低的 Strip | 1，良率 85%，缺陷率 15% |
| top4 | 全部 Strip 依良率遞增取前四，平手取編號小者 | 1、7、2、3 |
| top4_corner_share | 入榜角落數除以實際入榜數，最多四名 | 2/4 = 50% |
| top4_corner_defect_rate | 僅對入榜角落的所有有效紀錄計算缺陷率，無角落時為 null | 14% |
| corner_ranking | 指定角落依良率遞增，附各自缺陷率 | 1、7、5、10 |
| by_week | 同次請求全部有效紀錄按 Week 統計，缺週別另列 null | 2026-W01 為 8.5%，W02 約 5.83% |

每筆統計的 samples 是有效紀錄數，yield_rate 是正規化後 Yield 的算術平均，defect_rate 是 1 減去平均良率。Strip 明細另含 strip 和 is_corner。假設每筆代表一片 Panel 上一個 Strip，每筆等權，重測紀錄也會計入。沒有投入數量，無法推算按單顆 PCB 數加權的缺陷率。Week 依來源值轉字串，若只有週次，跨年同週會合併。

報告時列出 missing_lots（無有效資料的批號）、各組 missing_corners 及 excluded_rows（排除筆數）。空結果或 null 代表資料不足，請勿解讀為零缺陷。若同一批號出現不同料號，先確認各料號角落設定再採用角落指標。

HTTP 422 表示 INVALID_REQUEST，修正參數後再送。HTTP 503 表示 QUERY_FAILED，確認設定及資料來源，避免連續重試。錯誤代碼位於 `message.message`。

## 正式環境與 Podman

將本目錄放在 Linux 主機的工作區。公司 Python 3.11 映像需已安裝 requirements.txt、公司版 IBDI_utils 與其 DataFrame 相依套件。請在主機建立僅部署帳號可讀的 mongo.env，填妥以下欄位。請勿把密碼交給 Agent 或提交至版本控制。

```dotenv
DEMO=0
YIELD_SCALE=1
MONGO_USER=
MONGO_PASSWORD=
MONGO_HOST=
MONGO_PORT=27017
MONGO_DB=
MONGO_REPLICA_SET=
```

先確認 Yield 單位。0 至 1 的小數設 YIELD_SCALE=1，0 至 100 的百分數設為 100。MongoDB 端只接受範圍內的數值，字串會被排除。Strip 接受整數或純數字字串，空料號或無效編號排除。若使用浮點 Strip、百分比字串或 Decimal128，請先確認公司套件轉型方式並調整。

在本目錄執行，將 IMAGE 換成公司映像位址，環境檔預設置於家目錄。

```bash
IMAGE='替換為公司登錄站/ibdi_py311:latest'
podman run -d --rm --name pcb-fastapi-api \
  --env-file "$HOME/mongo.env" \
  -v "$PWD:/app:ro" -w /app -p 5002:5000 \
  "$IMAGE" python main_api.py
podman logs pcb-fastapi-api
```

此範例沒有內建驗證，請限制在已授權內網或由閘道驗證。上線前請以已知批號比對人工統計，確認 demo=false、單位、週別和角落編號。建議確認 Lot 有索引、公司連線套件設有逾時，並支援多執行緒共用連線及 MongoDB 的 $isNumber。公司範例同時出現 Mongo 和 mongo，程式優先使用 Mongo，否則呼叫 mongo，請核對實際建構子及主機格式。

## 完整程式與解說

### requirements.txt

```text
fastapi>=0.115,<1
uvicorn>=0.30,<1
pydantic>=2,<3
requests>=2.31,<3
mongomock==4.3.0
```

### service.py

先用 $match 篩批號，在 MongoDB 依 Lot、Part_No、Strip、Week 合計良率與筆數。Panel 已在此步驟合併。Python 端以總和除以總筆數，避免把樣本數不同的週平均等權計算。API 不回傳原始資料。

```python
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
```

### main_api.py

直接等待統計完成後回應。省去額外的 thread.join 和 queue.get，查詢例外會回傳 503。

```python
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from service import Query, failure, run

app = FastAPI(title="PCB Strip Yield")


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(failure("INVALID_REQUEST"), status_code=422)


@app.post("/api")
def api(q: Query):
    body, status = run(q)
    return JSONResponse(body, status_code=status)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5000)
```

### trigger_api.py

預設呼叫本機 Podman 映射的 5002 埠，可用 API_URL 覆寫。正式使用時替換 payload。

```python
import os
import requests

url = os.getenv("API_URL", "http://127.0.0.1:5002/api")
payload = {"lots": ["L001"], "corners": [1, 10, 5, 7]}
response = requests.post(url, json=payload, timeout=(5, 60))
print(response.text)
response.raise_for_status()
```
