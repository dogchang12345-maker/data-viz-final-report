import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from preprocess import load_and_preprocess_data

# --- 1. 頁面設定 ---
st.set_page_config(
    page_title="影視數據與奧斯卡密碼",
    page_icon="🎬",
    layout="wide",
)

# --- 2. 載入前處理後資料 ---
try:
    movies_df, finance_df, _ = load_and_preprocess_data(
        "tmdb_5000_movies.csv",
        "the_oscar_award.csv",
    )
except FileNotFoundError as e:
    st.error(f"找不到資料檔案：{e}。請確認 CSV 檔案與 app.py 在同一資料夾。")
    st.stop()

# --- 3. 側邊欄：全域互動篩選器 ---
st.sidebar.header("🎛️ 全域篩選條件")

valid_years = movies_df["release_year"].dropna()
min_yr = int(valid_years.min()) if not valid_years.empty else 1920
max_yr = int(valid_years.max()) if not valid_years.empty else 2017

default_filters = {
    "filter_year_range": (max(1970, min_yr), max_yr),
    "filter_genres": [],
    "filter_months": [],
    "filter_min_votes": 100,
    "filter_oscar": "全部電影",
}

for k, v in default_filters.items():
    if k not in st.session_state:
        st.session_state[k] = v.copy() if isinstance(v, list) else v


def reset_filters():
    for k, v in default_filters.items():
        st.session_state[k] = v.copy() if isinstance(v, list) else v


year_range = st.sidebar.slider(
    "上映年份區間",
    min_value=min_yr,
    max_value=max_yr,
    key="filter_year_range",
)

all_genres = sorted(
    [g for g in movies_df["primary_genre"].dropna().unique() if g != "Unknown"]
)
selected_genres = st.sidebar.multiselect(
    "主要電影類型（留空代表全部類型）",
    options=all_genres,
    key="filter_genres",
)

selected_months = st.sidebar.multiselect(
    "上映月份（留空代表 1～12 月全選）",
    options=list(range(1, 13)),
    format_func=lambda m: f"{m} 月",
    key="filter_months",
)

min_votes = st.sidebar.number_input(
    "最低評分人數門檻（vote_count ≥）",
    min_value=0,
    max_value=5000,
    step=50,
    key="filter_min_votes",
)

oscar_filter = st.sidebar.radio(
    "奧斯卡得獎篩選",
    options=["全部電影", "僅看奧斯卡得獎片", "僅看未獲奧斯卡獎"],
    key="filter_oscar",
)

# 重設篩選條件
st.sidebar.button("🔄 重設篩選條件", on_click=reset_filters)


def apply_filters(df: pd.DataFrame) -> pd.DataFrame:
    """套用側邊欄全域篩選條件。"""
    out = df.copy()
    out = out[
        out["release_year"].notna()
        & (out["release_year"] >= year_range[0])
        & (out["release_year"] <= year_range[1])
    ]
    if selected_genres:
        out = out[out["primary_genre"].isin(selected_genres)]
    if selected_months:
        out = out[out["release_month"].isin(selected_months)]
    out = out[out["vote_count"] >= min_votes]

    if oscar_filter == "僅看奧斯卡得獎片":
        out = out[out["has_oscar_win"]]
    elif oscar_filter == "僅看未獲奧斯卡獎":
        out = out[~out["has_oscar_win"]]
    return out


filtered_movies = apply_filters(movies_df)
filtered_finance = apply_filters(finance_df)

# --- 4. 標題與頂部 KPI 卡片列 ---
st.title("🎬 影視數據與奧斯卡密碼")
st.caption("電影票房、大眾評分與奧斯卡獲獎表現間的關聯與趨勢")

