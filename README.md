# 影視數據與奧斯卡密碼

## 線上展示

[開啟互動式儀表板](https://data-viz-final-report.streamlit.app/)

以電影票房、大眾評分與奧斯卡獲獎資料為主題的互動式 Streamlit 儀表板。可透過年份、類型、上映月份、評分人數與奧斯卡得獎狀態篩選電影，探索各項指標之間的關聯。

## 功能

- 顯示篩選後電影數、有效預算／票房電影數、平均評分與奧斯卡得獎比例。
- 以散點圖比較預算或票房與電影評分。
- 依電影類型分析票房及奧斯卡得獎率。
- 觀察歷年平均片長、評分，以及得獎片與未得獎片數量變化。
- 比較上映月份或得獎狀態下的票房／評分分佈。
- 透過熱力圖探索上映月份、主要類型與得獎率或平均票房的關係。
- 查看高票房低評分電影，以及奧斯卡得獎數較多的電影清單。
- 依票房與評分中位數，在四象限片單探索器中瀏覽電影。

## 環境需求

- Python 3
- pip

## 安裝與執行

在專案根目錄開啟 PowerShell，建立並啟用虛擬環境，再安裝依賴：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

啟動儀表板：

```powershell
streamlit run app.py
```

## 資料檔案

請將下列 CSV 檔案放在專案根目錄，供應用程式載入：

- `tmdb_5000_movies.csv`：電影資訊、預算、票房與評分資料。
- `the_oscar_award.csv`：奧斯卡提名及得獎資料。

`preprocess.py` 會清理電影欄位、整理奧斯卡資料，並依電影名稱與年份合併資料。財務分析會排除預算或票房小於等於 0 的資料。

## 專案檔案

- `app.py`：Streamlit 儀表板與互動圖表。
- `preprocess.py`：資料清理、合併與衍生指標計算。
- `inspect_data.py`：檢視前處理結果並輸出除錯用 CSV。
- `requirements.txt`：Python 套件清單。
