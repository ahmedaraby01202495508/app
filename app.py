import os
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

# ---------------------------------------------------------
# 1. Page Configuration & Custom Figma-Like PropTech Styling
# ---------------------------------------------------------
st.set_page_config(
    page_title="Acark Z | AI Real Estate Valuation & Analytics",
    page_icon="🏙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .main { background-color: #F8FAFC; }
    .hero-box {
        background: linear-gradient(135deg, #0F294A 0%, #1E3A8A 60%, #0D9488 100%);
        padding: 2.2rem;
        border-radius: 18px;
        color: white;
        text-align: center;
        margin-bottom: 1.8rem;
        box-shadow: 0 10px 25px rgba(15, 41, 74, 0.18);
    }
    .hero-box h1 { margin: 0; font-size: 2.5rem; font-weight: 800; letter-spacing: 1px; }
    .hero-box p { margin-top: 0.6rem; font-size: 1.1rem; opacity: 0.92; }
    .role-card {
        background: white;
        border: 2px solid #E2E8F0;
        border-radius: 16px;
        padding: 1.8rem;
        text-align: center;
        transition: all 0.25s ease;
        box-shadow: 0 4px 14px rgba(0,0,0,0.05);
        height: 100%;
    }
    .role-card:hover {
        border-color: #0D9488;
        transform: translateY(-4px);
        box-shadow: 0 12px 24px rgba(13, 148, 136, 0.15);
    }
    .metric-card {
        background: white;
        padding: 1.2rem;
        border-radius: 14px;
        border-left: 5px solid #0D9488;
        box-shadow: 0 2px 10px rgba(0,0,0,0.04);
    }
    .badge-under { background:#DCFCE7; color:#166534; padding:6px 14px; border-radius:20px; font-weight:700; }
    .badge-fair  { background:#DBEAFE; color:#1E40AF; padding:6px 14px; border-radius:20px; font-weight:700; }
    .badge-over  { background:#FEE2E2; color:#991B1B; padding:6px 14px; border-radius:20px; font-weight:700; }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------
# 2. Load DATA.csv (or Fallback Sample Matching 13 Columns)
# ---------------------------------------------------------
REQUIRED_COLS = [
    "Record_ID", "Year", "Governorate", "City", "Property_Category",
    "Property_Type", "Area_sqm", "Rooms", "Bathrooms", "Floor_Level",
    "Finishing_Type", "Furnished", "Price_EGP"
]

@st.cache_data
def load_market_data():
    csv_candidates = ["DATA.csv", "DATA.CSV", os.path.join("D:\\akarc z", "DATA.csv")]
    for path in csv_candidates:
        if os.path.exists(path):
            df = pd.read_csv(path)
            df.columns = [c.strip() for c in df.columns]
            if "Price_Per_Sqm" not in df.columns and {"Price_EGP", "Area_sqm"}.issubset(df.columns):
                df["Price_Per_Sqm"] = df["Price_EGP"] / df["Area_sqm"].replace(0, np.nan)
            return df.dropna(subset=["Governorate", "City", "Area_sqm", "Price_EGP"]), f"Loaded local dataset ({len(df):,} records)"

    # Realistic Egyptian fallback dataset matching DATA.csv schema if file is not in current dir
    rng = np.random.default_rng(42)
    cities_info = [
        ("Cairo", "New Cairo", 42000),
        ("Cairo", "Nasr City", 29000),
        ("Cairo", "Heliopolis", 34000),
        ("Cairo", "Maadi", 36000),
        ("Cairo", "Badr City", 14500),
        ("Giza", "Sheikh Zayed", 40000),
        ("Giza", "6th of October", 26000),
        ("Giza", "Dokki", 33000),
        ("Alexandria", "Smouha", 31000),
        ("Alexandria", "Miami", 24000),
    ]
    categories = ["Residential", "Commercial", "Land"]
    prop_types = ["Apartment", "Villa", "Duplex", "Penthouse", "Retail Shop", "Land Plot"]
    floors = ["1-Ground Floor", "2-2nd Floor", "3-3rd Floor", "4-Higher Floor", "5-Penthouse"]
    finishing = ["Core & Shell", "Semi Finished", "Lux", "Super Lux", "Ultra Super Lux"]
    fin_mult = {"Core & Shell": 0.78, "Semi Finished": 0.88, "Lux": 1.0, "Super Lux": 1.12, "Ultra Super Lux": 1.25}

    rows = []
    for i in range(1, 3001):
        gov, city, base_sqm = cities_info[rng.integers(0, len(cities_info))]
        year = int(rng.integers(2016, 2027))
        cat = rng.choice(categories, p=[0.75, 0.15, 0.10])
        ptype = "Land Plot" if cat == "Land" else ("Retail Shop" if cat == "Commercial" else rng.choice(prop_types[:4]))
        area = int(rng.integers(85, 450))
        rooms = 0 if cat != "Residential" else int(rng.integers(2, 6))
        baths = 1 if cat != "Residential" else int(rng.integers(1, 5))
        flr = rng.choice(floors)
        fin = "Core & Shell" if cat == "Land" else rng.choice(finishing)
        furn = rng.choice(["Yes", "No"], p=[0.25, 0.75])
        year_growth = (1.11 ** (year - 2022))
        noise = rng.normal(1.0, 0.08)
        price = round(area * base_sqm * fin_mult[fin] * year_growth * (1.08 if furn == "Yes" else 1.0) * noise, -3)
        rows.append([i, year, gov, city, cat, ptype, area, rooms, baths, flr, fin, furn, max(price, 350000)])

    df = pd.DataFrame(rows, columns=REQUIRED_COLS)
    df["Price_Per_Sqm"] = df["Price_EGP"] / df["Area_sqm"]
    return df, "Running in Demo Mode (Sample 3,000 Egyptian Records)"

@st.cache_resource
def train_valuation_model(df):
    sample_df = df.sample(min(len(df), 25000), random_state=42)
    features = [
        "Governorate", "City", "Property_Category", "Property_Type",
        "Area_sqm", "Rooms", "Bathrooms", "Floor_Level", "Finishing_Type", "Furnished"
    ]
    cat_cols = ["Governorate", "City", "Property_Category", "Property_Type", "Floor_Level", "Finishing_Type", "Furnished"]
    num_cols = ["Area_sqm", "Rooms", "Bathrooms"]

    X = sample_df[features]
    y = sample_df["Price_EGP"]

    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols),
            ("num", "passthrough", num_cols),
        ]
    )
    model = Pipeline([
        ("prep", preprocessor),
        ("rf", RandomForestRegressor(n_estimators=80, random_state=42, n_jobs=-1))
    ])
    model.fit(X, y)
    return model

df_market, data_status = load_market_data()
rf_model = train_valuation_model(df_market)

# ---------------------------------------------------------
# 3. Session State for Figma-Style Role Routing
# ---------------------------------------------------------
if "user_role" not in st.session_state:
    st.session_state.user_role = None  # None | "B2C" | "B2B"

# Sidebar Navigation & Role Switcher
with st.sidebar:
    st.markdown("## 🏙️ ACARK Z")
    st.caption("Big Data & AI Real Estate Platform")
    st.info(f"📊 {data_status}")
    st.divider()

    if st.session_state.user_role is not None:
        role_label = "👤 Individual Buyer / Investor (B2C)" if st.session_state.user_role == "B2C" else "🏢 Real Estate Company (B2B)"
        st.success(f"**Active Mode:**\n{role_label}")
        if st.button("🔄 تغيير نوع الحساب (Switch Role)", use_container_width=True):
            st.session_state.user_role = None
            st.rerun()

# ---------------------------------------------------------
# 4. SCREEN 1: Role Selection Landing Screen (Figma Entry)
# ---------------------------------------------------------
if st.session_state.user_role is None:
    st.markdown("""
    <div class="hero-box">
        <h1>ACARK Z</h1>
        <p>منصة التقييم العقاري الذكي ومقارنة المدن المصرية باستخدام الذكاء الاصطناعي والبيانات الضخمة<br>
        AI-Powered Real Estate Valuation, City Comparison & Enterprise Deal Detection</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### اختر نوع الحساب للمتابعة — Select Your Account Role")
    col1, col2 = st.columns(2, gap="large")

    with col1:
        st.markdown("""
        <div class="role-card">
            <h2>👤 عميل فردي / مستثمر</h2>
            <h4 style="color:#0D9488;">Individual User (B2C Portal)</h4>
            <p style="color:#475569; text-align:right; direction:rtl;">
                • حساب السعر العادل لأي شقة، فيلا، محل، أو أرض في مصر بالذكاء الاصطناعي.<br>
                • كشف هل السعر المعروض عليك <b>صفقة ممتازة</b> أم <b>مبالغ فيه</b>.<br>
                • مقارنة أسعار المتر وتوقعات النمو لـ 5 سنوات (CAGR) بين المدن المصرية.
            </p>
        </div>
        """, unsafe_allow_html=True)
        if st.button("دخول كـ عميل فردي (Enter as Individual B2C) ➡️", type="primary", use_container_width=True):
            st.session_state.user_role = "B2C"
            st.rerun()

    with col2:
        st.markdown("""
        <div class="role-card">
            <h2>🏢 شركة عقارية / مطور</h2>
            <h4 style="color:#1E3A8A;">Real Estate Company (B2B Portal)</h4>
            <p style="color:#475569; text-align:right; direction:rtl;">
                • رفع شيت وحدات أو أراضي الشركة (<b>CSV / Excel</b>) وتحليله بالكامل.<br>
                • تحديد مناطق العمل المستهدفة (<b>Target Operating Zones</b>).<br>
                • اكتشاف الصفقات الأقل من سعر السوق وتصدير تقارير تحليلية فورية.
            </p>
        </div>
        """, unsafe_allow_html=True)
        if st.button("دخول كـ شركة عقارية (Enter as Company B2B) ➡️", type="primary", use_container_width=True):
            st.session_state.user_role = "B2B"
            st.rerun()

# ---------------------------------------------------------
# 5. SCREEN 2A: Individual User Flow (B2C)
# ---------------------------------------------------------
elif st.session_state.user_role == "B2C":
    st.title("👤 Acark Z — بوابة الأفراد والمستثمرين (B2C)")
    tab1, tab2 = st.tabs([
        "🤖 التقييم الذكي للسعر العادل (AI Property & Land Valuation)",
        "📊 مقارنة المدن وتوقعات 5 سنوات (City Comparison & 5-Year CAGR)"
    ])

    # --- TAB 1: AI Valuation ---
    with tab1:
        st.subheader("أدخل مواصفات الوحدة أو الأرض لمعرفة السعر العادل في السوق")
        c1, c2, c3 = st.columns(3)

        with c1:
            govs = sorted(df_market["Governorate"].dropna().unique().tolist())
            sel_gov = st.selectbox("المحافظة (Governorate)", govs)
            cities = sorted(df_market[df_market["Governorate"] == sel_gov]["City"].dropna().unique().tolist())
            sel_city = st.selectbox("المدينة / المنطقة (City)", cities)
            cats = sorted(df_market["Property_Category"].dropna().unique().tolist())
            sel_cat = st.selectbox("فئة العقار (Property Category)", cats)

        with c2:
            ptypes = sorted(df_market["Property_Type"].dropna().unique().tolist())
            sel_ptype = st.selectbox("نوع الوحدة (Property Type)", ptypes)
            sel_area = st.number_input("المساحة بالمتر المربع (Area sqm)", min_value=30, max_value=10000, value=150, step=10)
            sel_fin = st.selectbox("مستوى التشطيب (Finishing Type)", sorted(df_market["Finishing_Type"].dropna().unique().tolist()))

        with c3:
            sel_rooms = st.number_input("عدد الغرف (Rooms)", min_value=0, max_value=15, value=3)
            sel_baths = st.number_input("عدد الحمامات (Bathrooms)", min_value=1, max_value=10, value=2)
            sel_floor = st.selectbox("الدور (Floor Level)", sorted(df_market["Floor_Level"].dropna().unique().tolist()))
            sel_furn = st.radio("مفروش؟ (Furnished)", ["No", "Yes"], horizontal=True)

        asking_price = st.number_input(
            "💰 السعر المعروض عليك من البائع/المعلن بالجنيه المصري (اختياري للمقارنة):",
            min_value=0, max_value=500_000_000, value=3_500_000, step=50_000
        )

        if st.button("احسب السعر العادل الآن (Calculate AI Fair Price) 🚀", type="primary"):
            input_row = pd.DataFrame([{
                "Governorate": sel_gov,
                "City": sel_city,
                "Property_Category": sel_cat,
                "Property_Type": sel_ptype,
                "Area_sqm": sel_area,
                "Rooms": sel_rooms,
                "Bathrooms": sel_baths,
                "Floor_Level": sel_floor,
                "Finishing_Type": sel_fin,
                "Furnished": sel_furn,
            }])
            predicted_price = float(rf_model.predict(input_row)[0])
            fair_sqm = predicted_price / sel_area

            st.divider()
            m1, m2, m3 = st.columns(3)
            m1.metric("السعر العادل المتوقع (AI Fair Price)", f"{predicted_price:,.0f} EGP")
            m2.metric("سعر المتر العادل (Fair Price / m²)", f"{fair_sqm:,.0f} EGP/m²")

            if asking_price > 0:
                diff_pct = ((asking_price - predicted_price) / predicted_price) * 100
                m3.metric("الفرق عن السعر المعروض", f"{diff_pct:+.1f}%", delta_color="inverse")

                if diff_pct <= -7:
                    st.markdown(f'<span class="badge-under">✅ صفقة ممتازة (Undervalued Deal): السعر المعروض أقل من القيمة العادلة بنسبة {abs(diff_pct):.1f}%</span>', unsafe_allow_html=True)
                elif diff_pct >= 8:
                    st.markdown(f'<span class="badge-over">⚠️ سعر مبالغ فيه (Overpriced): السعر المعروض أعلى من السوق بنسبة {diff_pct:.1f}%</span>', unsafe_allow_html=True)
                else:
                    st.markdown(f'<span class="badge-fair">⚖️ سعر عادل (Fairly Priced): السعر قريب جداً من متوسط السوق الحقيقي</span>', unsafe_allow_html=True)

                fig_comp = go.Figure(data=[
                    go.Bar(name="السعر المعروض (Asking Price)", x=["Comparison"], y=[asking_price], marker_color="#DC2626"),
                    go.Bar(name="السعر العادل بالذكاء الاصطناعي (AI Fair Price)", x=["Comparison"], y=[predicted_price], marker_color="#0D9488"),
                ])
                fig_comp.update_layout(title="مقارنة السعر المعروض بالسعر العادل (EGP)", barmode="group", height=360)
                st.plotly_chart(fig_comp, use_container_width=True)

    # --- TAB 2: City Comparison & 5-Year CAGR ---
    with tab2:
        st.subheader("مقارنة أسعار المتر وتوقعات النمو لـ 5 سنوات بين المدن المصرية")
        all_cities = sorted(df_market["City"].dropna().unique().tolist())
        default_cities = [c for c in ["Badr City", "New Cairo", "Nasr City", "6th of October", "Sheikh Zayed"] if c in all_cities]
        if not default_cities:
            default_cities = all_cities[:4]

        selected_cities = st.multiselect("اختر المدن للمقارنة (Select Cities):", all_cities, default=default_cities)

        if selected_cities:
            sub_df = df_market[df_market["City"].isin(selected_cities)]
            city_summary = (
                sub_df.groupby(["Governorate", "City"], as_index=False)
                .agg(
                    Listings_Count=("Price_EGP", "count"),
                    Avg_Price_EGP=("Price_EGP", "mean"),
                    Avg_Price_Sqm=("Price_Per_Sqm", "mean"),
                )
                .sort_values("Avg_Price_Sqm", ascending=False)
            )
            # Compute estimated annual CAGR per city from historical years
            cagr_list = []
            for city_name in city_summary["City"]:
                cdf = sub_df[sub_df["City"] == city_name].groupby("Year")["Price_Per_Sqm"].mean().sort_index()
                if len(cdf) >= 2 and cdf.iloc[0] > 0:
                    years_span = max(cdf.index[-1] - cdf.index[0], 1)
                    cagr = ((cdf.iloc[-1] / cdf.iloc[0]) ** (1 / years_span) - 1) * 100
                    cagr = float(np.clip(cagr, 6.5, 22.0))
                else:
                    cagr = 12.5
                cagr_list.append(round(cagr, 1))
            city_summary["Est_Annual_CAGR_%"] = cagr_list
            city_summary["Projected_Sqm_2031"] = city_summary["Avg_Price_Sqm"] * ((1 + city_summary["Est_Annual_CAGR_%"] / 100) ** 5)

            st.dataframe(
                city_summary.style.format({
                    "Avg_Price_EGP": "{:,.0f}",
                    "Avg_Price_Sqm": "{:,.0f}",
                    "Est_Annual_CAGR_%": "{:.1f}%",
                    "Projected_Sqm_2031": "{:,.0f}",
                }),
                use_container_width=True
            )

            col_a, col_b = st.columns(2)
            with col_a:
                fig_bar = px.bar(
                    city_summary, x="City", y="Avg_Price_Sqm", color="City",
                    title="متوسط سعر المتر الحالي (EGP / m²)", text_auto=".0f"
                )
                st.plotly_chart(fig_bar, use_container_width=True)

            with col_b:
                # 5-Year Forecast Line Chart
                proj_rows = []
                for _, row in city_summary.iterrows():
                    for yr_offset in range(0, 6):
                        yr = 2026 + yr_offset
                        val = row["Avg_Price_Sqm"] * ((1 + row["Est_Annual_CAGR_%"] / 100) ** yr_offset)
                        proj_rows.append({"City": row["City"], "Year": yr, "Forecast_Price_Sqm": val})
                proj_df = pd.DataFrame(proj_rows)
                fig_line = px.line(
                    proj_df, x="Year", y="Forecast_Price_Sqm", color="City", markers=True,
                    title="توقعات تطور سعر المتر خلال 5 سنوات (2026–2031)"
                )
                st.plotly_chart(fig_line, use_container_width=True)

# ---------------------------------------------------------
# 6. SCREEN 2B: Real Estate Company Enterprise Portal (B2B)
# ---------------------------------------------------------
elif st.session_state.user_role == "B2B":
    st.title("🏢 Acark Z — بوابة الشركات العقارية والمطورين (B2B Enterprise)")
    st.markdown("ارفع ملف وحدات أو أراضي الشركة (**CSV / Excel**) لمقارنتها بمتوسط السوق واكتشاف الصفقات في مناطق عملك.")

    col_up1, col_up2 = st.columns([2, 1])
    with col_up1:
        uploaded_file = st.file_uploader("📂 ارفع ملف بيانات الشركة (DATA.csv أو Excel):", type=["csv", "xlsx"])
    with col_up2:
        st.markdown("**أو جرّب فوراً ببيانات شركة تجريبية:**")
        use_sample_b2b = st.checkbox("استخدام محفظة شركة تجريبية للديمو (40 وحدة)", value=(uploaded_file is None))

    company_df = None
    if uploaded_file is not None:
        company_df = pd.read_csv(uploaded_file) if uploaded_file.name.endswith(".csv") else pd.read_excel(uploaded_file)
    elif use_sample_b2b:
        company_df = df_market.sample(40, random_state=99).copy()
        # Simulate some undervalued deals and some overpriced units for demo
        rng = np.random.default_rng(7)
        factors = rng.choice([0.78, 0.85, 1.0, 1.03, 1.18, 1.25], size=len(company_df))
        company_df["Price_EGP"] = (company_df["Price_EGP"] * factors).round(-3)

    if company_df is not None:
        # Target Operating Zones Filter
        avail_cities = sorted(company_df["City"].dropna().unique().tolist())
        target_zones = st.multiselect("🎯 حدد مناطق العمل المستهدفة (Target Operating Zones):", avail_cities, default=avail_cities)
        discount_threshold = st.slider("نسبة الخصم المطلوبة لاعتبار الوحدة (صفقة Undervalued):", 5, 25, 8)

        filtered_comp = company_df[company_df["City"].isin(target_zones)].copy()
        if not filtered_comp.empty:
            pred_cols = [
                "Governorate", "City", "Property_Category", "Property_Type",
                "Area_sqm", "Rooms", "Bathrooms", "Floor_Level", "Finishing_Type", "Furnished"
            ]
            filtered_comp["AI_Fair_Price_EGP"] = rf_model.predict(filtered_comp[pred_cols]).round(0)
            filtered_comp["Diff_%"] = ((filtered_comp["Price_EGP"] - filtered_comp["AI_Fair_Price_EGP"]) / filtered_comp["AI_Fair_Price_EGP"]) * 100

            def classify_deal(d):
                if d <= -discount_threshold:
                    return "🟢 Undervalued (Deal Opportunity)"
                elif d >= discount_threshold:
                    return "🔴 Overpriced (Above Market)"
                return "🔵 Fairly Priced"

            filtered_comp["Deal_Status"] = filtered_comp["Diff_%"].apply(classify_deal)

            # KPIs
            k1, k2, k3, k4 = st.columns(4)
            under_cnt = (filtered_comp["Deal_Status"].str.contains("Undervalued")).sum()
            fair_cnt = (filtered_comp["Deal_Status"].str.contains("Fairly")).sum()
            over_cnt = (filtered_comp["Deal_Status"].str.contains("Overpriced")).sum()

            k1.metric("إجمالي وحدات الشركة المحللة", f"{len(filtered_comp)} وحدة")
            k2.metric("🟢 صفقات فرص (Undervalued)", f"{under_cnt} وحدة")
            k3.metric("🔵 تسعير عادل (Fairly Priced)", f"{fair_cnt} وحدة")
            k4.metric("🔴 مبالغ في سعرها (Overpriced)", f"{over_cnt} وحدة")

            st.divider()
            c_left, c_right = st.columns([1.1, 1.4])
            with c_left:
                pie_df = filtered_comp["Deal_Status"].value_counts().reset_index()
                pie_df.columns = ["Status", "Count"]
                fig_pie = px.pie(
                    pie_df, names="Status", values="Count", hole=0.45,
                    title="توزيع محفظة الشركة مقارنة بالسوق",
                    color="Status",
                    color_discrete_map={
                        "🟢 Undervalued (Deal Opportunity)": "#16A34A",
                        "🔵 Fairly Priced": "#2563EB",
                        "🔴 Overpriced (Above Market)": "#DC2626",
                    }
                )
                st.plotly_chart(fig_pie, use_container_width=True)

            with c_right:
                fig_scat = px.scatter(
                    filtered_comp, x="Area_sqm", y="Price_EGP", color="Deal_Status",
                    hover_data=["City", "Property_Type", "AI_Fair_Price_EGP", "Diff_%"],
                    title="تحليل المساحة مقابل السعر الفعلي والمتوقع",
                    color_discrete_map={
                        "🟢 Undervalued (Deal Opportunity)": "#16A34A",
                        "🔵 Fairly Priced": "#2563EB",
                        "🔴 Overpriced (Above Market)": "#DC2626",
                    }
                )
                st.plotly_chart(fig_scat, use_container_width=True)

            st.subheader("📋 جدول تفاصيل تقييم وحدات الشركة")
            display_cols = [c for c in ["Record_ID", "Governorate", "City", "Property_Category", "Property_Type", "Area_sqm", "Finishing_Type", "Price_EGP", "AI_Fair_Price_EGP", "Diff_%", "Deal_Status"] if c in filtered_comp.columns]
            st.dataframe(
                filtered_comp[display_cols].style.format({
                    "Price_EGP": "{:,.0f}",
                    "AI_Fair_Price_EGP": "{:,.0f}",
                    "Diff_%": "{:+.1f}%",
                }),
                use_container_width=True
            )

            # Export Report Button
            csv_export = filtered_comp[display_cols].to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                label="📥 تحميل التقرير التحليلي للشركة (Download CSV Report)",
                data=csv_export,
                file_name="Acark_Z_Enterprise_Benchmark_Report.csv",
                mime="text/csv",
                type="primary"
            )
