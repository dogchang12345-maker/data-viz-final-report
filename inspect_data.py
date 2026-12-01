import pandas as pd

# 若前處理函式寫在 app.py 中，可直接匯入（注意：若 app.py 頂層有執行 st.* 程式碼，建議先另存成 preprocess.py）
from preprocess import load_and_preprocess_data

# 因為在終端機直接跑沒有 Streamlit runtime，先用 .__wrapped__ 呼叫底層函式
movies_df, finance_df, oscar_agg = load_and_preprocess_data.__wrapped__(
    "tmdb_5000_movies.csv",
    "the_oscar_award.csv",
)

print("=== 1. 資料筆數與欄位總覽 ===")
print("movies_df shape:", movies_df.shape)
print("finance_df shape:", finance_df.shape)
print("oscar_agg shape:", oscar_agg.shape)
print("\n欄位與型別：")
print(movies_df.dtypes)

print("\n=== 2. 關鍵欄位缺失值統計（前 15 名）===")
key_cols = [
    "title",
    "release_year",
    "release_month",
    "primary_genre",
    "budget",
    "revenue",
    "roi",
    "vote_average",
    "vote_count",
    "has_oscar_nom",
    "has_oscar_win",
    "oscar_win_count",
]
print(movies_df[key_cols].isna().sum())

print("\n=== 3. 數值欄位摘要（含 50% 中位數與最大最小值）===")
print(finance_df[["budget", "revenue", "roi", "runtime", "vote_average", "vote_count"]].describe().T[["count", "mean", "50%", "min", "max"]])

print("\n=== 4. 奧斯卡配對與四象限分佈 ===")
print("是否獲奧斯卡分佈：")
print(movies_df["has_oscar_win"].value_counts(dropna=False))
print("\n四象限分佈（finance_df）：")
print(finance_df["quadrant"].value_counts(dropna=False))
print("\n前 10 大主要類型（primary_genre）：")
print(movies_df["primary_genre"].value_counts().head(10))

print("\n=== 5. 抽查：有得奧斯卡的電影前 15 筆 ===")
won_movies = movies_df[movies_df["has_oscar_win"]].sort_values("oscar_win_count", ascending=False)
print(
    won_movies[["title", "release_year", "primary_genre", "vote_average", "oscar_win_count", "oscar_categories"]]
    .head(15)
    .to_string(index=False)
)

# 6. 另存成乾淨 CSV 方便用 Excel / 編輯器打開肉眼檢查
movies_cols = [c for c in key_cols + ["primary_country", "profit"] if c in movies_df.columns]
finance_cols = [c for c in key_cols + ["primary_country", "quadrant", "profit"] if c in finance_df.columns]

movies_df[movies_cols].to_csv("debug_movies_merged.csv", index=False, encoding="utf-8-sig")
finance_df[finance_cols].to_csv("debug_finance_clean.csv", index=False, encoding="utf-8-sig")
print("\n已匯出 debug_movies_merged.csv 與 debug_finance_clean.csv")