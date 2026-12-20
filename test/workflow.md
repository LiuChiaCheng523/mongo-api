# 計算流程

輸入批號 (Lot，需支援多個批號同時計算) 與該批號所對應料號 Panel 設計圖之四個 Strip 角落 (Corner) 編號 (ex. 1, 5, 6, 10)

從 MongoDB (測試使用 lot_strip_test.csv) 篩選對應 Lot 的明細

計算每個 Lot 的 worst corner strip rate

計算方式(以 Lot 為單位):

1. 每片 (Panel) 取 Yield 最差的 Strip 標記為 Worst Strip

2. 統計各 Strip 被選為 Worst Strip 的 次數 --> 列出 Top4

3. 計算 worst corner strip rate，Top4 可能會有同名現象，計算公式採同名期望值方式，如下:

rate_credit = (C_solid + R * C_tie / Tie_k) / 4

C_solid 為非並列名次中確定入選 Top4 的 Corner Strip 數量

R = 4 - C_solid 為剩餘名額 

C_tie 為名次並列群中的 Corner Strip 數量

Tie_k 為名次並列群的所有 Strip 數量

4. 基本輸出 Lot，Week (後續 rate_credit 週平均用)，corner_set(=4)，top4_worst_strip(>= 4) rate_credit，依 Week 先後排序 

5. 額外輸出1: 各 Strip 的 worst strip 累積次數 (若有三個 Lot 就三個 Lot 的加總再取出)

6. 額外輸出2: Top3 Worst Strip 各 Defect 的累積總數 (若有三個 Lot 就三個 Lot的加總再取出)

Note1: Strip 角落 (Corner) 編號是由使用者外部查詢其他資料庫輸入的

Note2: 同時輸入2個或以上的 Lot 標號時，代表他們的 corner_set 相同(同個料號版本)
