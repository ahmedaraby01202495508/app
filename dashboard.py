import os
import re

import duckdb
import plotly.express as px
import requests
import streamlit as st

st.set_page_config(
    page_title="Egypt Real Estate Market Analytics (2010 - 2026)",
    page_icon="🏢",
    layout="wide",
)

FILE_ID = (
    "1oAr9loa19zADgu7HAcP0A2To7U7A3aBZ"
)
LOCAL_FILE = "RealEstateWise_Egyptian_Dataset_2010_2026_Cleaned.csv"


def download_from_gdrive(
    file_id: str, destination: str
) -> None:
  session = requests.Session()
  url = "https://drive.usercontent.google.com/download"
  params = {
      "id": file_id,
      "export": "download",
      "confirm": "t",
  }
  response = session.get(
      url, params=params, stream=True, timeout=120
  )
  response.raise_for_status()

  if "text/html" in response.headers.get(
      "Content-Type", ""
  ):
    uuid_match = re.search(
        r'name="uuid"\s+value="([^"]+)"',
        response.text,
    )
    if uuid_match:
      params["uuid"] = uuid_match.group(1)
    response = session.get(
        url,
        params=params,
        stream=True,
        timeout=120,
    )
    response.raise_for_status()

  with open(destination, "wb") as f:
    for chunk in response.iter_content(
        chunk_size=32768
    ):
      if chunk:
        f.write(chunk)


@st.cache_resource
def init_database():
  if not os.path.exists(LOCAL_FILE) or (
      os.path.getsize(LOCAL_FILE) < 10000
  ):
    with st.spinner(
        "Downloading dataset from Google Drive"
        " (first-time setup)..."
    ):
      download_from_gdrive(FILE_ID, LOCAL_FILE)
  con = duckdb.connect(database=":memory:")
  con.execute("SET memory_limit='1GB';")
  con.execute("SET threads=4;")
  return con


con = init_database()

if not os.path.exists(LOCAL_FILE) or (
    os.path.getsize(LOCAL_FILE) < 10000
):
  st.error(
      "Failed to download the dataset from Google Drive. Check file sharing"
      " permissions."
  )
  st.stop()

source_sql = f"read_csv_auto('{LOCAL_FILE}', ignore_errors=true, sample_size=20000)"


@st.cache_data
def get_columns():
  return (
      con.execute(f"DESCRIBE SELECT * FROM {source_sql}")
      .df()["column_name"]
      .tolist()
  )


all_cols = get_columns()


def match_col(candidates):
  cols_map = {c.lower().strip(): c for c in all_cols}
  for cand in candidates:
    if cand.lower() in cols_map:
      return cols_map[cand.lower()]
  return None


city_col = match_col([
    "city",
    "location",
    "governorate",
    "region",
    "area_name",
    "district",
])
type_col = match_col(
    ["property_type", "type", "category", "unit_type"]
)
price_col = match_col(
    ["price", "total_price", "price_egp"]
)
area_col = match_col(
    ["area", "sqm", "area_sqm", "size", "surface_area"]
)
year_col = match_col(
    ["year", "listing_year", "date_year"]
)
date_col = match_col([
    "date",
    "listing_date",
    "created_at",
    "published_date",
])
finish_col = match_col(
    ["finishing", "finishing_condition", "condition"]
)

if year_col:
  year_expr = f'TRY_CAST("{year_col}" AS INT)'
elif date_col:
  year_expr = f'YEAR(TRY_CAST("{date_col}" AS DATE))'
else:
  year_expr = None

# --- Sidebar Filters ---
st.sidebar.header("🔍 Search Filters")
where_clauses = ["1=1"]
params = []

if city_col:
  cities = (
      con.execute(
          f'SELECT DISTINCT "{city_col}" FROM {source_sql}'
          f' WHERE "{city_col}" IS NOT NULL ORDER BY 1'
          " LIMIT 500"
      )
      .df()[city_col]
      .tolist()
  )
  selected_cities = st.sidebar.multiselect(
      "City / Location", cities, default=cities[:5]
  )
  if selected_cities:
    where_clauses.append(
        f'"{city_col}" IN'
        f' ({", ".join(["?"] * len(selected_cities))})'
    )
    params.extend(selected_cities)

if type_col:
  types = (
      con.execute(
          f'SELECT DISTINCT "{type_col}" FROM {source_sql}'
          f' WHERE "{type_col}" IS NOT NULL ORDER BY 1'
      )
      .df()[type_col]
      .tolist()
  )
  selected_types = st.sidebar.multiselect(
      "Property Type", types, default=types
  )
  if selected_types:
    where_clauses.append(
        f'"{type_col}" IN'
        f' ({", ".join(["?"] * len(selected_types))})'
    )
    params.extend(selected_types)

if finish_col:
  finishes = (
      con.execute(
          f'SELECT DISTINCT "{finish_col}" FROM'
          f' {source_sql} WHERE "{finish_col}" IS NOT NULL ORDER BY 1'
      )
      .df()[finish_col]
      .tolist()
  )
  selected_finishes = st.sidebar.multiselect(
      "Finishing Condition", finishes, default=finishes
  )
  if selected_finishes:
    where_clauses.append(
        f'"{finish_col}" IN'
        f' ({", ".join(["?"] * len(selected_finishes))})'
    )
    params.extend(selected_finishes)

