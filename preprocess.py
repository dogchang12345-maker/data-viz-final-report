import ast
import json
import re
import numpy as np
import pandas as pd

try:
    import streamlit as st

    cache_data = st.cache_data
except Exception:
    # 若在非 Streamlit 環境執行，提供透明直通的裝飾器
    def cache_data(*args, **kwargs):
        def decorator(func):
            return func

        if args and callable(args[0]) and len(args) == 1 and not kwargs:
            return args[0]
        return decorator


def normalize_title(text: object) -> str:
    """將片名轉小寫、移除標點與多餘空白，作為跨資料表比對鍵。"""
    if pd.isna(text):
        return ""
    s = str(text).lower().strip()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def parse_json_names(raw_val: object, key_name: str = "name") -> list[str]:
    """解析 TMDB 欄位中的 JSON 陣列或 Python list 字串，取出指定欄位清單。"""
    if pd.isna(raw_val) or str(raw_val).strip() == "":
        return []
    if isinstance(raw_val, list):
        items = raw_val
    else:
        try:
            items = json.loads(str(raw_val))
        except Exception:
            try:
                items = ast.literal_eval(str(raw_val))
            except Exception:
                return []
    if not isinstance(items, list):
        return []
    result = []
    for item in items:
        if isinstance(item, dict) and key_name in item and item[key_name]:
            result.append(str(item[key_name]).strip())
    return result


def classify_quadrant(row: pd.Series, rev_median: float, vote_median: float) -> str:
    """依票房與平均評分中位數，將電影分為四象限。"""
    if pd.isna(row["revenue"]) or row["revenue"] <= 0 or pd.isna(row["vote_average"]):
        return "資料不足"
    high_rev = row["revenue"] >= rev_median
    high_vote = row["vote_average"] >= vote_median
    if high_rev and high_vote:
        return "高票房 × 高口碑（賣座又叫好）"
    if high_rev and not high_vote:
        return "高票房 × 低口碑（商業爽片/爛片疑雲）"
    if not high_rev and high_vote:
        return "低票房 × 高口碑（叫好不叫座）"
    return "低票房 × 低口碑"


