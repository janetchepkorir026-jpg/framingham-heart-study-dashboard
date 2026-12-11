from pathlib import Path
from io import BytesIO

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st


# -----------------------------------------------------------------------------
# Page setup and styling
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Framingham Heart Study Dashboard",
    page_icon="❤️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .main-title {font-size: 2.15rem; font-weight: 750; margin-bottom: 0.1rem;}
      .sub-title {color: #64748b; margin-top: 0; margin-bottom: 1.2rem;}
      div[data-testid="stMetric"] {
          background: rgba(128,128,128,0.07);
          border: 1px solid rgba(128,128,128,0.17);
          padding: 13px 16px;
          border-radius: 12px;
      }
      .small-note {font-size: 0.88rem; color: #64748b;}
    </style>
    """,
    unsafe_allow_html=True,
)


# -----------------------------------------------------------------------------
# Data loading and helper functions
# -----------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def read_csv_bytes(file_bytes: bytes) -> pd.DataFrame:
    """Read an uploaded or bundled CSV file and return a fresh DataFrame."""
    return pd.read_csv(BytesIO(file_bytes), low_memory=False)


def load_bundled_csv() -> pd.DataFrame | None:
    """Load fhs.csv if it is saved beside app.py or in a data/ folder."""
    base_dir = Path(__file__).resolve().parent
    possible_paths = [base_dir / "fhs.csv", base_dir / "data" / "fhs.csv"]
    for path in possible_paths:
        if path.exists() and path.is_file():
            return read_csv_bytes(path.read_bytes())
    return None


def clean_yes_no(series: pd.Series) -> pd.Series:
    """Normalize Yes/No values without changing the underlying DataFrame."""
    return series.astype("string").str.strip().str.lower()


def yes_count(series: pd.Series) -> int:
    return int((clean_yes_no(series) == "yes").sum())


def yes_percent(series: pd.Series) -> float:
    values = clean_yes_no(series)
    valid = values.isin(["yes", "no"])
    if valid.sum() == 0:
        return 0.0
    return float((values[valid] == "yes").mean() * 100)


def numeric_columns(frame: pd.DataFrame, suffix: str | None = None) -> list[str]:
    cols = frame.select_dtypes(include=np.number).columns.tolist()
    if suffix:
        cols = [c for c in cols if c.endswith(suffix)]
    return cols


def show_empty_chart_message(message: str) -> None:
    st.info(message)


def make_outcome_summary(frame: pd.DataFrame, outcome_cols: list[str]) -> pd.DataFrame:
    rows = []
    for col in outcome_cols:
        if col in frame.columns:
            rows.append(
                {
                    "Outcome": col.replace("_", " ").upper(),
                    "Number recorded Yes": yes_count(frame[col]),
                    "Percentage Yes": yes_percent(frame[col]),
                }
            )
    return pd.DataFrame(rows)


# -----------------------------------------------------------------------------
# Header and data source
# -----------------------------------------------------------------------------
st.markdown('<p class="main-title">❤️ Framingham Heart Study Dashboard</p>', unsafe_allow_html=True)
st.markdown(
    '<p class="sub-title">Interactive exploratory analysis of participant characteristics, '
    'cardiovascular outcomes and repeated examinations.</p>',
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Data source")
    uploaded_file = st.file_uploader(
        "Upload your FHS CSV file",
        type=["csv"],
        help="Upload fhs.csv. Alternatively, place fhs.csv beside app.py in your GitHub project.",
    )

if uploaded_file is not None:
    try:
        raw_df = read_csv_bytes(uploaded_file.getvalue())
        source_label = uploaded_file.name
    except Exception as exc:
        st.error(f"I could not read that CSV file: {exc}")
        st.stop()
else:
    try:
        raw_df = load_bundled_csv()
    except Exception as exc:
        st.error(f"The bundled fhs.csv file could not be read: {exc}")
        st.stop()

    if raw_df is None:
        st.info(
            "Upload your **fhs.csv** file using the control in the left sidebar. "
            "For automatic loading after deployment, save the file beside `app.py` "
            "in your GitHub repository."
        )
        st.stop()
    source_label = "fhs.csv (bundled with the app)"

if raw_df.empty:
    st.error("The uploaded CSV has no rows. Please check the file and upload it again.")
    st.stop()

# Work on a copy. Convert expected numeric fields safely if a CSV stores them as text.
df = raw_df.copy()
for column in df.columns:
    if column.lower().startswith(("age", "bmi", "sysbp", "diabp", "totchol", "glucose", "heartrte", "cigpday", "time")):
        df[column] = pd.to_numeric(df[column], errors="coerce")

required_for_core = ["age1", "sex1"]
missing_core = [col for col in required_for_core if col not in df.columns]
if missing_core:
    st.error(
        "This file does not appear to have the expected FHS baseline columns: "
        + ", ".join(missing_core)
    )
    st.stop()

# -----------------------------------------------------------------------------
# Sidebar filters
# -----------------------------------------------------------------------------
with st.sidebar:
    st.divider()
    st.header("Dashboard filters")

    page = st.radio(
        "Choose a section",
        ["Overview", "Risk factors", "Cardiovascular outcomes", "Changes over time", "Explore data"],
        index=0,
    )

    sex_values = sorted(df["sex1"].dropna().astype(str).unique().tolist())
    sex_options = ["All"] + sex_values
    selected_sex = st.selectbox("Baseline sex", sex_options, index=0)

    ages = pd.to_numeric(df["age1"], errors="coerce").dropna()
    if not ages.empty:
        age_min = int(np.floor(ages.min()))
        age_max = int(np.ceil(ages.max()))
        if age_min == age_max:
            selected_age_range = (age_min, age_max)
            st.caption(f"Baseline age: {age_min}")
        else:
            selected_age_range = st.slider(
                "Baseline age range",
                min_value=age_min,
                max_value=age_max,
                value=(age_min, age_max),
            )
    else:
        selected_age_range = (0, 200)

    smoke_filter = "All"
    if "cursmoke1" in df.columns:
        smoke_options = ["All"] + sorted(df["cursmoke1"].dropna().astype(str).unique().tolist())
        smoke_filter = st.selectbox("Baseline smoking", smoke_options, index=0)

    diabetes_filter = "All"
    if "diabetes1" in df.columns:
        diabetes_options = ["All"] + sorted(df["diabetes1"].dropna().astype(str).unique().tolist())
        diabetes_filter = st.selectbox("Baseline diabetes", diabetes_options, index=0)

# Apply filters
filtered = df.copy()
if selected_sex != "All":
    filtered = filtered[filtered["sex1"].astype(str) == selected_sex]
filtered_age = pd.to_numeric(filtered["age1"], errors="coerce")
filtered = filtered[filtered_age.between(selected_age_range[0], selected_age_range[1], inclusive="both")]
if smoke_filter != "All" and "cursmoke1" in filtered.columns:
    filtered = filtered[filtered["cursmoke1"].astype(str) == smoke_filter]
if diabetes_filter != "All" and "diabetes1" in filtered.columns:
    filtered = filtered[filtered["diabetes1"].astype(str) == diabetes_filter]

if filtered.empty:
    st.warning("No records match the selected filters. Change the filters in the sidebar.")
    st.stop()

# Outcomes available in the uploaded file
outcome_candidates = ["death", "angina", "hospmi", "mi_fchd", "anychd", "stroke", "cvd", "hyperten"]
outcome_cols = [col for col in outcome_candidates if col in filtered.columns]

st.caption(f"Data source: **{source_label}**  |  Showing **{len(filtered):,}** of **{len(df):,}** records")

# -----------------------------------------------------------------------------
# Overview
# -----------------------------------------------------------------------------
if page == "Overview":
    st.subheader("Dataset overview")
    metric_cols = st.columns(4)
    metric_cols[0].metric("Filtered participants", f"{len(filtered):,}")
    metric_cols[1].metric("Mean baseline age", f"{filtered['age1'].mean():.1f} years")

    if "bmi1" in filtered.columns and filtered["bmi1"].notna().any():
        metric_cols[2].metric("Mean baseline BMI", f"{filtered['bmi1'].mean():.1f}")
    else:
        metric_cols[2].metric("Mean baseline BMI", "Not available")

    if "anychd" in filtered.columns:
        metric_cols[3].metric("Any CHD recorded", f"{yes_count(filtered['anychd']):,}", f"{yes_percent(filtered['anychd']):.1f}% of valid records")
    else:
        metric_cols[3].metric("Any CHD recorded", "Not available")

    left, right = st.columns(2)
    with left:
        st.markdown("#### Baseline age distribution")
        fig = px.histogram(
            filtered,
            x="age1",
            nbins=25,
            labels={"age1": "Age at baseline (years)"},
            template="plotly_white",
        )
        fig.update_layout(margin=dict(l=10, r=10, t=20, b=10), yaxis_title="Participants")
        st.plotly_chart(fig, use_container_width=True)

    with right:
        st.markdown("#### Participants by baseline sex")
        sex_data = filtered["sex1"].fillna("Unknown").astype(str).value_counts().rename_axis("Sex").reset_index(name="Participants")
        fig = px.bar(sex_data, x="Sex", y="Participants", text="Participants", template="plotly_white")
        fig.update_layout(margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig, use_container_width=True)

    left, right = st.columns(2)
    with left:
        st.markdown("#### Baseline BMI distribution")
        if "bmi1" in filtered.columns and filtered["bmi1"].notna().any():
            fig = px.histogram(filtered, x="bmi1", nbins=25, labels={"bmi1": "BMI"}, template="plotly_white")
            fig.update_layout(margin=dict(l=10, r=10, t=20, b=10), yaxis_title="Participants")
            st.plotly_chart(fig, use_container_width=True)
        else:
            show_empty_chart_message("No usable baseline BMI values are available.")

    with right:
        st.markdown("#### Selected cardiovascular outcomes")
        summary = make_outcome_summary(filtered, ["anychd", "cvd", "stroke", "death"])
        if not summary.empty:
            fig = px.bar(
                summary,
                x="Outcome",
                y="Percentage Yes",
                text=summary["Percentage Yes"].map(lambda x: f"{x:.1f}%"),
                labels={"Percentage Yes": "Percentage recorded Yes"},
                template="plotly_white",
            )
            fig.update_layout(margin=dict(l=10, r=10, t=20, b=10), yaxis_range=[0, 100])
            st.plotly_chart(fig, use_container_width=True)
        else:
            show_empty_chart_message("No cardiovascular outcome columns were found.")

    with st.expander("Dataset quality snapshot"):
        missing = filtered.isna().sum().sort_values(ascending=False)
        missing = missing[missing > 0].head(15)
        if not missing.empty:
            missing_df = missing.rename("Missing values").reset_index().rename(columns={"index": "Variable"})
            missing_df["Missing (%)"] = (missing_df["Missing values"] / len(filtered) * 100).round(1)
            st.dataframe(missing_df, use_container_width=True, hide_index=True)
        else:
            st.success("No missing values were found in the filtered records.")

# -----------------------------------------------------------------------------
# Risk factor analysis
# -----------------------------------------------------------------------------
elif page == "Risk factors":
    st.subheader("Baseline risk-factor analysis")
    st.caption("This section describes recorded characteristics; it does not estimate personal medical risk.")

    risk_cols = [c for c in ["cursmoke1", "diabetes1", "bpmeds1", "prevchd1", "prevhyp1"] if c in filtered.columns]
    if risk_cols:
        risk_rows = []
        display_names = {
            "cursmoke1": "Currently smoking",
            "diabetes1": "Diabetes recorded",
            "bpmeds1": "Using blood-pressure medication",
            "prevchd1": "Previous CHD",
            "prevhyp1": "Previous hypertension",
        }
        for col in risk_cols:
            risk_rows.append({"Risk factor": display_names.get(col, col), "Percentage Yes": yes_percent(filtered[col]), "Number Yes": yes_count(filtered[col])})
        risk_df = pd.DataFrame(risk_rows).sort_values("Percentage Yes", ascending=False)
        fig = px.bar(
            risk_df,
            x="Percentage Yes",
            y="Risk factor",
            orientation="h",
            text=risk_df["Percentage Yes"].map(lambda x: f"{x:.1f}%"),
            labels={"Percentage Yes": "Percentage recorded Yes"},
            template="plotly_white",
        )
        fig.update_layout(yaxis={"categoryorder": "total ascending"}, xaxis_range=[0, 100], margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(risk_df, use_container_width=True, hide_index=True)
    else:
        show_empty_chart_message("No recognised baseline risk-factor columns were found.")

    st.markdown("#### Blood pressure and cholesterol")
    available_measurements = [c for c in ["sysbp1", "diabp1", "totchol1", "bmi1", "glucose1", "heartrte1"] if c in filtered.columns and filtered[c].notna().any()]
    if available_measurements:
        selected_measure = st.selectbox("Select a baseline measurement", available_measurements, index=0)
        measure_labels = {
            "sysbp1": "Systolic blood pressure",
            "diabp1": "Diastolic blood pressure",
            "totchol1": "Total cholesterol",
            "bmi1": "BMI",
            "glucose1": "Glucose",
            "heartrte1": "Heart rate",
        }
        fig = px.histogram(
            filtered.dropna(subset=[selected_measure]),
            x=selected_measure,
            nbins=30,
            labels={selected_measure: measure_labels.get(selected_measure, selected_measure)},
            template="plotly_white",
        )
        fig.update_layout(yaxis_title="Participants", margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig, use_container_width=True)
    else:
        show_empty_chart_message("No usable numeric baseline measurements were found.")

    if "bmi1" in filtered.columns:
        bmi_data = filtered[["bmi1"]].dropna().copy()
        if not bmi_data.empty:
            bmi_data["BMI group (descriptive) "] = pd.cut(
                bmi_data["bmi1"],
                bins=[-np.inf, 18.5, 25, 30, np.inf],
                labels=["Below 18.5", "18.5–24.9", "25.0–29.9", "30 or above"],
                right=False,
            )
            st.markdown("#### Descriptive BMI group counts")
            st.caption("Groups use conventional BMI cut-points for descriptive grouping only; they are not a diagnosis.")
            bmi_counts = bmi_data["BMI group (descriptive) "].value_counts(dropna=False).rename_axis("BMI group").reset_index(name="Participants")
            fig = px.bar(bmi_counts, x="BMI group", y="Participants", text="Participants", template="plotly_white")
            fig.update_layout(margin=dict(l=10, r=10, t=20, b=10))
            st.plotly_chart(fig, use_container_width=True)

    st.markdown("#### Explore relationships between baseline measurements")
    numeric_base = [c for c in numeric_columns(filtered, suffix="1") if c not in {"age1"} and filtered[c].notna().sum() > 1]
    if "age1" in filtered.columns and filtered["age1"].notna().sum() > 1:
        numeric_base = ["age1"] + numeric_base
    if len(numeric_base) >= 2:
        x_col, y_col = st.columns(2)
        x_choice = x_col.selectbox("X-axis", numeric_base, index=0, key="risk_x")
        y_default = 1 if len(numeric_base) > 1 else 0
        y_choice = y_col.selectbox("Y-axis", numeric_base, index=y_default, key="risk_y")
        colour_options = [None] + [c for c in ["sex1", "cursmoke1", "diabetes1"] if c in filtered.columns]
        colour_choice = st.selectbox("Colour points by", colour_options, format_func=lambda x: "None" if x is None else x, key="risk_colour")
        plot_data = filtered.dropna(subset=[x_choice, y_choice])
        fig = px.scatter(plot_data, x=x_choice, y=y_choice, color=colour_choice, opacity=0.65, template="plotly_white")
        fig.update_layout(margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig, use_container_width=True)
    else:
        show_empty_chart_message("At least two numeric baseline measurements are needed for a scatter plot.")

# -----------------------------------------------------------------------------
# Cardiovascular outcomes
# -----------------------------------------------------------------------------
elif page == "Cardiovascular outcomes":
    st.subheader("Recorded cardiovascular outcomes")
    st.caption("Percentages are calculated among records with a Yes/No value for each outcome.")

    summary = make_outcome_summary(filtered, outcome_cols)
    if summary.empty:
        show_empty_chart_message("No recognised outcome columns were found in this file.")
    else:
        left, right = st.columns([1.25, 1])
        with left:
            fig = px.bar(
                summary.sort_values("Percentage Yes"),
                x="Percentage Yes",
                y="Outcome",
                orientation="h",
                text=summary.sort_values("Percentage Yes")["Percentage Yes"].map(lambda x: f"{x:.1f}%"),
                labels={"Percentage Yes": "Percentage recorded Yes"},
                template="plotly_white",
            )
            fig.update_layout(xaxis_range=[0, 100], margin=dict(l=10, r=10, t=20, b=10))
            st.plotly_chart(fig, use_container_width=True)
        with right:
            st.dataframe(summary, use_container_width=True, hide_index=True)

    if "timechd" in filtered.columns and filtered["timechd"].notna().any():
        st.markdown("#### Follow-up time for CHD")
        time_data = filtered[["timechd"]].dropna()
        if "anychd" in filtered.columns:
            time_data = time_data.join(clean_yes_no(filtered["anychd"]).rename("Any CHD"), how="left")
            time_data["Any CHD"] = time_data["Any CHD"].map({"yes": "Yes", "no": "No"}).fillna("Unknown")
            fig = px.histogram(time_data, x="timechd", color="Any CHD", nbins=30, barmode="overlay", opacity=0.75, labels={"timechd": "Recorded follow-up time"}, template="plotly_white")
        else:
            fig = px.histogram(time_data, x="timechd", nbins=30, labels={"timechd": "Recorded follow-up time"}, template="plotly_white")
        fig.update_layout(yaxis_title="Participants", margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig, use_container_width=True)
        st.caption("Follow-up values are displayed as stored in the dataset; this chart is not a survival model.")

    st.markdown("#### Outcomes by age group")
    if "age1" in filtered.columns and outcome_cols:
        age_outcomes = filtered[["age1"] + outcome_cols].copy()
        age_outcomes["Age group"] = pd.cut(
            age_outcomes["age1"],
            bins=[0, 40, 50, 60, 70, 80, np.inf],
            labels=["Under 40", "40–49", "50–59", "60–69", "70–79", "80+"],
            right=False,
        )
        selected_outcome = st.selectbox("Select outcome", outcome_cols, index=0)
        age_rows = []
        for group, group_df in age_outcomes.groupby("Age group", observed=False):
            if group_df.empty:
                continue
            age_rows.append({"Age group": str(group), "Percentage Yes": yes_percent(group_df[selected_outcome]), "Participants": len(group_df)})
        age_summary = pd.DataFrame(age_rows)
        if not age_summary.empty:
            fig = px.bar(age_summary, x="Age group", y="Percentage Yes", text=age_summary["Percentage Yes"].map(lambda x: f"{x:.1f}%"), labels={"Percentage Yes": "% recorded Yes"}, template="plotly_white")
            fig.update_layout(yaxis_range=[0, 100], margin=dict(l=10, r=10, t=20, b=10))
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(age_summary, use_container_width=True, hide_index=True)

# -----------------------------------------------------------------------------
# Longitudinal analysis
# -----------------------------------------------------------------------------
elif page == "Changes over time":
    st.subheader("Changes across examination periods")
    st.caption("Means are calculated from available non-missing values at each examination. The number of observations may differ by period.")

    wave_variables = {
        "Age": ["age1", "age2", "age3"],
        "Body mass index (BMI)": ["bmi1", "bmi2", "bmi3"],
        "Systolic blood pressure": ["sysbp1", "sysbp2", "sysbp3"],
        "Diastolic blood pressure": ["diabp1", "diabp2", "diabp3"],
        "Total cholesterol": ["totchol1", "totchol2", "totchol3"],
        "Glucose": ["glucose1", "glucose2", "glucose3"],
        "Heart rate": ["heartrte1", "heartrte2", "heartrte3"],
    }
    available_variables = [name for name, cols in wave_variables.items() if any(c in filtered.columns for c in cols)]
    if available_variables:
        variable_label = st.selectbox("Choose a variable", available_variables)
        selected_cols = wave_variables[variable_label]
        rows = []
        for period, col in enumerate(selected_cols, start=1):
            if col in filtered.columns:
                values = pd.to_numeric(filtered[col], errors="coerce").dropna()
                rows.append({
                    "Examination": f"Period {period}",
                    "Mean": values.mean() if not values.empty else np.nan,
                    "Median": values.median() if not values.empty else np.nan,
                    "Available observations": int(values.count()),
                })
        longitudinal = pd.DataFrame(rows)
        if longitudinal["Mean"].notna().any():
            fig = px.line(longitudinal, x="Examination", y="Mean", markers=True, labels={"Mean": f"Mean {variable_label.lower()}"}, template="plotly_white")
            fig.update_layout(margin=dict(l=10, r=10, t=20, b=10))
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(longitudinal.round(2), use_container_width=True, hide_index=True)
        else:
            show_empty_chart_message("There are no usable values for this variable across the examination periods.")
    else:
        show_empty_chart_message("No repeated numeric measurements with suffixes 1, 2 and 3 were identified.")

    st.markdown("#### Availability of repeated measurements")
    availability_rows = []
    for label, cols in wave_variables.items():
        for period, col in enumerate(cols, start=1):
            if col in filtered.columns:
                availability_rows.append({"Variable": label, "Examination": f"Period {period}", "Non-missing observations": int(filtered[col].notna().sum())})
    if availability_rows:
        availability = pd.DataFrame(availability_rows)
        fig = px.bar(availability, x="Variable", y="Non-missing observations", color="Examination", barmode="group", template="plotly_white")
        fig.update_layout(xaxis_tickangle=-25, margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig, use_container_width=True)

# -----------------------------------------------------------------------------
# Data explorer
# -----------------------------------------------------------------------------
elif page == "Explore data":
    st.subheader("Explore and download the filtered dataset")
    st.write(f"The current filters leave **{len(filtered):,} records** and **{filtered.shape[1]:,} columns**.")

    search_text = st.text_input("Find columns by name", placeholder="For example: age, bmi, cholesterol, stroke")
    visible_columns = filtered.columns.tolist()
    if search_text.strip():
        visible_columns = [c for c in visible_columns if search_text.lower() in c.lower()]

    chosen_columns = st.multiselect(
        "Columns to display",
        options=visible_columns,
        default=visible_columns[: min(12, len(visible_columns))],
    )
    if chosen_columns:
        st.dataframe(filtered[chosen_columns], use_container_width=True, hide_index=True)
    else:
        st.info("Select at least one column to display the table.")

    csv_bytes = filtered.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download filtered data as CSV",
        data=csv_bytes,
        file_name="fhs_filtered_data.csv",
        mime="text/csv",
        use_container_width=True,
    )

    st.markdown("#### Missing values by column")
    missing_table = filtered.isna().sum().rename("Missing values").reset_index().rename(columns={"index": "Column"})
    missing_table["Missing (%)"] = (missing_table["Missing values"] / len(filtered) * 100).round(1)
    missing_table = missing_table.sort_values("Missing (%)", ascending=False)
    st.dataframe(missing_table, use_container_width=True, hide_index=True)

# -----------------------------------------------------------------------------
# Footer
# -----------------------------------------------------------------------------
st.divider()
st.markdown(
    "<p class='small-note'>For education and exploratory data analysis only. This dashboard does not "
    "diagnose disease, predict an individual's health outcome, or replace advice from a qualified clinician.</p>",
    unsafe_allow_html=True,
)