k1, k2, k3, k4 = st.columns(4)
k1.metric("篩選後電影數", f"{len(filtered_movies):,}")
k2.metric("有效預算/票房電影數", f"{len(filtered_finance):,}")
avg_vote = filtered_movies["vote_average"].mean()
k3.metric("平均評分（vote_average）", f"{avg_vote:.2f}" if pd.notna(avg_vote) else "N/A")
win_rate = (
    filtered_movies["has_oscar_win"].mean() * 100
    if len(filtered_movies) > 0
    else 0.0
)
k4.metric("奧斯卡得獎比例", f"{win_rate:.1f}%")

st.divider()

# --- 5. 主畫面分頁 ---
tab_charts, tab_quadrant, tab_single = st.tabs(
    [
        "📈 趨勢與奧斯卡視覺探索",
        "🧭 四象限片單探索器",
        "🔎 單部電影檢視",
    ]
)

# ==============================================================================
# 分頁 1：整合後的視覺探索（拆成兩個子分頁，避免一次塞滿 7 張圖）
# ==============================================================================
with tab_charts:
    sub_tab1, sub_tab2 = st.tabs(
        [
            "票房、口碑、類型與年代趨勢",
            "檔期分佈、奪獎矩陣與代表片單",
        ]
    )

    # --- 子分頁 1A：散點圖、長條圖、折線圖、區域圖 ---
    with sub_tab1:
        # [圖表 1] 散點圖
        st.markdown("### 票房／預算與平均評分的關聯")
        c_opt1, c_opt2 = st.columns(2)
        x_metric = c_opt1.selectbox(
            "選擇 X 軸財務指標",
            options=["revenue", "budget"],
            format_func=lambda s: "票房（revenue）" if s == "revenue" else "預算（budget）",
            key="scatter_x",
        )
        use_log_x = c_opt2.checkbox("X 軸使用 Log10 轉換", value=True)

        scatter_df = filtered_finance.dropna(subset=[x_metric, "vote_average"]).copy()
        scatter_df = scatter_df[scatter_df[x_metric] > 0]
        if not scatter_df.empty:
            if use_log_x:
                scatter_df["x_plot"] = np.log10(scatter_df[x_metric])
                x_label_txt = f"log10({x_metric})"
            else:
                scatter_df["x_plot"] = scatter_df[x_metric]
                x_label_txt = x_metric

            scatter_df["oscar_group"] = np.where(
                scatter_df["has_oscar_win"], "奧斯卡得獎片", "未獲奧斯卡獎"
            )
            scatter_df["point_size"] = np.clip(scatter_df["vote_count"] / 25, 10, 300)
            st.scatter_chart(
                scatter_df,
                x="x_plot",
                y="vote_average",
                color="oscar_group",
                size="point_size",
                x_label=x_label_txt,
                y_label="平均評分（vote_average）",
            )
        else:
            st.info("目前篩選條件下沒有符合的財務資料可繪製此圖。")

        with st.expander("💡 圖表觀察結論"):
            st.write(
                "高票房或高預算並不必然等同高分，中高票房區間仍可見評分偏低的商業片；"
                "相較之下，奧斯卡得獎片多集中在中高評分區間，顯示獎項表現與大眾口碑重疊度較高。"
            )

        st.divider()

        # [圖表 2] 長條圖
        st.markdown("### 各電影類型的吸金力與奧斯卡得獎率")
        col_b1, col_b2 = st.columns(2)

        with col_b1:
            bar_stack = st.selectbox(
                "長條堆疊樣式",
                options=[False, True],
                format_func=lambda v: "並排顯示" if not v else "堆疊顯示",
                key="bar_stack_1",
            )
            if not filtered_finance.empty:
                genre_fin = (
                    filtered_finance[filtered_finance["primary_genre"] != "Unknown"]
                    .groupby("primary_genre", as_index=False)
                    .agg(
                        avg_revenue_M=("revenue", lambda s: s.mean() / 1e6),
                        median_roi=("roi", "median"),
                    )
                    .sort_values("avg_revenue_M", ascending=False)
                    .head(10)
                )
                st.bar_chart(
                    genre_fin,
                    x="primary_genre",
                    y=["avg_revenue_M", "median_roi"],
                    x_label="電影類型",
                    y_label="平均票房（百萬美元）/ 中位數 ROI",
                    stack=bar_stack,
                )
            else:
                st.info("無符合條件的財務資料。")

        with col_b2:
            st.write("各類型奧斯卡得獎率（%，至少 5 部電影）")
            if not filtered_movies.empty:
                genre_osc = (
                    filtered_movies[filtered_movies["primary_genre"] != "Unknown"]
                    .groupby("primary_genre", as_index=False)
                    .agg(
                        win_rate_pct=("has_oscar_win", lambda s: s.mean() * 100),
                        movie_count=("id", "count"),
                    )
                )
                genre_osc = (
                    genre_osc[genre_osc["movie_count"] >= 5]
                    .sort_values("win_rate_pct", ascending=False)
                    .head(10)
                )
                st.bar_chart(
                    genre_osc,
                    x="primary_genre",
                    y="win_rate_pct",
                    x_label="電影類型",
                    y_label="奧斯卡得獎率（%）",
                )
            else:
                st.info("無符合條件的電影資料。")

        with st.expander("💡 圖表觀察結論"):
            st.write(
                "冒險、動畫、動作等類型在平均票房表現突出，但奧斯卡得獎率未必最高；"
                "劇情、歷史或傳記類在獎季中更容易取得較高的得獎比例，反映商業吸金與獎項偏好存在分工。"
            )

        st.divider()

        # [圖表 3] 折線圖
        st.markdown("### 歷年平均片長與平均評分走勢")
        line_target = st.radio(
            "選擇折線圖指標",
            options=["runtime", "vote_average"],
            format_func=lambda s: "平均片長（分鐘）" if s == "runtime" else "平均評分（0~10）",
            horizontal=True,
            key="line_metric",
        )
        line_src = filtered_movies.dropna(subset=["release_year", line_target]).copy()
        line_src["release_year"] = line_src["release_year"].astype(int)

        if not line_src.empty:
            all_yr = (
                line_src.groupby("release_year", as_index=False)[line_target]
                .mean()
                .rename(columns={line_target: "全體篩選電影"})
            )
            win_yr = (
                line_src[line_src["has_oscar_win"]]
                .groupby("release_year", as_index=False)[line_target]
                .mean()
                .rename(columns={line_target: "奧斯卡得獎片"})
            )
            line_df = (
                pd.merge(all_yr, win_yr, on="release_year", how="left")
                .sort_values("release_year")
            )
            st.line_chart(
                line_df,
                x="release_year",
                y=["全體篩選電影", "奧斯卡得獎片"],
                color=["#1f77b4", "#e15759"],
            )
        else:
            st.info("無足夠年份資料可繪製折線圖。")

        with st.expander("💡 圖表觀察結論"):
            st.write(
                "奧斯卡得獎片的平均片長在多數年份高於一般電影，顯示長篇敘事或史詩題材在獎項評選中較具優勢；"
                "整體平均評分則在各年代維持相對穩定區間。"
            )

        st.divider()

        # [圖表 4] 區域圖
        st.markdown("### 歷年得獎片與未得獎片數量消長")
        area_stack = st.selectbox(
            "選擇區域圖堆疊樣式",
            options=["layered", "center", "normalize"],
            key="area_stack_style",
        )
        area_src = filtered_movies.dropna(subset=["release_year"]).copy()
        area_src["release_year"] = area_src["release_year"].astype(int)
        if not area_src.empty:
            area_df = (
                area_src.assign(
                    win_label=np.where(area_src["has_oscar_win"], "得獎片", "未得獎片")
                )
                .groupby(["release_year", "win_label"])
                .size()
                .unstack(fill_value=0)
                .reset_index()
                .sort_values("release_year")
            )
            for col_name in ["得獎片", "未得獎片"]:
                if col_name not in area_df.columns:
                    area_df[col_name] = 0
            st.area_chart(
                area_df,
                x="release_year",
                y=["未得獎片", "得獎片"],
                color=["#76b7b2", "#f28e2b"],
                stack=area_stack,
            )
        else:
            st.info("無足夠年份資料可繪製區域圖。")

        with st.expander("💡 圖表觀察結論"):
            st.write(
                "隨著電影產量在近數十年增加，未得獎片數量明顯擴張，而得獎片佔比維持在相對少數的菁英比例；"
                "切換為 normalize 比例模式可更清楚看出各年代得獎片佔比變化。"
            )

    # --- 子分頁 1B：小提琴圖、熱力圖、排行榜表格 ---
    with sub_tab2:
        # [圖表 5 - 課外新圖表 1] 小提琴圖（標題已精簡，移除圖表種類字眼）
        st.markdown("### 上映月份與得獎狀態的票房／評分分佈")
        v_col1, v_col2 = st.columns(2)
        violin_group = v_col1.selectbox(
            "分組依據",
            options=["release_month", "has_oscar_win"],
            format_func=lambda s: "上映月份（1～12 月）" if s == "release_month" else "是否獲奧斯卡獎",
            key="violin_group",
        )
        violin_metric = v_col2.selectbox(
            "檢視數值",
            options=["log10_revenue", "vote_average"],
            format_func=lambda s: "票房 log10(revenue)" if s == "log10_revenue" else "平均評分（vote_average）",
            key="violin_metric",
        )

        violin_src = (
            filtered_finance.copy()
            if violin_metric == "log10_revenue"
            else filtered_movies.copy()
        )
        violin_src = violin_src.dropna(subset=[violin_group, violin_metric])

        if violin_group == "release_month":
            violin_src["group_label"] = (
                violin_src["release_month"].astype(int).astype(str) + "月"
            )
            order_list = [f"{m}月" for m in range(1, 13)]
        else:
            violin_src["group_label"] = np.where(
                violin_src["has_oscar_win"], "奧斯卡得獎片", "未獲奧斯卡獎"
            )
            order_list = ["未獲奧斯卡獎", "奧斯卡得獎片"]

        if not violin_src.empty:
            fig_violin = px.violin(
                violin_src,
                x="group_label",
                y=violin_metric,
                color="group_label",
                box=True,
                points="outliers",
                category_orders={"group_label": order_list},
                labels={
                    "group_label": "分組",
                    "log10_revenue": "log10(票房)",
                    "vote_average": "平均評分",
                },
            )
            fig_violin.update_layout(showlegend=False, height=440)
            st.plotly_chart(fig_violin, use_container_width=True)
        else:
            st.info("無足夠資料繪製此圖。")

        with st.expander("💡 圖表觀察結論"):
            st.write(
                "分佈輪廓搭配箱型中位數能看出部分檔期或得獎群體的集中區間與高分／高票房尾巴；"
                "相較單看平均值，更能辨識是否由少數極端爆款拉抬整體表現。"
            )

        st.divider()

        # [圖表 6 - 課外新圖表 2] 熱力圖
        st.markdown("### 「上映月份 × 主要類型」的賣座與奪獎公式矩陣")
        heat_metric = st.selectbox(
            "矩陣顏色代表指標",
            options=["win_rate", "avg_revenue_m"],
            format_func=lambda s: "奧斯卡得獎率" if s == "win_rate" else "平均票房（百萬美元）",
            key="heat_metric",
        )

        if heat_metric == "win_rate":
            heat_src = filtered_movies[filtered_movies["primary_genre"] != "Unknown"].dropna(
                subset=["release_month"]
            ).copy()
            heat_src["release_month"] = heat_src["release_month"].astype(int)
            top_g = heat_src["primary_genre"].value_counts().head(10).index
            heat_src = heat_src[heat_src["primary_genre"].isin(top_g)]
            pivot_df = heat_src.pivot_table(
                index="primary_genre",
                columns="release_month",
                values="has_oscar_win",
                aggfunc="mean",
            )
            color_scale = "YlOrRd"
            z_title = "得獎率"
        else:
            heat_src = filtered_finance[filtered_finance["primary_genre"] != "Unknown"].dropna(
                subset=["release_month", "revenue"]
            ).copy()
            heat_src["release_month"] = heat_src["release_month"].astype(int)
            heat_src["rev_m"] = heat_src["revenue"] / 1e6
            top_g = heat_src["primary_genre"].value_counts().head(10).index
            heat_src = heat_src[heat_src["primary_genre"].isin(top_g)]
            pivot_df = heat_src.pivot_table(
                index="primary_genre",
                columns="release_month",
                values="rev_m",
                aggfunc="mean",
            )
            color_scale = "Blues"
            z_title = "平均票房(M)"

        if not pivot_df.empty:
            pivot_df = pivot_df.reindex(columns=list(range(1, 13)))
            fig_heat = px.imshow(
                pivot_df,
                labels=dict(x="上映月份", y="主要電影類型", color=z_title),
                x=[f"{m}月" for m in range(1, 13)],
                y=pivot_df.index,
                color_continuous_scale=color_scale,
                aspect="auto",
                text_auto=".2f",
            )
            fig_heat.update_layout(height=450)
            st.plotly_chart(fig_heat, use_container_width=True)
        else:
            st.info("無足夠資料繪製此圖。")

        with st.expander("💡 圖表觀察結論"):
            st.write(
                "高票房熱點常出現在暑期或熱門商業檔期，而奧斯卡得獎率較高的組合則偏向特定類型與年末衝獎時段，"
                "顯示「賣座檔期」與「奪獎檔期」並不完全重疊。"
            )

        st.divider()

        # [圖表 7] 排行榜表格
        st.markdown("### 高票房低口碑與奧斯卡大贏家清單")
        table_mode = st.selectbox(
            "選擇清單類型",
            options=["高票房但低評分 Top 15", "奧斯卡得獎數最多 Top 15"],
            key="table_mode",
        )
        if table_mode == "高票房但低評分 Top 15":
            sub = filtered_finance.sort_values(
                ["revenue", "vote_average"], ascending=[False, True]
            ).head(15)
        else:
            sub = filtered_movies.sort_values(
                ["oscar_win_count", "vote_average"], ascending=[False, False]
            ).head(15)

        show_cols = [
            "title",
            "release_year",
            "primary_genre",
            "budget",
            "revenue",
            "vote_average",
            "vote_count",
            "oscar_win_count",
        ]
        avail_cols = [c for c in show_cols if c in sub.columns]
        table_df = sub[avail_cols].rename(
            columns={
                "title": "電影名稱",
                "release_year": "上映年份",
                "primary_genre": "主要類型",
                "budget": "製作預算（美元）",
                "revenue": "全球票房（美元）",
                "vote_average": "平均評分（滿分 10）",
                "vote_count": "評分人數",
                "oscar_win_count": "奧斯卡得獎數",
            }
        ).reset_index(drop=True)
        table_df.index = table_df.index + 1
        st.dataframe(table_df, use_container_width=True)

        with st.expander("💡 圖表觀察結論"):
            st.write(
                "透過具體片單對照，可以快速找出「票房亮眼但評分偏低」的爭議商業片，"
                "以及橫掃多座獎項的奧斯卡代表作，方便搭配實際案例做延伸解讀。"
            )