@cache_data(show_spinner="正在進行資料前處理與奧斯卡資料合併...")
def load_and_preprocess_data(
    movies_path: str = "tmdb_5000_movies.csv",
    oscar_path: str = "the_oscar_award.csv",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    回傳：
    1. movies_df: 完整合併後的電影主表
    2. finance_df: 排除 budget<=0 或 revenue<=0 假零值的子表
    3. oscar_agg: 彙整後的奧斯卡資料表
    """
    movies = pd.read_csv(movies_path)
    oscar = pd.read_csv(oscar_path)

    movies = movies.drop_duplicates(subset=["id"]).copy()
    movies["title"] = movies["title"].fillna(movies["original_title"]).fillna("Unknown Title")
    movies["release_date_dt"] = pd.to_datetime(movies["release_date"], errors="coerce")
    movies["release_year"] = movies["release_date_dt"].dt.year
    movies["release_month"] = movies["release_date_dt"].dt.month
    movies["release_quarter"] = movies["release_date_dt"].dt.quarter

    for col in ["budget", "revenue", "runtime", "popularity", "vote_average", "vote_count"]:
        if col in movies.columns:
            movies[col] = pd.to_numeric(movies[col], errors="coerce")

    movies.loc[movies["runtime"] <= 0, "runtime"] = np.nan

    genre_lists = movies["genres"].apply(lambda x: parse_json_names(x, "name"))
    country_lists = movies["production_countries"].apply(lambda x: parse_json_names(x, "name"))

    movies["genres_list"] = genre_lists
    movies["primary_genre"] = genre_lists.apply(lambda lst: lst[0] if len(lst) > 0 else "Unknown")
    movies["all_genres_str"] = genre_lists.apply(lambda lst: ", ".join(lst) if len(lst) > 0 else "Unknown")

    movies["countries_list"] = country_lists
    movies["primary_country"] = country_lists.apply(lambda lst: lst[0] if len(lst) > 0 else "Unknown")

    movies["norm_title"] = movies["title"].apply(normalize_title)
    movies["match_key"] = (
        movies["norm_title"] + "_" + movies["release_year"].fillna(-1).astype(int).astype(str)
    )

    oscar_clean = oscar.copy()
    if "film" in oscar_clean.columns:
        oscar_clean["norm_title"] = oscar_clean["film"].apply(normalize_title)
    else:
        oscar_clean["norm_title"] = ""

    if "year_film" in oscar_clean.columns:
        oscar_clean["year_film_num"] = pd.to_numeric(oscar_clean["year_film"], errors="coerce")
    elif "year_ceremony" in oscar_clean.columns:
        oscar_clean["year_film_num"] = pd.to_numeric(oscar_clean["year_ceremony"], errors="coerce") - 1
    else:
        oscar_clean["year_film_num"] = np.nan

    if "winner" in oscar_clean.columns:
        if oscar_clean["winner"].dtype == bool:
            oscar_clean["is_winner"] = oscar_clean["winner"]
        else:
            oscar_clean["is_winner"] = (
                oscar_clean["winner"].astype(str).str.strip().str.lower().isin(["true", "1", "yes"])
            )
    else:
        oscar_clean["is_winner"] = False

    oscar_clean["match_key"] = (
        oscar_clean["norm_title"]
        + "_"
        + oscar_clean["year_film_num"].fillna(-1).astype(int).astype(str)
    )

    oscar_valid = oscar_clean[oscar_clean["norm_title"] != ""].copy()
    oscar_agg = (
        oscar_valid.groupby("match_key", as_index=False)
        .agg(
            oscar_nom_count=("category", "count"),
            oscar_win_count=("is_winner", "sum"),
            oscar_categories=("category", lambda s: " | ".join(sorted(set(s.dropna().astype(str))))),
        )
    )
    oscar_agg["oscar_win_count"] = oscar_agg["oscar_win_count"].astype(int)
    oscar_agg["has_oscar_nom"] = oscar_agg["oscar_nom_count"] > 0
    oscar_agg["has_oscar_win"] = oscar_agg["oscar_win_count"] > 0

    merged = pd.merge(movies, oscar_agg, on="match_key", how="left")
    merged["oscar_nom_count"] = merged["oscar_nom_count"].fillna(0).astype(int)
    merged["oscar_win_count"] = merged["oscar_win_count"].fillna(0).astype(int)
    merged["has_oscar_nom"] = merged["has_oscar_nom"].fillna(False).astype(bool)
    merged["has_oscar_win"] = merged["has_oscar_win"].fillna(False).astype(bool)
    merged["oscar_categories"] = merged["oscar_categories"].fillna("無入圍紀錄")

    finance_df = merged[(merged["budget"] > 0) & (merged["revenue"] > 0)].copy()
    finance_df["profit"] = finance_df["revenue"] - finance_df["budget"]
    finance_df["roi"] = (finance_df["revenue"] - finance_df["budget"]) / finance_df["budget"]
    finance_df["rev_budget_ratio"] = finance_df["revenue"] / finance_df["budget"]
    finance_df["log10_budget"] = np.log10(finance_df["budget"])
    finance_df["log10_revenue"] = np.log10(finance_df["revenue"])

    rev_med = finance_df["revenue"].median() if not finance_df.empty else 0.0
    vote_med = finance_df["vote_average"].median() if not finance_df.empty else 0.0
    finance_df["quadrant"] = finance_df.apply(
        lambda r: classify_quadrant(r, rev_med, vote_med), axis=1
    )

    merged["profit"] = merged["revenue"] - merged["budget"]
    merged.loc[(merged["budget"] <= 0) | (merged["revenue"] <= 0), "profit"] = np.nan
    merged["roi"] = np.where(
        (merged["budget"] > 0) & (merged["revenue"] > 0),
        (merged["revenue"] - merged["budget"]) / merged["budget"],
        np.nan,
    )

    return merged, finance_df, oscar_agg