if year_expr:
  yr_bounds = con.execute(
      f"SELECT MIN({year_expr}), MAX({year_expr}) FROM"
      f" {source_sql} WHERE {year_expr} BETWEEN 2000 AND"
      " 2030"
  ).fetchone()
  if (
      yr_bounds
      and yr_bounds[0] is not None
      and yr_bounds[0] < yr_bounds[1]
  ):
    yr_range = st.sidebar.slider(
        "Year Range",
        int(yr_bounds[0]),
        int(yr_bounds[1]),
        (int(yr_bounds[0]), int(yr_bounds[1])),
    )
    where_clauses.append(f"{year_expr} BETWEEN ? AND ?")
    params.extend([yr_range[0], yr_range[1]])

where_sql = " AND ".join(where_clauses)
price_expr = (
    f'TRY_CAST("{price_col}" AS DOUBLE)'
    if price_col
    else "NULL"
)
area_expr = (
    f'NULLIF(TRY_CAST("{area_col}" AS DOUBLE), 0)'
    if area_col
    else "NULL"
)
sqm_expr = (
    f"({price_expr} / {area_expr})"
    if (price_col and area_col)
    else "NULL"
)

# --- Header & KPIs ---
st.title(
    "🏢 Egypt Real Estate Market Analytics (2010 -"
    " 2026)"
)
st.markdown(
    "Interactive dashboard analyzing property prices,"
    " unit areas, and price per square meter across"
    " Egyptian cities."
)

kpi_query = f"""
    SELECT COUNT(*), AVG({price_expr}), AVG({sqm_expr}), AVG({area_expr})
    FROM {source_sql}
    WHERE {where_sql}
"""
total_rows, avg_price, avg_sqm, avg_area = con.execute(
    kpi_query, params
).fetchone()

if total_rows == 0:
  st.warning(
      "No properties match the selected filters. Try"
      " broadening your search criteria."
  )
  st.stop()

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Listings", f"{total_rows:,}")
k2.metric(
    "Average Price (EGP)",
    f"{avg_price:,.0f}" if avg_price else "N/A",
)
k3.metric(
    "Avg. Price / m² (EGP)",
    f"{avg_sqm:,.0f}" if avg_sqm else "N/A",
)
k4.metric(
    "Average Area (m²)",
    f"{avg_area:,.1f}" if avg_area else "N/A",
)

st.divider()

# --- Visualizations ---
col1, col2 = st.columns(2)

with col1:
  if city_col and price_col and area_col:
    df_city = con.execute(
        f"""
            SELECT "{city_col}" AS city, AVG({sqm_expr}) AS avg_sqm
            FROM {source_sql}
            WHERE {where_sql} AND {sqm_expr} IS NOT NULL
            GROUP BY 1
            ORDER BY 2 DESC
            LIMIT 12
        """,
        params,
    ).df()
    fig_city = px.bar(
        df_city,
        x="city",
        y="avg_sqm",
        title="Top 12 Cities by Average Price per m²",
        labels={
            "city": "City",
            "avg_sqm": "Avg. Price / m² (EGP)",
        },
        color="avg_sqm",
        color_continuous_scale="Blues",
    )
    st.plotly_chart(fig_city, use_container_width=True)

with col2:
  if year_expr and price_col:
    df_year = con.execute(
        f"""
            SELECT {year_expr} AS yr, MEDIAN({price_expr}) AS med_price
            FROM {source_sql}
            WHERE {where_sql} AND {price_expr} IS NOT NULL AND {year_expr} IS NOT NULL
            GROUP BY 1
            ORDER BY 1
        """,
        params,
    ).df()
    fig_year = px.line(
        df_year,
        x="yr",
        y="med_price",
        markers=True,
        title="Median Property Price Trend Over Years",
        labels={"yr": "Year", "med_price": "Median Price (EGP)"},
    )
    st.plotly_chart(fig_year, use_container_width=True)

col3, col4 = st.columns(2)

with col3:
  if type_col:
    df_type = con.execute(
        f"""
            SELECT "{type_col}" AS prop_type, COUNT(*) AS cnt
            FROM {source_sql}
            WHERE {where_sql} AND "{type_col}" IS NOT NULL
            GROUP BY 1
            ORDER BY 2 DESC
        """,
        params,
    ).df()
    fig_pie = px.pie(
        df_type,
        names="prop_type",
        values="cnt",
        hole=0.45,
        title="Property Distribution by Type",
    )
    st.plotly_chart(fig_pie, use_container_width=True)

with col4:
  if area_col and price_col:
    finish_select = (
        f', "{finish_col}" AS finish' if finish_col else ""
    )
    df_sample = con.execute(
        f"""
            SELECT {area_expr} AS area_val, {price_expr} AS price_val {finish_select}
            FROM {source_sql}
            WHERE {where_sql} AND {area_expr} IS NOT NULL AND {price_expr} IS NOT NULL
            USING SAMPLE 4000
        """,
        params,
    ).df()
    fig_scatter = px.scatter(
        df_sample,
        x="area_val",
        y="price_val",
        color="finish" if finish_col else None,
        opacity=0.6,
        title=(
            "Area vs. Price Correlation (4,000 Sampled"
            " Listings)"
        ),
        labels={"area_val": "Area (m²)", "price_val": "Price (EGP)"},
    )
    st.plotly_chart(
        fig_scatter, use_container_width=True
    )

# --- Data Preview ---
with st.expander(
    "📋 Preview Filtered Data (First 200 Rows)"
):
  preview_df = con.execute(
      f"SELECT * FROM {source_sql} WHERE {where_sql} LIMIT"
      " 200",
      params,
  ).df()
  st.dataframe(preview_df, use_container_width=True)
