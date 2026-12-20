# Lot_Strip_test.csv 生成需求

1. 請讀取 `C:\Users\bruce\codex_code\API\test_data\lot_strip_test.csv`

2. 依照 Lot = `Demo_01` ，Week = `202641`， Panel = `1`，Strip = `1` 那筆的欄位格式依序完成生成空白部分

3. 另外再生成 Lot = `Demo_02` ~ `Demo_09` ，Week 涵蓋 `202641` ~ `202643`

4. N(1) 代表 Pass 的 Unit，Yield = ( N(1) / N_Units ) * 100 取到小數第二位，其他 Defect (10_Open , 20_SILVER ...) 依此計算

5. N_Units 不一定都要相同， Defect 數量也允許為 0 或 None

6. 此 DataFrame 主要是要仿照 Query MongoDB to DataFrame 的格式