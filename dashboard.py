import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from io import StringIO
import datetime

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="DataLens Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Space+Grotesk:wght@400;600;700&display=swap');

/* Global */
html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

/* Hide default Streamlit header */
#MainMenu, footer, header { visibility: hidden; }

/* Background */
.stApp {
    background: #0f1117;
    color: #e2e8f0;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background: #161b27 !important;
    border-right: 1px solid #1e2535;
}
[data-testid="stSidebar"] .stMarkdown h1,
[data-testid="stSidebar"] .stMarkdown h2,
[data-testid="stSidebar"] .stMarkdown h3 {
    color: #a78bfa !important;
    font-family: 'Space Grotesk', sans-serif;
}

/* Page title */
.page-title {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 2.2rem;
    font-weight: 700;
    background: linear-gradient(135deg, #a78bfa 0%, #60a5fa 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    margin-bottom: 0;
    line-height: 1.2;
}
.page-subtitle {
    color: #64748b;
    font-size: 0.95rem;
    font-weight: 400;
    margin-top: 4px;
    margin-bottom: 1.5rem;
}

/* KPI cards */
.kpi-row { display: flex; gap: 1rem; margin-bottom: 1.5rem; flex-wrap: wrap; }
.kpi-card {
    flex: 1;
    min-width: 160px;
    background: #161b27;
    border: 1px solid #1e2535;
    border-radius: 12px;
    padding: 1.1rem 1.4rem;
    position: relative;
    overflow: hidden;
}
.kpi-card::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 3px;
    background: linear-gradient(90deg, #a78bfa, #60a5fa);
}
.kpi-label { font-size: 0.72rem; font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase; color: #64748b; }
.kpi-value { font-family: 'Space Grotesk', sans-serif; font-size: 1.9rem; font-weight: 700; color: #e2e8f0; line-height: 1.1; margin: 4px 0 2px; }
.kpi-delta-up   { font-size: 0.78rem; color: #34d399; }
.kpi-delta-down { font-size: 0.78rem; color: #f87171; }
.kpi-delta-neu  { font-size: 0.78rem; color: #94a3b8; }

/* Section headings */
.section-heading {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 1rem;
    font-weight: 600;
    color: #cbd5e1;
    letter-spacing: 0.02em;
    text-transform: uppercase;
    margin: 1.6rem 0 0.8rem;
    padding-bottom: 6px;
    border-bottom: 1px solid #1e2535;
}

/* Chart containers */
.chart-wrap {
    background: #161b27;
    border: 1px solid #1e2535;
    border-radius: 12px;
    padding: 1rem;
}

/* Divider */
hr { border-color: #1e2535; }

/* Tabs */
[data-baseweb="tab-list"] {
    background: #161b27 !important;
    border-radius: 8px;
    gap: 4px;
}
[data-baseweb="tab"] {
    color: #64748b !important;
    font-weight: 500 !important;
}
[aria-selected="true"][data-baseweb="tab"] {
    background: #1e2535 !important;
    color: #a78bfa !important;
    border-radius: 6px;
}
</style>
""", unsafe_allow_html=True)

# ── Helpers ───────────────────────────────────────────────────────────────────
PLOTLY_THEME = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font_color="#94a3b8",
    font_family="Inter",
    xaxis=dict(gridcolor="#1e2535", linecolor="#1e2535", zerolinecolor="#1e2535"),
    yaxis=dict(gridcolor="#1e2535", linecolor="#1e2535", zerolinecolor="#1e2535"),
    margin=dict(l=10, r=10, t=30, b=10),
    colorway=["#a78bfa","#60a5fa","#34d399","#f59e0b","#f87171","#38bdf8","#fb923c"],
)

def apply_theme(fig):
    fig.update_layout(**PLOTLY_THEME)
    return fig

def fmt_num(n, prefix="", suffix=""):
    if abs(n) >= 1_000_000:
        return f"{prefix}{n/1_000_000:.1f}M{suffix}"
    if abs(n) >= 1_000:
        return f"{prefix}{n/1_000:.1f}K{suffix}"
    return f"{prefix}{n:,.2f}{suffix}"

def kpi_card(label, value, delta=None, prefix="", suffix=""):
    val_str = fmt_num(value, prefix, suffix) if isinstance(value, (int, float)) else str(value)
    delta_html = ""
    if delta is not None:
        arrow = "▲" if delta > 0 else ("▼" if delta < 0 else "●")
        cls   = "kpi-delta-up" if delta > 0 else ("kpi-delta-down" if delta < 0 else "kpi-delta-neu")
        delta_html = f'<div class="{cls}">{arrow} {abs(delta):.1f}% vs prev</div>'
    return f"""
<div class="kpi-card">
  <div class="kpi-label">{label}</div>
  <div class="kpi-value">{val_str}</div>
  {delta_html}
</div>"""

# ── Sample data generators ────────────────────────────────────────────────────
@st.cache_data
def sample_sales():
    np.random.seed(42)
    dates = pd.date_range("2023-01-01", periods=365, freq="D")
    regions = ["North", "South", "East", "West"]
    categories = ["Electronics", "Clothing", "Food", "Sports", "Books"]
    rows = []
    for d in dates:
        for _ in range(np.random.randint(3, 8)):
            rows.append({
                "date": d,
                "region": np.random.choice(regions),
                "category": np.random.choice(categories),
                "sales": round(np.random.lognormal(7, 0.6), 2),
                "units": np.random.randint(1, 50),
                "profit": round(np.random.lognormal(5.5, 0.7), 2),
                "customer_age": np.random.randint(18, 75),
                "satisfaction": round(np.random.uniform(1, 5), 1),
            })
    return pd.DataFrame(rows)

@st.cache_data
def sample_hr():
    np.random.seed(7)
    n = 200
    depts = ["Engineering","Marketing","Sales","HR","Finance","Operations"]
    return pd.DataFrame({
        "department": np.random.choice(depts, n),
        "salary": np.round(np.random.lognormal(10.8, 0.35, n), -2),
        "tenure_years": np.round(np.random.exponential(4, n), 1),
        "performance": np.round(np.random.normal(3.5, 0.7, n).clip(1,5), 1),
        "age": np.random.randint(22, 62, n),
        "remote": np.random.choice(["Yes","No","Hybrid"], n),
        "attrition": np.random.choice(["Stayed","Left"], n, p=[0.82, 0.18]),
    })

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 📊 DataLens")
    st.markdown("---")

    data_source = st.radio(
        "Data source",
        ["📦 Sample: Sales", "👥 Sample: HR", "📂 Upload your own CSV"],
        index=0,
    )
    st.markdown("---")

    uploaded_file = None
    if data_source == "📂 Upload your own CSV":
        uploaded_file = st.file_uploader("Choose a CSV file", type=["csv"])

    st.markdown("### ⚙️ Display options")
    dark_charts = st.toggle("Dark chart backgrounds", value=True)
    show_raw    = st.toggle("Show raw data table",    value=False)

    st.markdown("---")
    st.markdown(
        "<small style='color:#475569'>Built with Streamlit + Plotly<br>DataLens v1.0</small>",
        unsafe_allow_html=True,
    )

# ── Load data ─────────────────────────────────────────────────────────────────
if data_source == "📦 Sample: Sales":
    df = sample_sales()
    mode = "sales"
elif data_source == "👥 Sample: HR":
    df = sample_hr()
    mode = "hr"
else:
    mode = "custom"
    if uploaded_file:
        df = pd.read_csv(uploaded_file)
    else:
        st.markdown('<p class="page-title">DataLens Dashboard</p>', unsafe_allow_html=True)
        st.markdown('<p class="page-subtitle">Explore, visualize, and understand your data in seconds.</p>', unsafe_allow_html=True)
        st.info("⬆️  Upload a CSV file in the sidebar to get started.")
        st.stop()

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown('<p class="page-title">DataLens Dashboard</p>', unsafe_allow_html=True)
st.markdown(
    f'<p class="page-subtitle">Explore, visualize, and understand your data · '
    f'{len(df):,} rows · {df.shape[1]} columns</p>',
    unsafe_allow_html=True,
)

# ══════════════════════════════════════════════════════════════════════════════
# SALES MODE
# ══════════════════════════════════════════════════════════════════════════════
if mode == "sales":

    # Sidebar filters
    with st.sidebar:
        st.markdown("### 🔍 Filters")
        all_regions = sorted(df["region"].unique())
        sel_regions = st.multiselect("Regions", all_regions, default=all_regions)
        all_cats = sorted(df["category"].unique())
        sel_cats = st.multiselect("Categories", all_cats, default=all_cats)
        date_range = st.date_input(
            "Date range",
            value=[df["date"].min(), df["date"].max()],
            min_value=df["date"].min().date(),
            max_value=df["date"].max().date(),
        )

    # Apply filters
    d = df[
        df["region"].isin(sel_regions) &
        df["category"].isin(sel_cats) &
        (df["date"] >= pd.Timestamp(date_range[0])) &
        (df["date"] <= pd.Timestamp(date_range[1] if len(date_range) > 1 else date_range[0]))
    ]

    # KPIs
    prev_d = df[
        df["region"].isin(sel_regions) &
        df["category"].isin(sel_cats) &
        (df["date"] < pd.Timestamp(date_range[0]))
    ]
    def pct_delta(cur, prev):
        return ((cur - prev) / prev * 100) if prev else None

    total_sales  = d["sales"].sum()
    total_profit = d["profit"].sum()
    total_units  = d["units"].sum()
    avg_sat      = d["satisfaction"].mean()

    ps = prev_d["sales"].sum() if len(prev_d) else total_sales
    pp = prev_d["profit"].sum() if len(prev_d) else total_profit

    kpis = "".join([
        kpi_card("Total Revenue",    total_sales,  pct_delta(total_sales, ps), prefix="$"),
        kpi_card("Total Profit",     total_profit, pct_delta(total_profit, pp), prefix="$"),
        kpi_card("Units Sold",       total_units,  None),
        kpi_card("Avg Satisfaction", avg_sat,      None, suffix="/5"),
    ])
    st.markdown(f'<div class="kpi-row">{kpis}</div>', unsafe_allow_html=True)

    # ── Tabs ─────────────────────────────────────────────────────────────────
    tab1, tab2, tab3 = st.tabs(["📈 Trends", "🗺️ Breakdown", "🔬 Deep Dive"])

    with tab1:
        # Daily revenue trend
        daily = d.groupby("date")[["sales","profit"]].sum().reset_index()
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=daily["date"], y=daily["sales"],  name="Revenue",
                                 fill="tozeroy", fillcolor="rgba(167,139,250,0.12)",
                                 line=dict(color="#a78bfa", width=2)))
        fig.add_trace(go.Scatter(x=daily["date"], y=daily["profit"], name="Profit",
                                 line=dict(color="#34d399", width=2, dash="dot")))
        fig.update_layout(title="Daily Revenue & Profit", legend=dict(orientation="h", y=1.1))
        apply_theme(fig)
        st.plotly_chart(fig, use_container_width=True)

        # 7-day rolling average
        daily["rolling_7"] = daily["sales"].rolling(7).mean()
        fig2 = go.Figure()
        fig2.add_trace(go.Bar(x=daily["date"], y=daily["sales"], name="Daily", marker_color="#1e2535"))
        fig2.add_trace(go.Scatter(x=daily["date"], y=daily["rolling_7"], name="7-day avg",
                                  line=dict(color="#f59e0b", width=2)))
        fig2.update_layout(title="Revenue with 7-Day Rolling Average", barmode="overlay",
                           legend=dict(orientation="h", y=1.1))
        apply_theme(fig2)
        st.plotly_chart(fig2, use_container_width=True)

    with tab2:
        c1, c2 = st.columns(2)

        with c1:
            by_cat = d.groupby("category")["sales"].sum().reset_index().sort_values("sales", ascending=False)
            fig = px.bar(by_cat, x="sales", y="category", orientation="h",
                         title="Revenue by Category", color="sales",
                         color_continuous_scale=["#1e2535","#a78bfa"])
            apply_theme(fig)
            fig.update_coloraxes(showscale=False)
            st.plotly_chart(fig, use_container_width=True)

        with c2:
            by_reg = d.groupby("region")["sales"].sum().reset_index()
            fig = px.pie(by_reg, names="region", values="sales", title="Revenue by Region",
                         hole=0.45,
                         color_discrete_sequence=["#a78bfa","#60a5fa","#34d399","#f59e0b"])
            apply_theme(fig)
            fig.update_traces(textinfo="percent+label", textfont_color="#e2e8f0")
            st.plotly_chart(fig, use_container_width=True)

        # Heatmap: category × month
        d2 = d.copy()
        d2["month"] = d2["date"].dt.strftime("%b")
        d2["month_num"] = d2["date"].dt.month
        heat = d2.groupby(["category","month","month_num"])["sales"].sum().reset_index()
        heat = heat.sort_values("month_num")
        pivot = heat.pivot(index="category", columns="month", values="sales").fillna(0)
        months_ordered = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
        pivot = pivot[[m for m in months_ordered if m in pivot.columns]]
        fig = px.imshow(pivot, text_auto=".2s", aspect="auto",
                        color_continuous_scale=["#0f1117","#a78bfa"],
                        title="Revenue Heatmap: Category × Month")
        apply_theme(fig)
        st.plotly_chart(fig, use_container_width=True)

    with tab3:
        c1, c2 = st.columns(2)
        with c1:
            fig = px.scatter(d.sample(min(2000, len(d))), x="sales", y="profit",
                             color="category", size="units",
                             title="Sales vs Profit (bubble = units)",
                             opacity=0.65,
                             color_discrete_sequence=["#a78bfa","#60a5fa","#34d399","#f59e0b","#f87171"])
            apply_theme(fig)
            st.plotly_chart(fig, use_container_width=True)

        with c2:
            fig = px.histogram(d, x="satisfaction", color="region", barmode="overlay",
                               nbins=20, opacity=0.75,
                               title="Customer Satisfaction Distribution",
                               color_discrete_sequence=["#a78bfa","#60a5fa","#34d399","#f59e0b"])
            apply_theme(fig)
            st.plotly_chart(fig, use_container_width=True)

        # Box plots
        fig = px.box(d, x="category", y="sales", color="region",
                     title="Sales Distribution by Category & Region",
                     color_discrete_sequence=["#a78bfa","#60a5fa","#34d399","#f59e0b"])
        apply_theme(fig)
        st.plotly_chart(fig, use_container_width=True)

# ══════════════════════════════════════════════════════════════════════════════
# HR MODE
# ══════════════════════════════════════════════════════════════════════════════
elif mode == "hr":

    with st.sidebar:
        st.markdown("### 🔍 Filters")
        all_depts = sorted(df["department"].unique())
        sel_depts = st.multiselect("Departments", all_depts, default=all_depts)
        remote_opts = sorted(df["remote"].unique())
        sel_remote = st.multiselect("Work type", remote_opts, default=remote_opts)

    d = df[df["department"].isin(sel_depts) & df["remote"].isin(sel_remote)]

    # KPIs
    kpis = "".join([
        kpi_card("Headcount",       len(d),                            None),
        kpi_card("Avg Salary",      d["salary"].mean(),                None, prefix="$"),
        kpi_card("Avg Tenure",      d["tenure_years"].mean(),          None, suffix=" yrs"),
        kpi_card("Attrition Rate",  (d["attrition"]=="Left").mean()*100, None, suffix="%"),
    ])
    st.markdown(f'<div class="kpi-row">{kpis}</div>', unsafe_allow_html=True)

    tab1, tab2, tab3 = st.tabs(["💰 Compensation", "📊 Distribution", "🚪 Attrition"])

    with tab1:
        c1, c2 = st.columns(2)
        with c1:
            sal = d.groupby("department")["salary"].median().reset_index().sort_values("salary")
            fig = px.bar(sal, x="salary", y="department", orientation="h",
                         title="Median Salary by Department", color="salary",
                         color_continuous_scale=["#1e2535","#a78bfa"])
            apply_theme(fig)
            fig.update_coloraxes(showscale=False)
            st.plotly_chart(fig, use_container_width=True)
        with c2:
            fig = px.scatter(d, x="tenure_years", y="salary", color="department",
                             title="Salary vs Tenure", opacity=0.7, trendline="lowess",
                             color_discrete_sequence=["#a78bfa","#60a5fa","#34d399","#f59e0b","#f87171","#38bdf8"])
            apply_theme(fig)
            st.plotly_chart(fig, use_container_width=True)

        fig = px.violin(d, x="department", y="salary", color="remote",
                        box=True, points="outliers",
                        title="Salary Distribution by Department & Work Type",
                        color_discrete_sequence=["#a78bfa","#60a5fa","#34d399"])
        apply_theme(fig)
        st.plotly_chart(fig, use_container_width=True)

    with tab2:
        c1, c2 = st.columns(2)
        with c1:
            fig = px.histogram(d, x="age", color="department", barmode="overlay",
                               title="Age Distribution", nbins=25, opacity=0.75,
                               color_discrete_sequence=["#a78bfa","#60a5fa","#34d399","#f59e0b","#f87171","#38bdf8"])
            apply_theme(fig)
            st.plotly_chart(fig, use_container_width=True)
        with c2:
            fig = px.histogram(d, x="performance", color="department", barmode="stack",
                               title="Performance Score Distribution", nbins=20,
                               color_discrete_sequence=["#a78bfa","#60a5fa","#34d399","#f59e0b","#f87171","#38bdf8"])
            apply_theme(fig)
            st.plotly_chart(fig, use_container_width=True)

        rem = d["remote"].value_counts().reset_index()
        rem.columns = ["Work Type","Count"]
        fig = px.pie(rem, names="Work Type", values="Count", hole=0.45,
                     title="Work Arrangement Breakdown",
                     color_discrete_sequence=["#a78bfa","#60a5fa","#34d399"])
        apply_theme(fig)
        fig.update_traces(textinfo="percent+label", textfont_color="#e2e8f0")
        st.plotly_chart(fig, use_container_width=True)

    with tab3:
        attr = d.groupby(["department","attrition"]).size().reset_index(name="count")
        total_by_dept = attr.groupby("department")["count"].sum().reset_index(name="total")
        attr = attr.merge(total_by_dept, on="department")
        attr["pct"] = attr["count"] / attr["total"] * 100

        fig = px.bar(attr[attr["attrition"]=="Left"],
                     x="department", y="pct",
                     title="Attrition Rate by Department (%)",
                     color="pct",
                     color_continuous_scale=["#34d399","#f59e0b","#f87171"])
        apply_theme(fig)
        fig.update_coloraxes(showscale=False)
        st.plotly_chart(fig, use_container_width=True)

        c1, c2 = st.columns(2)
        with c1:
            fig = px.box(d, x="attrition", y="salary", color="attrition",
                         title="Salary: Stayed vs Left",
                         color_discrete_map={"Stayed":"#34d399","Left":"#f87171"})
            apply_theme(fig)
            st.plotly_chart(fig, use_container_width=True)
        with c2:
            fig = px.box(d, x="attrition", y="performance", color="attrition",
                         title="Performance: Stayed vs Left",
                         color_discrete_map={"Stayed":"#34d399","Left":"#f87171"})
            apply_theme(fig)
            st.plotly_chart(fig, use_container_width=True)

# ══════════════════════════════════════════════════════════════════════════════
# CUSTOM CSV MODE
# ══════════════════════════════════════════════════════════════════════════════
else:
    num_cols  = df.select_dtypes(include="number").columns.tolist()
    cat_cols  = df.select_dtypes(include=["object","category"]).columns.tolist()
    date_cols = df.select_dtypes(include=["datetime","datetimetz"]).columns.tolist()

    # Try to parse a date column automatically
    for c in df.columns:
        if "date" in c.lower() or "time" in c.lower():
            try:
                df[c] = pd.to_datetime(df[c])
                if c not in date_cols:
                    date_cols.append(c)
            except Exception:
                pass

    # KPIs
    kpi_html = ""
    for c in num_cols[:4]:
        kpi_html += kpi_card(c, df[c].sum() if df[c].dtype in ["float64","int64"] else df[c].nunique(), None)
    if kpi_html:
        st.markdown(f'<div class="kpi-row">{kpi_html}</div>', unsafe_allow_html=True)

    # Sidebar column selectors
    with st.sidebar:
        st.markdown("### 📐 Chart builder")
        x_col = st.selectbox("X axis", df.columns.tolist())
        y_col = st.selectbox("Y axis", [None] + num_cols) if num_cols else None
        color_col = st.selectbox("Color by", [None] + cat_cols)
        chart_type = st.selectbox("Chart type", ["Bar","Line","Scatter","Histogram","Box","Pie","Heatmap"])

    tab1, tab2, tab3 = st.tabs(["📊 Visualize", "📋 Summary", "🔗 Correlations"])

    with tab1:
        try:
            kws = dict(title=f"{chart_type}: {x_col}" + (f" vs {y_col}" if y_col else ""),
                       color=color_col if color_col else None)
            if chart_type == "Bar":
                fig = px.bar(df, x=x_col, y=y_col, **kws)
            elif chart_type == "Line":
                fig = px.line(df.sort_values(x_col), x=x_col, y=y_col, **kws)
            elif chart_type == "Scatter":
                fig = px.scatter(df, x=x_col, y=y_col, **kws)
            elif chart_type == "Histogram":
                fig = px.histogram(df, x=x_col, **kws)
            elif chart_type == "Box":
                fig = px.box(df, x=x_col, y=y_col, **kws)
            elif chart_type == "Pie":
                vc = df[x_col].value_counts().reset_index()
                vc.columns = [x_col, "count"]
                fig = px.pie(vc, names=x_col, values="count", title=f"Pie: {x_col}", hole=0.4)
                fig.update_traces(textinfo="percent+label", textfont_color="#e2e8f0")
            elif chart_type == "Heatmap":
                if len(num_cols) >= 2:
                    corr = df[num_cols].corr()
                    fig = px.imshow(corr, text_auto=".2f", color_continuous_scale=["#1e2535","#a78bfa","#60a5fa"],
                                    title="Correlation Heatmap")
                else:
                    st.info("Need at least 2 numeric columns for a heatmap.")
                    fig = None
            if fig:
                apply_theme(fig)
                st.plotly_chart(fig, use_container_width=True)
        except Exception as e:
            st.error(f"Couldn't render chart: {e}")

    with tab2:
        st.markdown('<div class="section-heading">Numeric Summary</div>', unsafe_allow_html=True)
        if num_cols:
            st.dataframe(df[num_cols].describe().T.style.background_gradient(cmap="Purples"), use_container_width=True)
        st.markdown('<div class="section-heading">Categorical Summary</div>', unsafe_allow_html=True)
        if cat_cols:
            for c in cat_cols[:5]:
                vc = df[c].value_counts().head(10)
                fig = px.bar(x=vc.index, y=vc.values, title=f"Top values: {c}",
                             labels={"x": c, "y": "Count"})
                apply_theme(fig)
                st.plotly_chart(fig, use_container_width=True)

    with tab3:
        if len(num_cols) >= 2:
            corr = df[num_cols].corr()
            fig = px.imshow(corr, text_auto=".2f",
                            color_continuous_scale=["#f87171","#0f1117","#a78bfa"],
                            zmin=-1, zmax=1,
                            title="Pearson Correlation Matrix")
            apply_theme(fig)
            st.plotly_chart(fig, use_container_width=True)

            st.markdown('<div class="section-heading">Pairwise Scatter</div>', unsafe_allow_html=True)
            sel_pair = st.multiselect("Select columns to compare", num_cols, default=num_cols[:min(4, len(num_cols))])
            if len(sel_pair) >= 2:
                fig = px.scatter_matrix(df[sel_pair].sample(min(500, len(df))),
                                        dimensions=sel_pair,
                                        color=df[color_col] if color_col and color_col in df else None,
                                        opacity=0.5)
                apply_theme(fig)
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Need at least 2 numeric columns for correlation analysis.")

# ── Raw data table ────────────────────────────────────────────────────────────
if show_raw:
    st.markdown('<div class="section-heading">Raw Data</div>', unsafe_allow_html=True)
    st.dataframe(df.head(500), use_container_width=True)
    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Download CSV", csv, "data.csv", "text/csv")
