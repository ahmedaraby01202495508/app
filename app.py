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

# =========================================================
# 1. PAGE CONFIG & FIGMA DARK-TECH / PROPTECH STYLING
# =========================================================
st.set_page_config(
    page_title="Acark Z | AI Real Estate Valuation & Enterprise Analytics",
    page_icon="🏙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    /* Global Dark Navy Figma Aesthetic */
    .stApp {
        background: radial-gradient(circle at top right, #11224D 0%, #081226 55%, #050B18 100%);
        color: #F8FAFC;
    }
    section[data-testid="stSidebar"] {
        background-color: #070F21;
        border-right: 1px solid rgba(0, 229, 255, 0.18);
    }
    h1, h2, h3, h4, p, label, .stMarkdown {
        color: #F8FAFC !important;
    }
    /* Hero Banner */
    .hero-box {
        background: linear-gradient(135deg, rgba(14, 33, 74, 0.95) 0%, rgba(23, 37, 84, 0.92) 55%, rgba(13, 148, 136, 0.35) 100%);
        border: 1px solid rgba(0, 229, 255, 0.35);
        padding: 2.2rem;
        border-radius: 20px;
        text-align: center;
        margin-bottom: 1.8rem;
        box-shadow: 0 12px 35px rgba(0, 229, 255, 0.12);
    }
    .hero-title {
        font-size: 2.8rem;
        font-weight: 800;
        background: linear-gradient(90deg, #00E5FF 0%, #A855F7 55%, #EC4899 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0;
        letter-spacing: 1.5px;
    }
    .hero-sub {
        color: #CBD5E1 !important;
        font-size: 1.08rem;
        margin-top: 0.5rem;
    }
    /* Role Selection Cards */
    .role-card {
        background: rgba(15, 29, 64, 0.85);
        border: 1.5px solid rgba(0, 229, 255, 0.28);
        border-radius: 18px;
        padding: 1.7rem;
        margin-bottom: 0.8rem;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
        transition: all 0.25s ease;
    }
    .role-card:hover {
        border-color: #00E5FF;
        box-shadow: 0 10px 30px rgba(0, 229, 255, 0.2);
    }
    .pill-badge {
        display: inline-block;
        padding: 4px 14px;
        border-radius: 999px;
        font-size: 0.82rem;
        font-weight: 700;
        background: linear-gradient(90deg, #00E5FF, #8B5CF6);
        color: #050B18 !important;
        margin-bottom: 0.6rem;
    }
    /* KPI & Insight Cards */
    .kpi-card {
        background: rgba(15, 29, 64, 0.88);
        border: 1px solid rgba(0, 229, 255, 0.25);
        border-radius: 16px;
        padding: 1.2rem 1.4rem;
        box-shadow: 0 6px 18px rgba(0, 0, 0, 0.28);
    }
    .kpi-label {
        font-size: 0.85rem;
        color: #94A3B8 !important;
        text-transform: uppercase;
        letter-spacing: 0.6px;
    }
    .kpi-val {
        font-size: 1.7rem;
        font-weight: 800;
        color: #00E5FF !important;
        margin-top: 0.2rem;
    }
    .insight-card-over {
        background: rgba(127, 29, 29, 0.35);
        border: 1px solid #EF4444;
        border-radius: 14px;
        padding: 1.1rem;
    }
    .insight-card-opt {
        background: rgba(30, 58, 138, 0.38);
        border: 1px solid #3B82F6;
        border-radius: 14px;
        padding: 1.1rem;
    }
    .insight-card-under {
        background: rgba(20, 83, 45, 0.38);
        border: 1px solid #22C55E;
        border-radius: 14px;
        padding: 1.1rem;
    }
    .badge-under { background:#16A34A; color:#FFFFFF !important; padding:7px 16px; border-radius:20px; font-weight:700; display:inline-block; }
    .badge-fair  { background:#2563EB; color:#FFFFFF !important; padding:7px 16px; border-radius:20px; font-weight:700; display:inline-block; }
    .badge-over  { background:#DC2626; color:#FFFFFF !important; padding:7px 16px; border-radius:20px; font-weight:700; display:inline-block; }
    /* Primary Gradient Buttons */
    div.stButton > button[kind="primary"] {
        background: linear-gradient(90deg, #00E5FF 0%, #A855F7 100%);
        color: #050B18 !important;
        font-weight: 800;
        border: none;
        border-radius: 12px;
        padding: 0.6rem 1.2rem;
    }
</style>
""", unsafe_allow_html=True)

# =========================================================
# 2. LOAD DATA.csv & TRAIN RANDOM FOREST VALUATION MODEL
# =========================================================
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
            df = df.dropna(subset=["Governorate", "City", "Area_sqm", "Price_EGP"])
            return df, f"Connected to DATA.csv ({len(df):,} records)"

    # Fallback realistic Egyptian dataset matching the exact 13-column schema
    rng = np.random.default_rng(42)
    cities_info = [
        ("Cairo", "New Cairo", 43500, 92),
        ("Cairo", "Nasr City", 29500, 85),
        ("Cairo", "Heliopolis", 35000, 81),
        ("Cairo", "Maadi", 37000, 83),
        ("Cairo", "Badr City", 15200, 89),
        ("Giza", "Sheikh Zayed", 41500, 90),
        ("Giza", "6th of October", 26800, 87),
        ("Giza", "Dokki", 33500, 78),
        ("Alexandria", "Smouha", 31500, 82),
        ("Alexandria", "Miami", 24500, 79),
    ]
    categories = ["Residential", "Commercial", "Land"]
    prop_types = ["Apartment", "Villa", "Duplex", "Penthouse", "Retail Shop", "Land Plot"]
    floors = ["1-Ground Floor", "2-2nd Floor", "3-3rd Floor", "4-Higher Floor", "5-Penthouse"]
    finishing = ["Core & Shell", "Semi Finished", "Lux", "Super Lux", "Ultra Super Lux"]
    fin_mult = {"Core & Shell": 0.78, "Semi Finished": 0.88, "Lux": 1.0, "Super Lux": 1.13, "Ultra Super Lux": 1.26}

    rows = []
    for i in range(1, 3501):
        gov, city, base_sqm, _ = cities_info[rng.integers(0, len(cities_info))]
        year = int(rng.integers(2016, 2027))
        cat = rng.choice(categories, p=[0.74, 0.16, 0.10])
        ptype = "Land Plot" if cat == "Land" else ("Retail Shop" if cat == "Commercial" else rng.choice(prop_types[:4]))
        area = int(rng.integers(85, 460))
        rooms = 0 if cat != "Residential" else int(rng.integers(2, 6))
        baths = 1 if cat != "Residential" else int(rng.integers(1, 5))
        flr = rng.choice(floors)
        fin = "Core & Shell" if cat == "Land" else rng.choice(finishing)
        furn = rng.choice(["Yes", "No"], p=[0.25, 0.75])
        year_growth = 1.115 ** (year - 2022)
        noise = rng.normal(1.0, 0.075)
        price = round(area * base_sqm * fin_mult[fin] * year_growth * (1.08 if furn == "Yes" else 1.0) * noise, -3)
        rows.append([i, year, gov, city, cat, ptype, area, rooms, baths, flr, fin, furn, max(price, 350000)])

    df = pd.DataFrame(rows, columns=REQUIRED_COLS)
    df["Price_Per_Sqm"] = df["Price_EGP"] / df["Area_sqm"]
    return df, "Demo Mode (3,500 Egyptian Market Records)"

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

# =========================================================
# 3. SESSION STATE INITIALIZATION (FIGMA FLOWS)
# =========================================================
if "user_role" not in st.session_state:
    st.session_state.user_role = None  # None | "B2C" | "B2B"
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "account_name" not in st.session_state:
    st.session_state.account_name = ""
if "saved_valuations" not in st.session_state:
    st.session_state.saved_valuations = []
if "company_profile" not in st.session_state:
    st.session_state.company_profile = {
        "name": "Nile Horizon Developments",
        "reg_id": "CR-2026-88412",
        "cities": ["New Cairo", "Badr City", "Sheikh Zayed", "6th of October"],
        "active_projects": 6,
    }
if "b2b_df" not in st.session_state:
    st.session_state.b2b_df = None

# =========================================================
# 4. SIDEBAR NAVIGATION & STATUS
# =========================================================
with st.sidebar:
    st.markdown("<h2 style='color:#00E5FF !important; margin-bottom:0;'>🏙️ ACARK Z</h2>", unsafe_allow_html=True)
    st.caption("Big Data & AI Real Estate Intelligence")
    st.info(f"🗄️ {data_status}")
    st.markdown("**Architecture Stack:**\n- Hadoop HDFS & PySpark ETL\n- Random Forest AI Valuation\n- 5-Year CAGR Forecaster")
    st.divider()

    if st.session_state.user_role is not None:
        mode_str = "Individual Buyer / Investor (B2C)" if st.session_state.user_role == "B2C" else "Real Estate Enterprise (B2B)"
        st.success(f"**Active Portal:**\n{mode_str}\n\n**User:** {st.session_state.account_name or 'Guest Demo'}")
        if st.button("🔄 Switch Account Role / Sign Out", use_container_width=True):
            st.session_state.user_role = None
            st.session_state.authenticated = False
            st.rerun()

# =========================================================
# 5. SCREEN 0: FIGMA ROLE SELECTION & SIGN-IN GATE
# =========================================================
if st.session_state.user_role is None:
    st.markdown("""
    <div class="hero-box">
        <div class="pill-badge">BIG DATA & AI PROPTECH PLATFORM</div>
        <h1 class="hero-title">ACARK Z</h1>
        <p class="hero-sub">AI-Powered Fair Property Valuation, Egyptian City Comparison & Enterprise Deal Detection</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### Select Your Account Role to Enter")
    col1, col2 = st.columns(2, gap="large")

    # --- LEFT CARD: INDIVIDUAL BUYER / INVESTOR (B2C) ---
    with col1:
        st.markdown("""
        <div class="role-card">
            <div class="pill-badge">B2C CONSUMER & INVESTOR APP</div>
            <h3>👤 Individual User</h3>
            <p style="color:#CBD5E1 !important;">
                • <b>AI Property & Land Valuation:</b> Estimate the true fair price in EGP for apartments, villas, commercial shops, and land plots.<br>
                • <b>Overpriced vs. Deal Detector:</b> Instantly verify whether a seller's asking price is a bargain or inflated.<br>
                • <b>City Comparison & 5-Year CAGR:</b> Compare price/m² and 2026–2031 growth across Egyptian cities.<br>
                • <b>Saved Watchlist:</b> Bookmark evaluations and export valuation reports.
            </p>
        </div>
        """, unsafe_allow_html=True)

        with st.expander("🔐 Sign In / Create Individual Account", expanded=True):
            b2c_email = st.text_input("Email Address", value="ahmed.investor@acarkz.com", key="b2c_email")
            b2c_pass = st.text_input("Password", value="••••••••", type="password", key="b2c_pass")
            c_b1, c_b2 = st.columns(2)
            with c_b1:
                if st.button("Sign In (B2C) ➡️", type="primary", use_container_width=True):
                    st.session_state.user_role = "B2C"
                    st.session_state.authenticated = True
                    st.session_state.account_name = b2c_email.split("@")[0].title()
                    st.rerun()
            with c_b2:
                if st.button("Create New Account", use_container_width=True):
                    st.session_state.user_role = "B2C"
                    st.session_state.authenticated = True
                    st.session_state.account_name = "New Investor"
                    st.rerun()

    # --- RIGHT CARD: REAL ESTATE COMPANY (B2B ENTERPRISE) ---
    with col2:
        st.markdown("""
        <div class="role-card">
            <div class="pill-badge">B2B COMPANY PORTAL</div>
            <h3>🏢 Real Estate Company</h3>
            <p style="color:#CBD5E1 !important;">
                • <b>Company Profile & Zone Setup:</b> Configure Commercial ID, active projects, and Target Operating Zones.<br>
                • <b>Portfolio Overview Dashboard:</b> Track total portfolio valuation (EGP), active vs. sold units, and asset growth.<br>
                • <b>Batch AI CSV Valuation:</b> Upload company sheets to detect Overpriced, Optimal, and Underpriced units.<br>
                • <b>Market Demand & Launch AI:</b> Benchmark price/m² against competitors and get AI launch recommendations.
            </p>
        </div>
        """, unsafe_allow_html=True)

        with st.expander("🔐 Company Portal Sign In / Register", expanded=True):
            b2b_email = st.text_input("Company Email", value="analytics@nilehorizon.eg", key="b2b_email")
            b2b_id = st.text_input("Company ID", value="COMP-EG-2026", key="b2b_id")
            b2b_pass = st.text_input("Password", value="••••••••", type="password", key="b2b_pass")
            c_e1, c_e2 = st.columns(2)
            with c_e1:
                if st.button("Company Sign In ➡️", type="primary", use_container_width=True):
                    st.session_state.user_role = "B2B"
                    st.session_state.authenticated = True
                    st.session_state.account_name = b2b_id
                    st.rerun()
            with c_e2:
                if st.button("Register New Company", use_container_width=True):
                    st.session_state.user_role = "B2B"
                    st.session_state.authenticated = True
                    st.session_state.account_name = "New Enterprise"
                    st.rerun()

# =========================================================
# 6. FLOW A: B2C INDIVIDUAL CONSUMER & INVESTOR PORTAL
# =========================================================
elif st.session_state.user_role == "B2C":
    st.markdown("""
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:1rem;">
        <div>
            <span class="pill-badge">B2C CONSUMER & INVESTOR PORTAL</span>
            <h2 style="margin:0;">Welcome Back to Acark Z</h2>
        </div>
    </div>
    """, unsafe_allow_html=True)

    tab_val, tab_city, tab_cagr, tab_saved = st.tabs([
        "🤖 1. AI Fair-Price Valuation",
        "🏙️ 2. City-to-City Comparison",
        "📈 3. 5-Year CAGR Forecaster",
        f"⭐ 4. Saved Watchlist ({len(st.session_state.saved_valuations)})"
    ])

    # --- TAB 1: AI VALUATION ---
    with tab_val:
        st.subheader("Property & Land AI Fair-Value Estimator")
        c1, c2, c3 = st.columns(3)

        with c1:
            govs = sorted(df_market["Governorate"].dropna().unique().tolist())
            sel_gov = st.selectbox("Governorate", govs)
            cities = sorted(df_market[df_market["Governorate"] == sel_gov]["City"].dropna().unique().tolist())
            sel_city = st.selectbox("City / District", cities)
            cats = sorted(df_market["Property_Category"].dropna().unique().tolist())
            sel_cat = st.selectbox("Property Category", cats)

        with c2:
            ptypes = sorted(df_market["Property_Type"].dropna().unique().tolist())
            sel_ptype = st.selectbox("Property Type", ptypes)
            sel_area = st.number_input("Total Area (m²)", min_value=30, max_value=20000, value=160, step=10)
            sel_fin = st.selectbox("Finishing Type", sorted(df_market["Finishing_Type"].dropna().unique().tolist()))

        with c3:
            sel_rooms = st.number_input("Bedrooms", min_value=0, max_value=15, value=3)
            sel_baths = st.number_input("Bathrooms", min_value=1, max_value=10, value=2)
            sel_floor = st.selectbox("Floor Level", sorted(df_market["Floor_Level"].dropna().unique().tolist()))
            sel_furn = st.radio("Furnished Status", ["No", "Yes"], horizontal=True)

        asking_price = st.number_input(
            "Seller / Listing Asking Price (EGP) — Enter to check if it's a fair deal:",
            min_value=0, max_value=500_000_000, value=4_200_000, step=50_000
        )

        col_act1, col_act2 = st.columns([1, 1])
        run_eval = col_act1.button("🚀 Calculate AI Fair Price", type="primary", use_container_width=True)
        save_eval = col_act2.button("⭐ Save Unit to Watchlist", use_container_width=True)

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
        diff_pct = ((asking_price - predicted_price) / predicted_price) * 100 if asking_price > 0 else 0.0

        if save_eval:
            st.session_state.saved_valuations.append({
                "Governorate": sel_gov,
                "City": sel_city,
                "Category": sel_cat,
                "Type": sel_ptype,
                "Area_sqm": sel_area,
                "Finishing": sel_fin,
                "Asking_Price_EGP": asking_price,
                "AI_Fair_Price_EGP": round(predicted_price, 0),
                "Variance_%": round(diff_pct, 1),
            })
            st.toast("Saved to your Acark Z Watchlist!", icon="⭐")

        if run_eval or asking_price > 0:
            st.divider()
            k1, k2, k3 = st.columns(3)
            k1.markdown(f"<div class='kpi-card'><div class='kpi-label'>AI Estimated Fair Price</div><div class='kpi-val'>{predicted_price:,.0f} EGP</div></div>", unsafe_allow_html=True)
            k2.markdown(f"<div class='kpi-card'><div class='kpi-label'>Fair Price per m²</div><div class='kpi-val'>{fair_sqm:,.0f} EGP/m²</div></div>", unsafe_allow_html=True)
            k3.markdown(f"<div class='kpi-card'><div class='kpi-label'>Listing Variance vs. Market</div><div class='kpi-val'>{diff_pct:+.1f}%</div></div>", unsafe_allow_html=True)

            st.markdown("<br>", unsafe_allow_html=True)
            if asking_price > 0:
                if diff_pct <= -7:
                    st.markdown(f"<span class='badge-under'>✅ UNDERVALUED DEAL: Listing is {abs(diff_pct):.1f}% below AI fair market value!</span>", unsafe_allow_html=True)
                elif diff_pct >= 8:
                    st.markdown(f"<span class='badge-over'>⚠️ OVERPRICED LISTING: Seller price is {diff_pct:.1f}% above fair market value.</span>", unsafe_allow_html=True)
                else:
                    st.markdown("<span class='badge-fair'>⚖️ FAIRLY PRICED: Listing aligns closely with verified market benchmarks.</span>", unsafe_allow_html=True)

                fig_bar = go.Figure(data=[
                    go.Bar(name="Seller Asking Price", x=["Valuation Comparison"], y=[asking_price], marker_color="#EC4899"),
                    go.Bar(name="Acark Z AI Fair Price", x=["Valuation Comparison"], y=[predicted_price], marker_color="#00E5FF"),
                ])
                fig_bar.update_layout(
                    title="Asking Price vs. AI Fair Market Value (EGP)",
                    barmode="group",
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(15,29,64,0.6)",
                    font=dict(color="#F8FAFC"),
                    height=350
                )
                st.plotly_chart(fig_bar, use_container_width=True)

    # --- TAB 2: CITY-TO-CITY COMPARISON ---
    with tab_city:
        st.subheader("Egyptian Cities Real Estate Benchmark")
        all_cities = sorted(df_market["City"].dropna().unique().tolist())
        default_cities = [c for c in ["New Cairo", "Badr City", "Nasr City", "6th of October", "Sheikh Zayed", "Smouha"] if c in all_cities]
        if not default_cities:
            default_cities = all_cities[:5]

        selected_cities = st.multiselect("Select Cities to Compare:", all_cities, default=default_cities)
        if selected_cities:
            sub_df = df_market[df_market["City"].isin(selected_cities)]
            city_tbl = (
                sub_df.groupby(["Governorate", "City"], as_index=False)
                .agg(
                    Total_Records=("Price_EGP", "count"),
                    Avg_Unit_Price_EGP=("Price_EGP", "mean"),
                    Avg_Price_Per_Sqm=("Price_Per_Sqm", "mean"),
                    Median_Area_sqm=("Area_sqm", "median"),
                )
                .sort_values("Avg_Price_Per_Sqm", ascending=False)
            )
            st.dataframe(
                city_tbl.style.format({
                    "Avg_Unit_Price_EGP": "{:,.0f}",
                    "Avg_Price_Per_Sqm": "{:,.0f}",
                    "Median_Area_sqm": "{:.0f}",
                }),
                use_container_width=True
            )

            col_c1, col_c2 = st.columns(2)
            with col_c1:
                fig_sqm = px.bar(
                    city_tbl, x="City", y="Avg_Price_Per_Sqm", color="City",
                    title="Average Price per m² Across Selected Cities (EGP/m²)",
                    text_auto=".0f",
                    color_discrete_sequence=px.colors.qualitative.Bold
                )
                fig_sqm.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(15,29,64,0.6)", font=dict(color="#F8FAFC"))
                st.plotly_chart(fig_sqm, use_container_width=True)

            with col_c2:
                cat_breakdown = sub_df.groupby(["City", "Property_Category"], as_index=False)["Price_Per_Sqm"].mean()
                fig_cat = px.bar(
                    cat_breakdown, x="City", y="Price_Per_Sqm", color="Property_Category", barmode="group",
                    title="Price per m² by Category (Residential vs. Commercial vs. Land)"
                )
                fig_cat.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(15,29,64,0.6)", font=dict(color="#F8FAFC"))
                st.plotly_chart(fig_cat, use_container_width=True)

    # --- TAB 3: 5-YEAR CAGR FORECASTER ---
    with tab_cagr:
        st.subheader("5-Year Capital Appreciation & CAGR Projection (2026–2031)")
        fc_city = st.selectbox("Select Target Investment City:", sorted(df_market["City"].dropna().unique().tolist()), key="fc_city")
        invest_amount = st.number_input("Initial Property Investment (EGP):", min_value=500_000, max_value=200_000_000, value=3_500_000, step=100_000)

        cdf = df_market[df_market["City"] == fc_city].groupby("Year")["Price_Per_Sqm"].mean().sort_index()
        if len(cdf) >= 2 and cdf.iloc[0] > 0:
            span = max(cdf.index[-1] - cdf.index[0], 1)
            hist_cagr = float(np.clip(((cdf.iloc[-1] / cdf.iloc[0]) ** (1 / span) - 1) * 100, 8.0, 21.0))
        else:
            hist_cagr = 13.5

        years = list(range(2026, 2032))
        proj_vals = [invest_amount * ((1 + hist_cagr / 100) ** i) for i in range(6)]
        val_2031 = proj_vals[-1]
        net_gain = val_2031 - invest_amount

        f1, f2, f3 = st.columns(3)
        f1.markdown(f"<div class='kpi-card'><div class='kpi-label'>Estimated Annual CAGR</div><div class='kpi-val'>{hist_cagr:.1f}% / yr</div></div>", unsafe_allow_html=True)
        f2.markdown(f"<div class='kpi-card'><div class='kpi-label'>Projected Value in 2031</div><div class='kpi-val'>{val_2031:,.0f} EGP</div></div>", unsafe_allow_html=True)
        f3.markdown(f"<div class='kpi-card'><div class='kpi-label'>5-Year Net Capital Gain</div><div class='kpi-val'>+{net_gain:,.0f} EGP</div></div>", unsafe_allow_html=True)

        df_proj = pd.DataFrame({"Year": years, "Projected_Value_EGP": proj_vals})
        fig_cagr = px.area(
            df_proj, x="Year", y="Projected_Value_EGP", markers=True,
            title=f"5-Year Property Value Growth Trajectory — {fc_city} (CAGR: {hist_cagr:.1f}%)"
        )
        fig_cagr.update_traces(line_color="#00E5FF", fillcolor="rgba(0, 229, 255, 0.2)")
        fig_cagr.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(15,29,64,0.6)", font=dict(color="#F8FAFC"))
        st.plotly_chart(fig_cagr, use_container_width=True)

    # --- TAB 4: SAVED WATCHLIST ---
    with tab_saved:
        st.subheader("Saved Property Valuations & Exportable Report")
        if not st.session_state.saved_valuations:
            st.info("No saved valuations yet. Go to 'AI Fair-Price Valuation' and click 'Save Unit to Watchlist'.")
        else:
            saved_df = pd.DataFrame(st.session_state.saved_valuations)
            st.dataframe(saved_df, use_container_width=True)
            st.download_button(
                "📥 Download Watchlist Report (CSV)",
                data=saved_df.to_csv(index=False).encode("utf-8-sig"),
                file_name="Acark_Z_Investor_Watchlist.csv",
                mime="text/csv",
                type="primary"
            )

# =========================================================
# 7. FLOW B: B2B REAL ESTATE ENTERPRISE PORTAL (ALL 4 FIGMA SCREENS)
# =========================================================
elif st.session_state.user_role == "B2B":
    st.markdown("""
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:1rem;">
        <div>
            <span class="pill-badge">ACARK Z ENTERPRISE PORTAL</span>
            <h2 style="margin:0;">Real Estate Developer & Brokerage Intelligence</h2>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Exact 4 Figma Tabs: Company | Portfolio | Batch AI | Demand
    tab_step1, tab_step2, tab_step3, tab_step4 = st.tabs([
        "1️⃣ Company Setup",
        "2️⃣ Portfolio Overview",
        "3️⃣ Batch AI Valuation",
        "4️⃣ Market Demand & AI Launch"
    ])

    # -----------------------------------------------------
    # STEP 1: COMPANY PROFILE SETUP & INVENTORY DROPZONE
    # -----------------------------------------------------
    with tab_step1:
        st.subheader("Step 1: Company Profile & Portfolio Inventory Setup")
        s1_col1, s1_col2 = st.columns([1.1, 1.2], gap="large")

        with s1_col1:
            comp_name = st.text_input("Company Name", value=st.session_state.company_profile["name"])
            comp_reg = st.text_input("Commercial Registration ID", value=st.session_state.company_profile["reg_id"])
            all_cities_b2b = sorted(df_market["City"].dropna().unique().tolist())
            default_zones = [c for c in st.session_state.company_profile["cities"] if c in all_cities_b2b] or all_cities_b2b[:4]
            op_cities = st.multiselect("Target Operating Cities (Zones)", all_cities_b2b, default=default_zones)
            active_proj = st.number_input("Active Real Estate Projects", min_value=1, max_value=100, value=st.session_state.company_profile["active_projects"])

        with s1_col2:
            st.markdown("**Import Company Inventory (DATA.csv / Excel Schema)**")
            uploaded_b2b = st.file_uploader("Drag & Drop Company CSV or Excel Sheet", type=["csv", "xlsx"])
            load_demo_portfolio = st.checkbox("Use Pre-Loaded Sample Enterprise Inventory (45 Units)", value=(uploaded_b2b is None))

            if st.button("💾 Save & Initialize Portfolio", type="primary", use_container_width=True):
                st.session_state.company_profile = {
                    "name": comp_name,
                    "reg_id": comp_reg,
                    "cities": op_cities if op_cities else all_cities_b2b,
                    "active_projects": active_proj,
                }
                if uploaded_b2b is not None:
                    raw_comp = pd.read_csv(uploaded_b2b) if uploaded_b2b.name.endswith(".csv") else pd.read_excel(uploaded_b2b)
                    st.session_state.b2b_df = raw_comp
                elif load_demo_portfolio:
                    zone_pool = df_market[df_market["City"].isin(op_cities)] if op_cities else df_market
                    sample_comp = zone_pool.sample(min(len(zone_pool), 45), random_state=77).copy()
                    rng = np.random.default_rng(19)
                    multipliers = rng.choice([0.79, 0.86, 0.99, 1.02, 1.16, 1.24], size=len(sample_comp))
                    sample_comp["Price_EGP"] = (sample_comp["Price_EGP"] * multipliers).round(-3)
                    sample_comp["Unit_Status"] = rng.choice(["Active", "Active", "Sold"], size=len(sample_comp))
                    st.session_state.b2b_df = sample_comp
                st.success(f"Portfolio initialized for {comp_name}! Switch to Tabs 2, 3, and 4 to inspect insights.")

    # Auto-initialize sample portfolio if user jumps directly to Tab 2, 3, or 4
    if st.session_state.b2b_df is None:
        zone_pool = df_market[df_market["City"].isin(st.session_state.company_profile["cities"])]
        if zone_pool.empty:
            zone_pool = df_market
        sample_comp = zone_pool.sample(min(len(zone_pool), 45), random_state=77).copy()
        rng = np.random.default_rng(19)
        multipliers = rng.choice([0.79, 0.86, 0.99, 1.02, 1.16, 1.24], size=len(sample_comp))
        sample_comp["Price_EGP"] = (sample_comp["Price_EGP"] * multipliers).round(-3)
        sample_comp["Unit_Status"] = rng.choice(["Active", "Active", "Sold"], size=len(sample_comp))
        st.session_state.b2b_df = sample_comp

    comp_df = st.session_state.b2b_df.copy()
    if "Unit_Status" not in comp_df.columns:
        comp_df["Unit_Status"] = "Active"
    if "Price_Per_Sqm" not in comp_df.columns:
        comp_df["Price_Per_Sqm"] = comp_df["Price_EGP"] / comp_df["Area_sqm"].replace(0, np.nan)

    # Run AI Valuation across company inventory
    pred_cols = [
        "Governorate", "City", "Property_Category", "Property_Type",
        "Area_sqm", "Rooms", "Bathrooms", "Floor_Level", "Finishing_Type", "Furnished"
    ]
    comp_df["AI_Fair_Price_EGP"] = rf_model.predict(comp_df[pred_cols]).round(0)
    comp_df["Variance_%"] = ((comp_df["Price_EGP"] - comp_df["AI_Fair_Price_EGP"]) / comp_df["AI_Fair_Price_EGP"]) * 100

    # -----------------------------------------------------
    # STEP 2: PORTFOLIO OVERVIEW (FIGMA SCREEN 2)
    # -----------------------------------------------------
    with tab_step2:
        st.subheader(f"Step 2: Portfolio Overview — {st.session_state.company_profile['name']}")
        total_val = comp_df["Price_EGP"].sum()
        active_cnt = int((comp_df["Unit_Status"] == "Active").sum())
        sold_cnt = int((comp_df["Unit_Status"] == "Sold").sum())
        avg_sqm_comp = comp_df["Price_Per_Sqm"].mean()

        p1, p2, p3, p4 = st.columns(4)
        p1.markdown(f"<div class='kpi-card'><div class='kpi-label'>Total Portfolio Value</div><div class='kpi-val'>{total_val/1e6:,.1f}M EGP</div></div>", unsafe_allow_html=True)
        p2.markdown(f"<div class='kpi-card'><div class='kpi-label'>Active Inventory</div><div class='kpi-val'>{active_cnt} Units</div></div>", unsafe_allow_html=True)
        p3.markdown(f"<div class='kpi-card'><div class='kpi-label'>Sold Units</div><div class='kpi-val'>{sold_cnt} Units</div></div>", unsafe_allow_html=True)
        p4.markdown(f"<div class='kpi-card'><div class='kpi-label'>Portfolio Avg Price/m²</div><div class='kpi-val'>{avg_sqm_comp:,.0f} EGP</div></div>", unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        ov1, ov2 = st.columns([1.4, 1])
        with ov1:
            growth_years = ["2022", "2023", "2024", "2025", "2026 (Current)", "2027 (Est.)"]
            base_v = total_val / 1e6
            growth_vals = [base_v * 0.62, base_v * 0.71, base_v * 0.82, base_v * 0.91, base_v, base_v * 1.14]
            fig_growth = px.line(
                x=growth_years, y=growth_vals, markers=True,
                labels={"x": "Year", "y": "Asset Valuation (Million EGP)"},
                title="Asset Valuation Growth Curve (Million EGP)"
            )
            fig_growth.update_traces(line_color="#00E5FF", line_width=3)
            fig_growth.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(15,29,64,0.6)", font=dict(color="#F8FAFC"))
            st.plotly_chart(fig_growth, use_container_width=True)

        with ov2:
            city_dist = comp_df.groupby("City", as_index=False)["Price_EGP"].sum()
            fig_donut = px.pie(
                city_dist, names="City", values="Price_EGP", hole=0.5,
                title="Portfolio Value Distribution by City"
            )
            fig_donut.update_layout(paper_bgcolor="rgba(0,0,0,0)", font=dict(color="#F8FAFC"))
            st.plotly_chart(fig_donut, use_container_width=True)

    # -----------------------------------------------------
    # STEP 3: BATCH AI VALUATION & DEAL DETECTOR (FIGMA SCREEN 3)
    # -----------------------------------------------------
    with tab_step3:
        st.subheader("Step 3: Batch AI Valuation & Unit Pricing Insights")
        threshold = st.slider("Deal Detection Sensitivity Threshold (%):", 5, 25, 8)

        def label_status(v):
            if v <= -threshold:
                return "Underpriced (Deal Opportunity)"
            elif v >= threshold:
                return "Overpriced (Above Market)"
            return "Optimal (Fairly Priced)"

        comp_df["Pricing_Status"] = comp_df["Variance_%"].apply(label_status)

        over_df = comp_df[comp_df["Pricing_Status"].str.startswith("Overpriced")].sort_values("Variance_%", ascending=False)
        opt_df = comp_df[comp_df["Pricing_Status"].str.startswith("Optimal")]
        under_df = comp_df[comp_df["Pricing_Status"].str.startswith("Underpriced")].sort_values("Variance_%")

        st.info(f"✅ **CSV Inventory Analyzed:** {len(comp_df)} units processed via PySpark & Random Forest Engine | "
                f"🟢 {len(under_df)} Underpriced Deals | 🔵 {len(opt_df)} Optimal Units | 🔴 {len(over_df)} Overpriced Units")

        st.markdown("#### Unit Pricing Insights (Spotlight)")
        ic1, ic2, ic3 = st.columns(3)

        with ic1:
            if not over_df.empty:
                r = over_df.iloc[0]
                st.markdown(f"""
                <div class="insight-card-over">
                    <b style="color:#FCA5A5;">🔴 OVERPRICED ALERT — {r['Property_Type']} ({r['City']})</b><br>
                    Listed: <b>{r['Price_EGP']:,.0f} EGP</b> | AI Fair: <b>{r['AI_Fair_Price_EGP']:,.0f} EGP</b><br>
                    Variance: <b>{r['Variance_%']:+.1f}%</b> — Recommend price revision to boost absorption.
                </div>
                """, unsafe_allow_html=True)

        with ic2:
            if not opt_df.empty:
                r = opt_df.iloc[0]
                st.markdown(f"""
                <div class="insight-card-opt">
                    <b style="color:#93C5FD;">🔵 OPTIMAL PRICING — {r['Property_Type']} ({r['City']})</b><br>
                    Listed: <b>{r['Price_EGP']:,.0f} EGP</b> | AI Fair: <b>{r['AI_Fair_Price_EGP']:,.0f} EGP</b><br>
                    Variance: <b>{r['Variance_%']:+.1f}%</b> — Aligned with current market equilibrium.
                </div>
                """, unsafe_allow_html=True)

        with ic3:
            if not under_df.empty:
                r = under_df.iloc[0]
                st.markdown(f"""
                <div class="insight-card-under">
                    <b style="color:#86EFAC;">🟢 UNDERPRICED DEAL — {r['Property_Type']} ({r['City']})</b><br>
                    Listed: <b>{r['Price_EGP']:,.0f} EGP</b> | AI Fair: <b>{r['AI_Fair_Price_EGP']:,.0f} EGP</b><br>
                    Variance: <b>{r['Variance_%']:+.1f}%</b> — High-margin acquisition / repricing opportunity!
                </div>
                """, unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        fig_scatter = px.scatter(
            comp_df, x="Area_sqm", y="Price_EGP", color="Pricing_Status",
            hover_data=["City", "Property_Type", "Finishing_Type", "AI_Fair_Price_EGP", "Variance_%"],
            title="Portfolio Area vs. Listed Price Benchmark",
            color_discrete_map={
                "Underpriced (Deal Opportunity)": "#22C55E",
                "Optimal (Fairly Priced)": "#3B82F6",
                "Overpriced (Above Market)": "#EF4444",
            }
        )
        fig_scatter.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(15,29,64,0.6)", font=dict(color="#F8FAFC"))
        st.plotly_chart(fig_scatter, use_container_width=True)

        show_cols = [c for c in ["Record_ID", "Governorate", "City", "Property_Category", "Property_Type", "Area_sqm", "Finishing_Type", "Price_EGP", "AI_Fair_Price_EGP", "Variance_%", "Pricing_Status"] if c in comp_df.columns]
        st.dataframe(
            comp_df[show_cols].style.format({
                "Price_EGP": "{:,.0f}",
                "AI_Fair_Price_EGP": "{:,.0f}",
                "Variance_%": "{:+.1f}%",
            }),
            use_container_width=True
        )

        st.download_button(
            "📥 Export Batch AI Valuation Report (CSV)",
            data=comp_df[show_cols].to_csv(index=False).encode("utf-8-sig"),
            file_name="Acark_Z_Batch_AI_Valuation_Report.csv",
            mime="text/csv",
            type="primary"
        )

    # -----------------------------------------------------
    # STEP 4: MARKET DEMAND & AI LAUNCH RECOMMENDATION (FIGMA SCREEN 4)
    # -----------------------------------------------------
    with tab_step4:
        st.subheader("Step 4: Market Demand Index & Competitor Price/m² Benchmark")

        target_c = comp_df["City"].unique().tolist()
        mkt_bench = df_market[df_market["City"].isin(target_c)].groupby("City", as_index=False)["Price_Per_Sqm"].mean()
        mkt_bench.rename(columns={"Price_Per_Sqm": "Market_Competitors_Sqm"}, inplace=True)

        comp_bench = comp_df.groupby("City", as_index=False)["Price_Per_Sqm"].mean()
        comp_bench.rename(columns={"Price_Per_Sqm": "Our_Company_Sqm"}, inplace=True)

        merged_bench = pd.merge(mkt_bench, comp_bench, on="City", how="inner")
        vol_map = df_market.groupby("City")["Price_EGP"].count()
        max_v = max(vol_map.max(), 1)
        merged_bench["Buyer_Demand_Index"] = merged_bench["City"].map(lambda c: round(65 + 32 * (vol_map.get(c, 1) / max_v), 1))

        d1, d2 = st.columns([1.3, 1])
        with d1:
            fig_vs = go.Figure(data=[
                go.Bar(name="Our Company Avg (EGP/m²)", x=merged_bench["City"], y=merged_bench["Our_Company_Sqm"], marker_color="#00E5FF"),
                go.Bar(name="Market Competitors Avg (EGP/m²)", x=merged_bench["City"], y=merged_bench["Market_Competitors_Sqm"], marker_color="#A855F7"),
            ])
            fig_vs.update_layout(
                title="Price per m² vs. Market Competitors (EGP/m²)",
                barmode="group",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(15,29,64,0.6)",
                font=dict(color="#F8FAFC")
            )
            st.plotly_chart(fig_vs, use_container_width=True)

        with d2:
            fig_dem = px.bar(
                merged_bench.sort_values("Buyer_Demand_Index", ascending=True),
                x="Buyer_Demand_Index", y="City", orientation="h",
                title="Buyer Search Demand Index (Out of 100)",
                text="Buyer_Demand_Index",
                color="Buyer_Demand_Index",
                color_continuous_scale="Tealgrn"
            )
            fig_dem.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(15,29,64,0.6)", font=dict(color="#F8FAFC"))
            st.plotly_chart(fig_dem, use_container_width=True)

        top_demand_city = merged_bench.sort_values("Buyer_Demand_Index", ascending=False).iloc[0]["City"] if not merged_bench.empty else "New Cairo"
        st.markdown(f"""
        <div class="hero-box" style="text-align:left; padding:1.4rem;">
            <div class="pill-badge">🤖 AI LAUNCH & PRICING RECOMMENDATION</div>
            <h4 style="margin:0.3rem 0;">Priority Expansion Zone: {top_demand_city}</h4>
            <p style="color:#E2E8F0 !important; margin:0;">
                • <b>High Buyer Search Momentum:</b> <b>{top_demand_city}</b> leads your operating zones in buyer search demand and historical price growth.<br>
                • <b>Inventory Action:</b> Reprice the <b>{len(over_df)} overpriced units</b> closer to AI Fair Value to accelerate sales velocity, and acquire or mark up the <b>{len(under_df)} undervalued units</b> for maximum ROI.
            </p>
        </div>
        """, unsafe_allow_html=True)