# ==============================================================================
# 分頁 2：四象限片單探索器（拉桿 + 精準數值輸入框雙向同步）
# ==============================================================================
with tab_quadrant:
    st.subheader("「高票房爛片／叫好不叫座」四象限探索器")

    if not filtered_finance.empty:
        default_rev_m = float(max(1, round(filtered_finance["revenue"].median() / 1e6)))
        default_vote = float(round(filtered_finance["vote_average"].median(), 1))

        # 初始化 session_state 讓滑桿與數值輸入框保持同步
        if "rev_thresh_val" not in st.session_state:
            st.session_state.rev_thresh_val = default_rev_m
        if "vote_thresh_val" not in st.session_state:
            st.session_state.vote_thresh_val = default_vote

        def _sync_rev_from_slider():
            st.session_state.rev_thresh_num = float(st.session_state.rev_thresh_slider)
            st.session_state.rev_thresh_val = float(st.session_state.rev_thresh_slider)

        def _sync_rev_from_num():
            val = float(np.clip(st.session_state.rev_thresh_num, 0.0, 2000.0))
            st.session_state.rev_thresh_val = val
            st.session_state.rev_thresh_slider = float(np.clip(val, 1.0, 500.0))

        def _sync_vote_from_slider():
            st.session_state.vote_thresh_num = float(st.session_state.vote_thresh_slider)
            st.session_state.vote_thresh_val = float(st.session_state.vote_thresh_slider)

        def _sync_vote_from_num():
            val = float(np.clip(st.session_state.vote_thresh_num, 0.0, 10.0))
            st.session_state.vote_thresh_val = val
            st.session_state.vote_thresh_slider = float(np.clip(val, 1.0, 9.0))

        if "rev_thresh_slider" not in st.session_state:
            st.session_state.rev_thresh_slider = float(
                np.clip(st.session_state.rev_thresh_val, 1.0, 500.0)
            )
        if "rev_thresh_num" not in st.session_state:
            st.session_state.rev_thresh_num = float(st.session_state.rev_thresh_val)

        if "vote_thresh_slider" not in st.session_state:
            st.session_state.vote_thresh_slider = float(
                np.clip(st.session_state.vote_thresh_val, 1.0, 9.0)
            )
        if "vote_thresh_num" not in st.session_state:
            st.session_state.vote_thresh_num = float(st.session_state.vote_thresh_val)

        q1, q2 = st.columns(2)

        with q1:
            st.markdown("**高票房門檻（百萬美元）**")
            s_col, n_col = st.columns([2, 1])
            s_col.slider(
                "高票房拉桿",
                min_value=1.0,
                max_value=500.0,
                step=1.0,
                key="rev_thresh_slider",
                on_change=_sync_rev_from_slider,
                label_visibility="collapsed",
            )
            n_col.number_input(
                "精準票房（百萬美元）",
                min_value=0.0,
                max_value=2000.0,
                step=0.5,
                key="rev_thresh_num",
                on_change=_sync_rev_from_num,
            )

        with q2:
            st.markdown("**高口碑平均評分門檻**")
            vs_col, vn_col = st.columns([2, 1])
            vs_col.slider(
                "高口碑拉桿",
                min_value=1.0,
                max_value=9.0,
                step=0.1,
                key="vote_thresh_slider",
                on_change=_sync_vote_from_slider,
                label_visibility="collapsed",
            )
            vn_col.number_input(
                "精準評分門檻",
                min_value=0.0,
                max_value=10.0,
                step=0.05,
                key="vote_thresh_num",
                on_change=_sync_vote_from_num,
            )

        rev_cut = st.session_state.rev_thresh_val * 1e6
        vote_cut = st.session_state.vote_thresh_val

        q_df = filtered_finance.copy()
        q_df["custom_quadrant"] = np.select(
            [
                (q_df["revenue"] >= rev_cut) & (q_df["vote_average"] >= vote_cut),
                (q_df["revenue"] >= rev_cut) & (q_df["vote_average"] < vote_cut),
                (q_df["revenue"] < rev_cut) & (q_df["vote_average"] >= vote_cut),
            ],
            [
                "高票房 × 高口碑",
                "高票房 × 低口碑",
                "低票房 × 高口碑",
            ],
            default="低票房 × 低口碑",
        )

        chosen_quad = st.selectbox(
            "挑選想檢視的象限清單",
            options=[
                "高票房 × 低口碑",
                "高票房 × 高口碑",
                "低票房 × 高口碑",
                "低票房 × 低口碑",
            ],
        )
        q_sub = q_df[q_df["custom_quadrant"] == chosen_quad].sort_values(
            "revenue", ascending=False
        )
        st.write(
            f"目前門檻（票房 ≥ **{st.session_state.rev_thresh_val:g}M**、評分 ≥ **{vote_cut:g}**）下，"
            f"**{chosen_quad}** 共有 **{len(q_sub)}** 部電影："
        )
        st.dataframe(
            q_sub[
                [
                    "title",
                    "release_year",
                    "primary_genre",
                    "revenue",
                    "vote_average",
                    "roi",
                    "has_oscar_win",
                ]
            ].reset_index(drop=True),
            use_container_width=True,
        )
    else:
        st.info("目前篩選條件下沒有財務資料。")


