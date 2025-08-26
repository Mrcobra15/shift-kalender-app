import streamlit as st
import pandas as pd
from datetime import datetime, date, time, timedelta
from dateutil.relativedelta import relativedelta

st.set_page_config(page_title="Shift Kalender Calculator", page_icon="🗓️", layout="wide")

# ---------- helpers ----------
def parse_hhmm(s: str) -> time:
    s = s.strip()
    h, m = s.split(":")
    return time(int(h), int(m))

def hours_between(start: time, end: time) -> float:
    dt0 = datetime.combine(date.today(), start)
    dt1 = datetime.combine(date.today(), end)
    if dt1 <= dt0:  # einde na middernacht
        dt1 += timedelta(days=1)
    return round((dt1 - dt0).total_seconds() / 3600.0, 2)

def month_dates(year: int, month: int):
    d0 = date(year, month, 1)
    d1 = d0 + relativedelta(months=1)
    d = d0
    while d < d1:
        yield d
        d += timedelta(days=1)

def ensure_session():
    if "shiftcodes" not in st.session_state:
        st.session_state.shiftcodes = {
            "vv": ("06:45", "14:51"),   # vroege shift
            "ln": ("15:00", "23:06"),  # late nacht
            "Fdrecup": (None, None),   # betaalde feestdag
        }
    if "data" not in st.session_state:
        st.session_state.data = pd.DataFrame()

ensure_session()

# ---------- sidebar ----------
with st.sidebar:
    st.header("📅 Maand kiezen")
    today = date.today()
    colA, colB = st.columns(2)
    year = colA.number_input("Jaar", min_value=2000, max_value=2100, value=today.year, step=1)
    month = colB.number_input("Maand", min_value=1, max_value=12, value=today.month, step=1)

    st.divider()
    st.header("⚙️ Shiftcodes beheren")

    with st.form("shift_form", clear_on_submit=False):
        code = st.text_input("Code (bv. vv, ln)").strip()
        start = st.text_input("Start (HH:MM, leeg = 0u)", value="")
        einde = st.text_input("Einde (HH:MM, leeg = 0u)", value="")
        submitted = st.form_submit_button("Opslaan")
        if submitted:
            if code:
                s = start.strip() or None
                e = einde.strip() or None
                st.session_state.shiftcodes[code] = (s, e)
                st.success(f"Shiftcode '{code}' opgeslagen.")

    st.write("📌 Beschikbare codes:")
    st.json(st.session_state.shiftcodes)

# ---------- hoofd ----------
st.title("🗓️ Shift Kalender Calculator")

# initialiseer maand
key_for_month = f"{year}-{month:02d}"
if st.session_state.data.empty or st.session_state.data.get("MaandKey", pd.Series(dtype=str)).ne(key_for_month).all():
    rows = []
    for d in month_dates(year, month):
        rows.append({
            "Datum": pd.to_datetime(d),
            "Dag": d.strftime("%a"),
            "Code": "",
            "ExtraUren": 0.0,
            "Notities": "",
        })
    df = pd.DataFrame(rows)
    df["MaandKey"] = key_for_month
    st.session_state.data = df
else:
    df = st.session_state.data.copy()

st.markdown("### Maandoverzicht")
edited = st.data_editor(
    df[["Datum", "Dag", "Code", "ExtraUren", "Notities"]],
    num_rows="fixed",
    hide_index=True,
    use_container_width=True,
    key="editor"
)

df[["Datum", "Dag", "Code", "ExtraUren", "Notities"]] = edited

# berekeningen
def calc_hours(code: str) -> float:
    code = (code or "").strip()
    sc = st.session_state.shiftcodes.get(code)
    if not sc:
        return 0.0
    s, e = sc
    if s is None and e is None:
        return 0.0
    return hours_between(parse_hhmm(s), parse_hhmm(e))

df["ShiftUren"] = df["Code"].apply(calc_hours)
df["TotaalUren"] = (df["ShiftUren"].fillna(0) + df["ExtraUren"].fillna(0)).round(2)
df["Week"] = df["Datum"].dt.isocalendar().week.astype(int)

# resultaten
st.subheader("📊 Resultaten")
col1, col2, col3 = st.columns(3)
col1.metric("Maand totaal", f"{df['TotaalUren'].sum():.2f} u")
col2.metric("Gemiddeld / dag", f"{df.loc[df['TotaalUren']>0,'TotaalUren'].mean():.2f} u" if (df["TotaalUren"]>0).any() else "0.00 u")
col3.metric("Dagen gewerkt", int((df["TotaalUren"]>0).sum()))

st.markdown("#### Per week")
per_week = df.groupby("Week", as_index=False)["TotaalUren"].sum().sort_values("Week")
st.dataframe(per_week, use_container_width=True)

st.markdown("#### Detail")
st.dataframe(df[["Datum", "Dag", "Code", "ShiftUren", "ExtraUren", "TotaalUren", "Week", "Notities"]].sort_values("Datum"), use_container_width=True)

# export
csv_bytes = df.to_csv(index=False).encode("utf-8")
st.download_button("⬇️ Download CSV", data=csv_bytes, file_name=f"shift_overzicht_{year}_{month:02d}.csv", mime="text/csv")