# ==============================================================================
# 分頁 3：單部電影體檢（已移除前處理/假設備忘區塊，留給簡報）
# ==============================================================================
with tab_single:
    st.subheader("單部電影檢視")

    selectable = filtered_movies.dropna(subset=["title"]).sort_values( # sort_value，排序A到Z，年份由新到舊
        ["title", "release_year"], ascending=[True, False] # dropna subset=["title"] to avoid NaN titles，把沒電影名稱的電影刪掉
    )
    if not selectable.empty:  #先檢查資料是不是空的，空的話直接跳到最後一行else顯示無資料
        label_map = {
            r["id"]: ( #以ID當選項，避免同名
                f"{r['title']} ({int(r['release_year'])})" #讀ID做成字典
                if pd.notna(r["release_year"]) #檢查有沒有上映年分，notna是指沒有缺失值的意思
                else str(r["title"]) #沒有的話只寫片名
            )
            for _, r in selectable.iterrows()
        }
        picked_id = st.selectbox(
            "選擇或搜尋一部電影進行檢視",
            options=list(label_map.keys()), #設定選單背後實際代表的值是電影的 id
            format_func=lambda mid: label_map[mid], #把選項的 id(這裡用mid代表)拿去 label_map 對照表查出對應的『片名 (年份)』顯示在畫面上」。
        )

        #拿ID去找表格，用iloc取第一筆
        row = selectable[selectable["id"] == picked_id].iloc[0]
        # 用m1,m2,m3,m4四個欄位顯示四個指標
        # .metric，內建排版城卡面樣式
        m1, m2, m3, m4 = st.columns(4)
        m1.metric(
            "上映年份",
            int(row["release_year"]) if pd.notna(row["release_year"]) else "N/A",
        ) #把年份轉整數，沒有的話顯示N/A
        m2.metric(
            "平均評分",
            f"{row['vote_average']:.1f}" if pd.notna(row["vote_average"]) else "N/A",
        ) #小數點到第一位
        m3.metric(
            "全球票房",
            f"${row['revenue']:,.0f}" #加上千分位逗號
            if pd.notna(row["revenue"]) and row["revenue"] > 0 #撿柴資料要大於0
            else "未公開/0",
        )
        m4.metric("奧斯卡得獎數", f"{int(row['oscar_win_count'])} 座") #在後面加上單位"座"

        st.write("**電影類型：**", row["all_genres_str"])
        st.write("**奧斯卡入圍／得獎類別：**", row["oscar_categories"])
        overview = row.get("overview")#取得劇情簡介，沒有的話回傳空值
        if pd.notna(overview) and str(overview).strip():#第一關 pd.notna(overview) 確認它不是系統空值；第二關 str(overview).strip() 會把文字前後的空白鍵、換行符號都清掉，確認裡面「真的有文字」，而不是只有一串空白鍵。確認有內容才印出簡介，否則顯示 "無資料"。
            st.write("**劇情簡介：**", overview)
        else:
            st.write("**劇情簡介：**", "無資料") #**是粗體
    else:
        st.info("目前沒有可選擇的電影。") #沒有符合的資料
