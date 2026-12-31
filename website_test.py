import streamlit as st
import streamlit.components.v1 as components
import base64
import pandas as pd
import os
from datetime import date, timedelta
import glob
import re
from PIL import Image

# Set to Wide Mode
st.set_page_config(layout="wide")

def show_chart(image_path: str, width: int | None = None, container=None,
               max_width: int = 1100, max_height: int = 520) -> None:
    """Fit charts within 1,100 x 520 pixels without changing PNGs or table sizing."""
    target = st if container is None else container
    try:
        with Image.open(image_path) as image:
            image_width, image_height = image.size
        width_limit = min(max_width, width) if width is not None else max_width
        scale = min(1, width_limit / image_width, max_height / image_height)
        display_width = max(1, int(image_width * scale))
        target.image(image_path, width=display_width)
    except (OSError, ValueError) as error:
        target.error(f"Unable to display chart {os.path.basename(image_path)}: {error}")

# Inject light gray theme with markdown

# Inject light gray theme and compact table style with markdown
st.markdown("""
    <style>
    .stApp {
        background-color: #e6e6e6;  /* Light gray background */
        color: #000000;  /* Black text */
    }

    .block-container {
        padding: 1.5rem 2rem;
    }

    .stTabs [role="tablist"] {
        background-color: #d9d9d9;
    }

    .stTabs [role="tab"] {
        color: #333;
        font-weight: bold;
    }

    h1, h2, h3, h4 {
        color: #1a1a1a;
    }

    /* Compact table style for all tables */
    div[data-testid="stDataFrame"] table {
        font-size: 0.85em !important;
    }
    div[data-testid="stDataFrame"] th, 
    div[data-testid="stDataFrame"] td {
        padding: 2px 4px !important;
        word-break: break-word;
    }
    </style>
""", unsafe_allow_html=True)

# Title
st.title("Stock Market Dashboard")

# Password protection for viewership
import streamlit as st

def check_password():
    def password_entered():
        if st.session_state["password"] == "Hockey1996$":
            st.session_state["password_correct"] = True
        else:
            st.session_state["password_correct"] = False

    if "password_correct" not in st.session_state:
        st.session_state["password_correct"] = False

    if not st.session_state["password_correct"]:
        st.text_input("Enter password", type="password", on_change=password_entered, key="password")
        if "password" in st.session_state and not st.session_state["password_correct"]:
            st.error("Password incorrect")
        st.stop()

check_password()


def find_matching_column(df: pd.DataFrame, candidates: list[str]) -> str | None:
    normalized_map = {
        str(col).strip().lower().replace(" ", "").replace("_", ""): col
        for col in df.columns
    }
    for candidate in candidates:
        key = candidate.strip().lower().replace(" ", "").replace("_", "")
        if key in normalized_map:
            return normalized_map[key]
    return None


def prepare_unusual_volume_table(volume_stats: pd.DataFrame) -> pd.DataFrame:
    columns = ["TICKER", "DATE", "TODAYS_RELATIVE_VOLUME"]
    missing_columns = [column for column in columns if column not in volume_stats.columns]
    if missing_columns:
        raise ValueError(
            "Volume stats file is missing required columns: " + ", ".join(missing_columns)
        )
    table = volume_stats[columns].copy()
    table["TODAYS_RELATIVE_VOLUME"] = pd.to_numeric(
        table["TODAYS_RELATIVE_VOLUME"], errors="coerce",
    )
    return (
        table.loc[table["TODAYS_RELATIVE_VOLUME"] > 1.99]
        .sort_values("TODAYS_RELATIVE_VOLUME", ascending=False)
        .reset_index(drop=True)
    )


def _directory_asset_score(path: str) -> int:
    return (
        len(glob.glob(os.path.join(path, "*.png")))
        + len(glob.glob(os.path.join(path, "*.xlsx")))
    )


def resolve_data_dir() -> str:
    script_dir = os.path.dirname(__file__)
    parent_dir = os.path.dirname(script_dir)
    candidates = [
        os.path.join(script_dir, "uploads"),
        os.path.join(script_dir, "uplaods"),
        os.path.join(script_dir, "stock-dashboard", "uploads"),
        os.path.join(parent_dir, "uploads"),
        os.path.join(parent_dir, "stock-dashboard", "uploads"),
    ]
    existing = [path for path in candidates if os.path.isdir(path)]
    if existing:
        return max(existing, key=_directory_asset_score)
    return script_dir


def is_valid_png(file_path: str) -> bool:
    try:
        if os.path.getsize(file_path) <= 8:
            return False
        with open(file_path, "rb") as image_file:
            return image_file.read(8) == b"\x89PNG\r\n\x1a\n"
    except OSError:
        return False


def latest_valid_png(pattern: str, exclude_substring: str | None = None) -> str | None:
    matches = glob.glob(pattern)
    if exclude_substring:
        matches = [path for path in matches if exclude_substring not in os.path.basename(path)]
    valid_matches = [path for path in matches if is_valid_png(path)]
    if valid_matches:
        return max(valid_matches, key=os.path.getmtime)
    return None


def render_daily_close_strength_donut(df: pd.DataFrame) -> None:
    ticker_column = find_matching_column(df, ["TICKER"])
    strength_column = find_matching_column(df, ["D_CLOSE_STRENGTH"])
    if ticker_column is None or strength_column is None:
        st.warning("Daily close strength graphic requires TICKER and D_CLOSE_STRENGTH columns.")
        return

    chart_df = df[[ticker_column, strength_column]].copy()
    chart_df[strength_column] = pd.to_numeric(chart_df[strength_column], errors="coerce")
    valid_rows = (
        chart_df[ticker_column].notna()
        & chart_df[ticker_column].astype(str).str.strip().ne("")
        & chart_df[strength_column].between(0, 100)
    )
    excluded_count = int((~valid_rows).sum())
    chart_df = chart_df.loc[valid_rows].drop_duplicates(subset=[ticker_column])
    if chart_df.empty:
        st.warning("No tickers with valid daily close strength values (0-100) to chart.")
        return

    total = len(chart_df)
    above_count = int((chart_df[strength_column] > 50).sum())
    below_count = total - above_count
    above_pct = above_count / total * 100
    below_pct = below_count / total * 100
    st.markdown("#### Daily Close Strength - % of Tickers")
    components.html(
        f"""
        <div style="font-family:Arial,sans-serif; text-align:center; color:#111111;">
          <svg width="220" height="220" viewBox="0 0 180 180" role="img"
               aria-label="Daily close strength: {above_pct:.1f}% above 50%, {below_pct:.1f}% at or below 50%">
            <circle cx="90" cy="90" r="64" fill="none" stroke="#E74C3C" stroke-width="26" />
            <circle cx="90" cy="90" r="64" fill="none" stroke="#2ECC71" stroke-width="26"
                    pathLength="100" stroke-dasharray="{above_pct:.6f} {100 - above_pct:.6f}"
                    transform="rotate(-90 90 90)" />
            <text x="90" y="85" text-anchor="middle" font-size="11" font-weight="700">D_CLOSE</text>
            <text x="90" y="102" text-anchor="middle" font-size="11">{total} tickers</text>
          </svg>
          <div style="display:flex; flex-wrap:wrap; justify-content:center; gap:12px 28px; font-size:14px;">
            <span><span style="color:#2ECC71;">&#9679;</span>
              Above 50%: <b>{above_pct:.1f}%</b> ({above_count} tickers)</span>
            <span><span style="color:#E74C3C;">&#9679;</span>
              50% or below: <b>{below_pct:.1f}%</b> ({below_count} tickers)</span>
          </div>
        </div>
        """,
        height=290,
        scrolling=False,
    )
    st.caption(
        "Percentages use unique tickers with valid D_CLOSE_STRENGTH values (0-100). "
        "Exactly 50% is included in the 50% or below group."
    )
    if excluded_count:
        st.caption(f"Excluded {excluded_count} rows with missing tickers or missing/invalid daily close strength.")


def render_trend_pie_charts(df: pd.DataFrame) -> None:
    """Render pie charts for DAILY, WEEKLY, and MONTHLY BULL vs BEAR counts."""
    def polar_to_cartesian(center_x: float, center_y: float, radius: float, angle_in_degrees: float) -> tuple[float, float]:
        angle_in_radians = (angle_in_degrees - 90.0) * 3.141592653589793 / 180.0
        return (
            center_x + radius * float(__import__("math").cos(angle_in_radians)),
            center_y + radius * float(__import__("math").sin(angle_in_radians)),
        )

    def describe_arc(center_x: float, center_y: float, radius: float, start_angle: float, end_angle: float) -> str:
        start_x, start_y = polar_to_cartesian(center_x, center_y, radius, end_angle)
        end_x, end_y = polar_to_cartesian(center_x, center_y, radius, start_angle)
        large_arc_flag = "1" if end_angle - start_angle > 180 else "0"
        return (
            f"M {center_x} {center_y} "
            f"L {start_x:.2f} {start_y:.2f} "
            f"A {radius} {radius} 0 {large_arc_flag} 0 {end_x:.2f} {end_y:.2f} "
            "Z"
        )

    def create_pie_svg(bull_count: int, bear_count: int, title: str) -> str:
        total = bull_count + bear_count
        if total == 0:
            return f'<div style="text-align:center;"><p>{title}: No data</p></div>'

        bull_percentage = (bull_count / total) * 100
        bear_percentage = (bear_count / total) * 100

        center_x = 90.0
        center_y = 90.0
        radius = 65.0
        current_angle = 0.0
        svg_paths = []

        # Red arc for BEAR
        if bear_count > 0:
            sweep_angle = 360.0 * (bear_count / total)
            start_angle = current_angle
            end_angle = current_angle + sweep_angle
            if sweep_angle >= 359.99:
                path1 = describe_arc(center_x, center_y, radius, start_angle, start_angle + 180.0)
                path2 = describe_arc(center_x, center_y, radius, start_angle + 180.0, start_angle + 360.0)
                svg_paths.append(f'<path d="{path1}" fill="#E74C3C" stroke="#FFFFFF" stroke-width="2" />')
                svg_paths.append(f'<path d="{path2}" fill="#E74C3C" stroke="#FFFFFF" stroke-width="2" />')
            else:
                path = describe_arc(center_x, center_y, radius, start_angle, end_angle)
                svg_paths.append(f'<path d="{path}" fill="#E74C3C" stroke="#FFFFFF" stroke-width="2" />')
            current_angle = end_angle

        # Green arc for BULL
        if bull_count > 0:
            sweep_angle = 360.0 * (bull_count / total)
            start_angle = current_angle
            end_angle = current_angle + sweep_angle
            if sweep_angle >= 359.99:
                path1 = describe_arc(center_x, center_y, radius, start_angle, start_angle + 180.0)
                path2 = describe_arc(center_x, center_y, radius, start_angle + 180.0, start_angle + 360.0)
                svg_paths.append(f'<path d="{path1}" fill="#27AE60" stroke="#FFFFFF" stroke-width="2" />')
                svg_paths.append(f'<path d="{path2}" fill="#27AE60" stroke="#FFFFFF" stroke-width="2" />')
            else:
                path = describe_arc(center_x, center_y, radius, start_angle, end_angle)
                svg_paths.append(f'<path d="{path}" fill="#27AE60" stroke="#FFFFFF" stroke-width="2" />')

        svg = f'''
        <div style="display:flex; flex-direction:column; align-items:center; margin:0.5rem 0;">
          <svg width="180" height="180" viewBox="0 0 180 180" role="img" aria-label="{title} pie chart">
            {''.join(svg_paths)}
            <text x="90" y="92" text-anchor="middle" font-size="11" font-weight="700" fill="#111111">{title}</text>
          </svg>
          <div style="text-align:center; font-size:0.75rem; color:#444444; margin-top:0.35rem;">
            <span style="color:#27AE60; font-weight:bold;">BULL: {bull_count}</span> | <span style="color:#E74C3C; font-weight:bold;">BEAR: {bear_count}</span>
          </div>
        </div>
        '''
        return svg

    timeframe_columns = [
        ('DAILY_CURRENT_TREND', 'DAILY'),
        ('WEEKLY_CURRENT_TREND', 'WEEKLY'),
        ('MONTHLY_CURRENT_TREND', 'MONTHLY'),
    ]

    pie_charts_html = '<div style="display:flex; justify-content:center; gap:1.5rem; margin:1rem 0; flex-wrap:wrap;">'
    
    for col_name, display_name in timeframe_columns:
        trend_column = None
        for column in df.columns:
            normalized = str(column).strip().upper().replace(" ", "_")
            if normalized == col_name:
                trend_column = column
                break

        if trend_column is None:
            continue

        trend_values = df[trend_column].dropna()
        bull_count = int((trend_values.str.upper() == 'BULL').sum())
        bear_count = int((trend_values.str.upper() == 'BEAR').sum())

        pie_charts_html += create_pie_svg(bull_count, bear_count, display_name)

    pie_charts_html += '</div>'
    components.html(pie_charts_html, height=360, scrolling=False)


def get_bull_minus_bear_score_from_xlsx(xlsx_path: str | None) -> int:
    if not xlsx_path:
        return -10**9

    try:
        df = pd.read_excel(xlsx_path)
    except Exception:
        return -10**9

    bull_pct_column = None
    for column in df.columns:
        normalized = str(column).strip().upper().replace(" ", "_")
        if normalized == "BULL_PCT":
            bull_pct_column = column
            break

    if bull_pct_column is None:
        return -10**9

    numeric_values = pd.to_numeric(df[bull_pct_column], errors="coerce").dropna().round(2)
    if numeric_values.empty:
        return -10**9

    green_count = int((numeric_values == 100.0).sum())
    red_count = int((numeric_values == 0.0).sum())
    return green_count - red_count


def get_latest_sector_xlsx(base_dir: str, sector_name: str) -> str | None:
    def build_sector_variants(name: str) -> set[str]:
        space_name = name.replace("_", " ")
        underscore_name = name.replace(" ", "_")
        return {
            name,
            space_name,
            underscore_name,
            space_name.title(),
            underscore_name.title(),
            space_name.upper(),
            underscore_name.upper(),
            space_name.lower(),
            underscore_name.lower(),
        }

    xlsx_matches = []
    for sector_variant in build_sector_variants(sector_name):
        xlsx_matches.extend(
            glob.glob(
                os.path.join(
                    base_dir,
                    f"CURRENT_TREND_SUMMARY_ALL_STOCKS_{sector_variant}_*.xlsx",
                )
            )
        )
    xlsx_matches = list(set(xlsx_matches))
    if not xlsx_matches:
        return None
    return max(xlsx_matches, key=os.path.getmtime)


def discover_industry_tokens(base_dir: str) -> list[str]:
    tokens: set[str] = set()
    xlsx_pattern = re.compile(
        r"^CURRENT_TREND_SUMMARY_ALL_STOCKS_INDUSTRIES_(.+)_(\d{2}_\d{2}_\d{4}|\d{4}-\d{2}-\d{2})\.xlsx$"
    )
    png_pattern = re.compile(
        r"^CURRENT_TREND_SUMMARY_TABLE_ALL_STOCKS_INDUSTRIES_(.+)_(\d{2}_\d{2}_\d{4}|\d{4}-\d{2}-\d{2})\.png$"
    )

    for path in glob.glob(os.path.join(base_dir, "CURRENT_TREND_SUMMARY_ALL_STOCKS_INDUSTRIES_*.xlsx")):
        match = xlsx_pattern.match(os.path.basename(path))
        if match:
            tokens.add(match.group(1))

    for path in glob.glob(os.path.join(base_dir, "CURRENT_TREND_SUMMARY_TABLE_ALL_STOCKS_INDUSTRIES_*.png")):
        match = png_pattern.match(os.path.basename(path))
        if match:
            tokens.add(match.group(1))

    return sorted(tokens)


def industry_label_from_token(token: str) -> str:
    return token.replace("_", " ").title()


def get_latest_industry_xlsx(base_dir: str, industry_token: str) -> str | None:
    matches = glob.glob(
        os.path.join(base_dir, f"CURRENT_TREND_SUMMARY_ALL_STOCKS_INDUSTRIES_{industry_token}_*.xlsx")
    )
    if not matches:
        return None
    return max(matches, key=os.path.getmtime)


def get_latest_industry_png(base_dir: str, industry_token: str) -> str | None:
    matches = glob.glob(
        os.path.join(base_dir, f"CURRENT_TREND_SUMMARY_TABLE_ALL_STOCKS_INDUSTRIES_{industry_token}_*.png")
    )
    valid_matches = [path for path in matches if is_valid_png(path)]
    if not valid_matches:
        return None
    return max(valid_matches, key=os.path.getmtime)


DATA_DIR = resolve_data_dir()

####################################################################################################################################################################

# Tabs
tab_calendar, tab1, tab_spy_vix, tab_spy_analysis, tab_ytd, tab_candle_strength, tab_beta, tab_fed_funds_spy, tab2, tab3, tab8, tab_market_cap, tab9, tab_drawdown, tab_52_week, tab_intraday_statistics, tab11 = st.tabs([
                                                          "Calendar", "Seasonality", "SPY/VIX Analysis", "Index Analysis", "YTD Analysis", "Candle Strength", "Price and Volume Stats", "Fed Funds Rate - SPY", "Tail Candles (D-W-M)", "Close Above/Below",
                                                          "Upcoming Earnings", "Market Cap",                                                           "Moving Average Studies", "Drawdown", "52-Week Highs/Lows", "Intraday Statistics", "Notes"])

###############################################################################################################################################################

with tab_intraday_statistics:
    intraday_crypto_tab, intraday_spy_tab = st.tabs(["Crypto", "SPY"])
    with intraday_crypto_tab:
        crypto_stats = [
            ("BTC Hourly Gain", "btc_hourly_average_gain"),
            ("BTC Hourly % Positive", "btc_hourly_positive_rate"),
            ("BTC Hourly Range", "btc_hourly_average_range"),
            ("BTC Hourly Volume", "btc_hourly_average_volume"),
            ("BTC Weekday Gain", "btc_weekday_average_gain"),
            ("BTC Weekday % Positive", "btc_weekday_positive_rate"),
        ]
        for stats_tab, (_, prefix) in zip(
            st.tabs([label for label, _ in crypto_stats]), crypto_stats,
        ):
            with stats_tab:
                stats_path = latest_valid_png(os.path.join(DATA_DIR, f"{prefix}_*.png"))
                if stats_path:
                    show_chart(stats_path, max_width=1850, max_height=700)
                else:
                    st.warning("BTC statistics PNG not found. Run the combined analysis script to generate it.")
    with intraday_spy_tab:
        spy_stats = [
            ("SPY Hourly Gain", "spy_hourly_average_gain"),
            ("SPY Hourly % Positive", "spy_hourly_positive_rate"),
            ("SPY Hourly Range", "spy_hourly_average_range"),
            ("SPY Hourly Volume", "spy_hourly_average_volume"),
        ]
        for stats_tab, (_, prefix) in zip(
            st.tabs([label for label, _ in spy_stats]), spy_stats,
        ):
            with stats_tab:
                stats_path = latest_valid_png(os.path.join(DATA_DIR, f"{prefix}_*.png"))
                if stats_path:
                    show_chart(stats_path, max_width=1850, max_height=700)
                else:
                    st.warning("SPY statistics PNG not found. Run the combined analysis script to generate it.")

with tab_calendar:
    current_year = date.today().year
    for calendar_tab, (label, year) in zip(
        st.tabs(["Current Year", "Next Year"]),
        (("Current Year", current_year), ("Next Year", current_year + 1)),
    ):
        with calendar_tab:
            calendar_path = latest_valid_png(
                os.path.join(DATA_DIR, f"market_events_calendar_{year}_*.png")
            )
            if calendar_path:
                st.image(calendar_path, use_container_width=True)
            else:
                st.warning(
                    f"{label} market events calendar not found. "
                    "Run the combined analysis script to generate it."
                )

# Home Page
with tab1:

    base_dir = DATA_DIR
    season_tab1, season_tab2, season_tab3, season_tab4, season_tab_mercury = st.tabs([
        "SPY",
        "QQQ",
        "IWM",
        "VIX",
        "Mercury Retrograde",
    ])

    with season_tab1:
        pattern = os.path.join(base_dir, "spy_seasonality_*.png")
        latest_file = latest_valid_png(pattern)
        if latest_file:
            show_chart(latest_file, max_width=1850, max_height=650)
        else:
            st.warning("SPY seasonality image not found.")

    with season_tab2:
        pattern = os.path.join(base_dir, "qqq_seasonality_*.png")
        latest_file = latest_valid_png(pattern)
        if latest_file:
            show_chart(latest_file, max_width=1850, max_height=650)
        else:
            st.warning("QQQ seasonality image not found.")

    with season_tab3:
        pattern = os.path.join(base_dir, "iwm_seasonality_*.png")
        latest_file = latest_valid_png(pattern)
        if latest_file:
            show_chart(latest_file, max_width=1850, max_height=650)
        else:
            st.warning("IWM seasonality image not found.")

    with season_tab4:
        pattern = os.path.join(base_dir, "VIX_seasonality_*.png")
        latest_file = latest_valid_png(pattern)
        if latest_file:
            show_chart(latest_file, max_width=1850, max_height=650)
        else:
            st.warning("VIX seasonality image not found.")

    with season_tab_mercury:

        def extract_mercury_page_number(path: str) -> int:
            name = os.path.basename(path)
            try:
                return int(name.split("_page_")[1].split("_")[0])
            except Exception:
                return -1

        mercury_recent_tab, mercury_historical_tab = st.tabs(["Recent", "Historical"])
        summary_path = latest_valid_png(os.path.join(base_dir, "mercury_retrograde_summary_*_graph.png"))
        page_matches = [
            path for path in glob.glob(os.path.join(base_dir, "mercury_retrograde_spy_page_*_graph.png"))
            if re.fullmatch(r"mercury_retrograde_spy_page_\d+_\d{2}_\d{2}_\d{4}_graph\.png",
                            os.path.basename(path))
        ]
        if page_matches:
            latest_page = max(page_matches, key=os.path.getmtime)
            run_suffix = os.path.basename(latest_page).split("_page_", 1)[1].split("_", 1)[1]
            latest_pages = sorted(
                [path for path in page_matches
                 if os.path.basename(path).split("_page_", 1)[1].split("_", 1)[-1] == run_suffix],
                key=extract_mercury_page_number, reverse=True,
            )
        else:
            latest_pages = []

        with mercury_recent_tab:
            summary_column, recent_column = st.columns(2)
            with summary_column:
                st.subheader("Summary Stats")
                if summary_path:
                    show_chart(summary_path)
                else:
                    st.warning("Mercury retrograde summary image not found.")
            with recent_column:
                if latest_pages:
                    st.subheader(f"Page {extract_mercury_page_number(latest_pages[0])}")
                    show_chart(latest_pages[0])
                else:
                    st.warning("Mercury retrograde SPY page images not found.")

            period_matches = glob.glob(os.path.join(base_dir, "mercury_retrograde_*.xlsx"))
            if period_matches:
                try:
                    st.write("Mercury retrograde periods")
                    st.dataframe(
                        pd.read_excel(max(period_matches, key=os.path.getmtime)),
                        use_container_width=True,
                        hide_index=True,
                    )
                except Exception as e:
                    st.error(f"⚠️ Failed to load Mercury retrograde periods file: {e}")
            else:
                st.warning("Mercury retrograde periods file not found.")

        with mercury_historical_tab:
            for page_path in latest_pages[1:]:
                st.subheader(f"Page {extract_mercury_page_number(page_path)}")
                show_chart(page_path)
            if len(latest_pages) <= 1:
                st.info("No historical Mercury retrograde pages available.")

###############################################################################################################################################################

# Tail Candles (Daily/Weekly/Monthly)
with tab2:
    st.write("Bottoming Tail Candles minus Topping Tail Candles. Helps to identify the institutional distribution in stocks.")
    base_dir = DATA_DIR

    def show_latest_png(file_pattern: str, not_found_message: str, width: int = 1500,
                        exclude_substring: str | None = None, container=None) -> None:
        target = st if container is None else container
        matches = glob.glob(os.path.join(base_dir, file_pattern))
        if exclude_substring:
            matches = [path for path in matches if exclude_substring not in os.path.basename(path)]

        if matches:
            latest_file = max(matches, key=os.path.getmtime)
            show_chart(latest_file, width=width, container=target)
        else:
            target.warning(not_found_message)

    def show_wick_table(file_pattern: str, signal: str, heading: str, not_found_message: str) -> None:
        matches = glob.glob(os.path.join(base_dir, file_pattern))
        if matches:
            latest_file = max(matches, key=os.path.getmtime)
            try:
                df = pd.read_excel(latest_file)
                filtered = df[df["Candle Signal"] == signal]
                st.subheader(f"{heading} — Count: {len(filtered)}")
                if not filtered.empty:
                    st.dataframe(filtered.reset_index(drop=True))
                else:
                    st.info(f"No rows found where Candle Signal is '{signal}'.")
            except Exception as e:
                st.error(f"⚠️ Failed to load XLSX file: {e}")
        else:
            st.warning(not_found_message)

    def show_tail_count_pair(period: str, timeframe: str) -> None:
        net_column, separate_column = st.columns(2)
        show_latest_png(
            f"{period}_tail_candle_count_*.png",
            f"{timeframe} Tail Candle Count image not found.",
            exclude_substring=f"{period}_tail_candle_count_separate_",
            container=net_column,
        )
        show_latest_png(
            f"{period}_tail_candle_count_separate_*.png",
            f"{timeframe} Tail Candle Count (Separate) image not found.",
            container=separate_column,
        )

    timeframe_tabs = st.tabs(["Daily", "Weekly", "Monthly"])
    for timeframe, timeframe_tab in zip(("Daily", "Weekly", "Monthly"), timeframe_tabs):
        period = timeframe.lower()
        with timeframe_tab:
            count_tab, bullish_tab, bearish_tab, sector_tab = st.tabs([
                f"{timeframe} Count",
                f"{timeframe} Bullish Wick",
                f"{timeframe} Bearish Wick",
                "By Sector",
            ])

            with sector_tab:
                show_latest_png(
                    f"{period}_tail_candle_by_sector_*.png",
                    f"{timeframe} Tail Candle Count by Sector image not found.",
                    width=1200,
                )

            with count_tab:
                if period == "monthly":
                    current_tab, historical_tab = st.tabs(["Current", "Historical"])
                    with current_tab:
                        show_tail_count_pair(period, timeframe)
                    with historical_tab:
                        st.caption("Historical counts use today's tracked tickers and include each ticker only for months with available price data.")
                        history_pairs = {}
                        for path in glob.glob(os.path.join(base_dir, "monthly_tail_history_*.png")):
                            match = re.fullmatch(
                                r"monthly_tail_history_(net|separate)_(\d{6})_(\d{6})\.png",
                                os.path.basename(path),
                            )
                            if match:
                                kind, start, end = match.groups()
                                history_pairs.setdefault((start, end), {})[kind] = path
                        if not history_pairs:
                            st.warning("Historical monthly tail charts not found. Run the combined analysis script to generate them.")
                        for window in sorted(history_pairs, reverse=True):
                            charts = history_pairs[window]
                            net_column, separate_column = st.columns(2)
                            for kind, column in (("net", net_column), ("separate", separate_column)):
                                if kind in charts:
                                    show_chart(charts[kind], container=column)
                                else:
                                    column.warning(f"Monthly historical {kind} chart missing for {window[0]}–{window[1]}.")
                else:
                    show_tail_count_pair(period, timeframe)

            with bullish_tab:
                show_wick_table(
                    f"{period}_summary_data_*.xlsx",
                    "Bullish Wick",
                    f"{timeframe} Bullish Wick Candles",
                    f"{timeframe} Summary Data file not found.",
                )

            with bearish_tab:
                show_wick_table(
                    f"{period}_summary_data_*.xlsx",
                    "Bearish Wick",
                    f"{timeframe} Bearish Wick Candles",
                    f"{timeframe} Summary Data file not found.",
                )

###############################################################################################################################################################

# Close Above/Below
with tab3:
    base_dir = DATA_DIR
    (
        cab_daily, cab_weekly, cab_monthly, cab_summary_tab1, cab_summary_tab2,
        tab_sector_summary, tab_industry_summary,
    ) = st.tabs([
        "Daily",
        "Weekly",
        "Monthly",
        "CURRENT_TREND_SUMMARY",
        "CURRENT_TREND_SUMMARY_ALL_STOCKS",
        "Sector Summary",
        "Industry Summary",
    ])

    with cab_daily:
        cab_tab0, cab_tab3 = st.tabs([
            "Daily", "BULL % Trend Over Time",
        ])
    with cab_weekly:
        cab_tab1, cab_tab4 = st.tabs([
            "Weekly", "BULL % Trend Over Time",
        ])
    with cab_monthly:
        cab_tab2, cab_tab5 = st.tabs([
            "Monthly", "BULL % Trend Over Time",
        ])

    with cab_tab0:
        pattern = os.path.join(base_dir, "daily_close_above_below_count_*.png")
        matching_files = glob.glob(pattern)
        if matching_files:
            latest_file = max(matching_files, key=os.path.getmtime)
            show_chart(latest_file, width=1500)
        else:
            st.warning("Daily Close Above Below Count image not found.")

    with cab_tab1:
        pattern = os.path.join(base_dir, "weekly_close_above_below_count_*.png")
        matching_files = glob.glob(pattern)
        if matching_files:
            latest_file = max(matching_files, key=os.path.getmtime)
            show_chart(latest_file, width=1500)
        else:
            st.warning("Weekly Close Above Below Count image not found.")

    with cab_tab2:
        pattern = os.path.join(base_dir, "monthly_close_above_below_count_*.png")
        matching_files = glob.glob(pattern)
        if matching_files:
            latest_file = max(matching_files, key=os.path.getmtime)
            show_chart(latest_file, width=1500)
        else:
            st.warning("Monthly Close Above Below Count image not found.")

    for timeframe, trend_tab in zip(("Daily", "Weekly", "Monthly"), (cab_tab3, cab_tab4, cab_tab5)):
        with trend_tab:
            etf_column, stocks_column = st.columns(2)
            for group, column, all_stocks in (
                ("SECTOR ETFs", etf_column, False), ("ALL STOCKS", stocks_column, True),
            ):
                column.subheader(group.upper())
                matches = [
                    path for path in glob.glob(os.path.join(base_dir, f"BULL_Percentage_Trend_{timeframe}_*.png"))
                    if ("_ALL_STOCKS_" in os.path.basename(path)) == all_stocks
                ]
                if matches:
                    show_chart(max(matches, key=os.path.getmtime), width=850, container=column)
                else:
                    column.warning(f"{timeframe} BULL % Trend - {group.upper()} image not found.")

###############################################################################################################################################################

# Close Above/Below Summary
with tab3:
    base_dir = DATA_DIR
    sector_name_tokens = [
        "MAG7",
        "SEMICONDUCTORS",
        "SOFTWARE",
        "ALL_OTHER_TECHNOLOGY",
        "ALL OTHER TECHNOLOGY",
        "BASIC MATERIAL",
        "BASIC_MATERIAL",
        "COMMUNICATION",
        "ENERGY",
        "HEALTHCARE",
        "INDUSTRIAL",
        "CONSUMER_DISCRETIONARY",
        "CONSUMER_DEFENSIVE",
        "FINANCIAL",
        "UTILITY",
    ]
    with cab_summary_tab1:
        summary_png_tab, summary_data_tab = st.tabs(["CURRENT_TREND_SUMMARY", "Full Dataset"])
        with summary_png_tab:
            matches = [
                p for p in glob.glob(os.path.join(base_dir, "CURRENT_TREND_SUMMARY_TABLE_*.png"))
                if "CURRENT_TREND_SUMMARY_TABLE_ALL_STOCKS_" not in os.path.basename(p)
            ]
            valid_matches = [path for path in matches if is_valid_png(path)]
            if valid_matches:
                st.image(max(valid_matches, key=os.path.getmtime), width=1500)
            else:
                st.warning("Close Above/Below Summary image not found.")
        with summary_data_tab:
            matching_files = [
                p for p in glob.glob(os.path.join(base_dir, "CURRENT_TREND_SUMMARY_*.xlsx"))
                if "CURRENT_TREND_SUMMARY_ALL_STOCKS_" not in os.path.basename(p)
            ]
            if matching_files:
                try:
                    st.dataframe(pd.read_excel(max(matching_files, key=os.path.getmtime)), use_container_width=True)
                except Exception as e:
                    st.error(f"⚠️ Failed to load CURRENT_TREND_SUMMARY XLSX file: {e}")
            else:
                st.warning("CURRENT_TREND_SUMMARY XLSX file not found.")

    with cab_summary_tab2:
        stocks_png_tab, stocks_data_tab = st.tabs(["CURRENT_TREND_SUMMARY_ALL_STOCKS", "Full Dataset"])
        with stocks_png_tab:
            matches = [
                path
                for path in glob.glob(os.path.join(base_dir, "CURRENT_TREND_SUMMARY_TABLE_ALL_STOCKS_*.png"))
                if re.match(
                    r"^CURRENT_TREND_SUMMARY_TABLE_ALL_STOCKS_(\d{2}_\d{2}_\d{4}|\d{4}-\d{2}-\d{2})\.png$",
                    os.path.basename(path),
                )
            ]
            valid_matches = [path for path in matches if is_valid_png(path)]
            if valid_matches:
                try:
                    st.image(max(valid_matches, key=os.path.getmtime), width=1500)
                except Image.DecompressionBombError:
                    st.error("The all-stock summary PNG is too large to display safely. "
                             "Regenerate it with the updated combined script and upload the new PNG. "
                             "The full dataset remains available in the Full Dataset tab.")
            else:
                st.warning("Close Above/Below Summary - All Stocks image not found.")
        with stocks_data_tab:
            matches = [
                path
                for path in glob.glob(os.path.join(base_dir, "CURRENT_TREND_SUMMARY_ALL_STOCKS_*.xlsx"))
                if re.match(
                    r"^CURRENT_TREND_SUMMARY_ALL_STOCKS_(\d{2}_\d{2}_\d{4}|\d{4}-\d{2}-\d{2})\.xlsx$",
                    os.path.basename(path),
                )
            ]
            if matches:
                try:
                    st.dataframe(pd.read_excel(max(matches, key=os.path.getmtime)), use_container_width=True)
                except Exception as e:
                    st.error(f"⚠️ Failed to load CURRENT_TREND_SUMMARY_ALL_STOCKS XLSX file: {e}")
            else:
                st.warning("CURRENT_TREND_SUMMARY_ALL_STOCKS XLSX file not found.")

###############################################################################################################################################################

# Close Above/Below Sector Summary
with tab_sector_summary:

    base_dir = DATA_DIR
    
    # Define sectors and their names
    sectors = ['MAG7', 'Semiconductors', 'Software', 'All_Other_Technology', 'Basic Material', 'Communication', 'Energy', 'Healthcare', 'Industrial', 'Consumer_Discretionary', 'Consumer_Defensive', 'Financial', 'Utility']

    sector_entries = []
    for sector_name in sectors:
        latest_xlsx = get_latest_sector_xlsx(base_dir, sector_name)
        score = get_bull_minus_bear_score_from_xlsx(latest_xlsx)
        sector_entries.append(
            {
                "name": sector_name,
                "xlsx": latest_xlsx,
                "score": score,
            }
        )

    sector_entries = sorted(
        sector_entries,
        key=lambda item: (item["score"], item["name"]),
        reverse=True,
    )

    sorted_sectors = [entry["name"] for entry in sector_entries]
    inner_tabs = ["BULL_PCT_per_SECTOR"] + sorted_sectors
    sector_tabs = st.tabs(inner_tabs)
    
    def build_sector_variants(name: str) -> set[str]:
        space_name = name.replace("_", " ")
        underscore_name = name.replace(" ", "_")
        variants = {
            name,
            space_name,
            underscore_name,
            space_name.title(),
            underscore_name.title(),
            space_name.upper(),
            underscore_name.upper(),
            space_name.lower(),
            underscore_name.lower(),
        }
        return variants

    with sector_tabs[0]:
        st.subheader("BULL_PCT per Sector")
        breadth_matches = glob.glob(os.path.join(base_dir, "BULL_PCT_per_SECTOR_*.png"))
        if breadth_matches:
            show_chart(max(breadth_matches, key=os.path.getmtime), width=1500)
        else:
            st.warning("BULL_PCT per Sector image not found. Run the combined analysis script to generate it.")

    for sector_tab, sector_name in zip(sector_tabs[1:], sorted_sectors):
        with sector_tab:
            # Display PNG first
            png_matches = []
            for sector_variant in build_sector_variants(sector_name):
                png_matches.extend(
                    glob.glob(
                        os.path.join(
                            base_dir,
                            f"CURRENT_TREND_SUMMARY_TABLE_ALL_STOCKS_{sector_variant}_*.png",
                        )
                    )
                )
            png_matches = list(set(png_matches))
            
            if png_matches:
                latest_png = max(png_matches, key=os.path.getmtime)
                st.image(latest_png, width=1500)
            else:
                st.warning(f"{sector_name} summary PNG not found.")
            
            # Display XLSX as table
            xlsx_matches = []
            for sector_variant in build_sector_variants(sector_name):
                xlsx_matches.extend(
                    glob.glob(
                        os.path.join(
                            base_dir,
                            f"CURRENT_TREND_SUMMARY_ALL_STOCKS_{sector_variant}_*.xlsx",
                        )
                    )
                )
            xlsx_matches = list(set(xlsx_matches))
            
            if xlsx_matches:
                latest_xlsx = max(xlsx_matches, key=os.path.getmtime)
                try:
                    df = pd.read_excel(latest_xlsx)
                    st.markdown("---")
                    st.subheader("Trend Distribution")
                    render_trend_pie_charts(df)
                    st.markdown("---")
                    st.subheader("Detailed Table")
                    st.dataframe(df, use_container_width=True)
                except Exception as e:
                    st.error(f"Failed to load {sector_name} XLSX file: {e}")
            else:
                st.warning(f"{sector_name} summary XLSX not found.")

###############################################################################################################################################################

# Close Above/Below Industry Summary
with tab_industry_summary:
    base_dir = DATA_DIR
    industry_tokens = discover_industry_tokens(base_dir)

    if not industry_tokens:
        st.warning("No industry summary files found yet.")
    else:
        industry_entries = []
        for token in industry_tokens:
            label = industry_label_from_token(token)
            latest_xlsx = get_latest_industry_xlsx(base_dir, token)
            score = get_bull_minus_bear_score_from_xlsx(latest_xlsx)
            industry_entries.append(
                {
                    "token": token,
                    "label": label,
                    "xlsx": latest_xlsx,
                    "score": score,
                }
            )

        industry_entries = sorted(
            industry_entries,
            key=lambda item: (item["score"], item["label"]),
            reverse=True,
        )

        industry_labels = [entry["label"] for entry in industry_entries]
        inner_tabs = ["BULL_PCT_per_INDUSTRY"] + industry_labels
        industry_tabs = st.tabs(inner_tabs)

        with industry_tabs[0]:
            breadth_matches = glob.glob(os.path.join(base_dir, "BULL_PCT_per_INDUSTRY_*.png"))
            if breadth_matches:
                show_chart(max(breadth_matches, key=os.path.getmtime), max_width=1850, max_height=700)
            else:
                st.warning("BULL_PCT per Industry image not found. Run the combined analysis script to generate it.")

        for industry_tab, entry in zip(industry_tabs[1:], industry_entries):
            with industry_tab:
                token = entry["token"]
                label = entry["label"]

                latest_png = get_latest_industry_png(base_dir, token)
                if latest_png:
                    st.image(latest_png, width=1500)
                else:
                    st.warning(f"{label} summary PNG not found.")

                latest_xlsx = get_latest_industry_xlsx(base_dir, token)
                if latest_xlsx:
                    try:
                        df = pd.read_excel(latest_xlsx)
                        st.markdown("---")
                        st.subheader("Trend Distribution")
                        render_trend_pie_charts(df)
                        st.markdown("---")
                        st.subheader("Detailed Table")
                        st.dataframe(df, use_container_width=True)
                    except Exception as e:
                        st.error(f"Failed to load {label} XLSX file: {e}")
                else:
                    st.warning(f"{label} summary XLSX not found.")

###############################################################################################################################################################

# Upcoming Earnings
with tab8:
    
    base_dir = DATA_DIR

    def latest_earnings_output(suffix: str) -> str | None:
        # Exact match so e.g. "_graph.png" doesn't also pick up "_market_cap_graph.png".
        name_regex = re.compile(r"^earnings_calendar_\d{2}_\d{2}_\d{4}" + re.escape(suffix) + r"$")
        matches = [
            path for path in glob.glob(os.path.join(base_dir, "earnings_calendar_*"))
            if name_regex.match(os.path.basename(path))
        ]
        if suffix.endswith(".png"):
            matches = [path for path in matches if is_valid_png(path)]
        return max(matches, key=os.path.getmtime) if matches else None

    def show_earnings_png(suffix: str, label: str) -> None:
        png_path = latest_earnings_output(suffix)
        if png_path:
            show_chart(png_path)
        else:
            st.warning(f"{label} image not found.")

    def show_csv(csv_path: str | None, label: str) -> None:
        if not csv_path:
            st.warning(f"{label} file not found.")
            return
        try:
            st.dataframe(pd.read_csv(csv_path), use_container_width=True, hide_index=True)
        except Exception as e:
            st.error(f"⚠️ Failed to load {label} CSV file: {e}")

    (
        earnings_calendar_tab,
        earnings_market_cap_tab,
        earnings_full_data_tab,
    ) = st.tabs([
        "Earnings Calendar",
        "Market Cap",
        "Full Data",
    ])

    with earnings_calendar_tab:
        calendar_column, week_column = st.columns([3, 2])
        with calendar_column:
            show_earnings_png("_graph.png", "Earnings calendar graph")
        with week_column:
            weekly_png = latest_earnings_output("_this_week.png")
            if weekly_png:
                st.image(weekly_png, use_container_width=True)
            else:
                st.warning("Earnings This Week image not found. Run the combined analysis script to generate it.")

    with earnings_full_data_tab:
        show_csv(latest_earnings_output(".csv"), "Earnings calendar")

    with earnings_market_cap_tab:
        show_earnings_png("_market_cap_graph.png", "Earnings market cap graph")

###############################################################################################################################################################

# Market Cap
with tab_market_cap:

    sector_market_cap_tab, industry_market_cap_tab, top_stock_market_cap_tab = st.tabs([
        "Sector Market Cap %",
        "Industry Market Cap %",
        "Top 20 Stocks",
    ])

    with sector_market_cap_tab:
        show_earnings_png("_sector_market_cap_graph.png", "Sector market cap graph")

    with industry_market_cap_tab:
        st.caption("Chart shows industries above 1% of total market cap; the table lists all industries.")
        show_earnings_png("_industry_market_cap_graph.png", "Industry market cap graph")
        show_csv(latest_earnings_output("_industry_market_cap.csv"), "Industry market cap")

    with top_stock_market_cap_tab:
        st.caption("The 20 largest tracked stocks, shown as a share of total tracked market cap.")
        show_earnings_png("_top_stock_market_cap_graph.png", "Top 20 stocks market cap graph")

###############################################################################################################################################################

# Moving Average Studies
with tab9:
    tab_20_50_crossover, tab_50_200_crossover, tab_8_20_crossover, tab_8ema_study, tab_ma_breadth = st.tabs(
        ["20/50 Crossover", "50/200 Crossover", "8 EMA / 20 SMA Crossover", "8_EMA Study", "Above/Below MAs"]
    )

def show_ma_breadth_chart(prefix: str, days: int, average_type: str = "SMA") -> None:
    path = latest_valid_png(os.path.join(DATA_DIR, f"{prefix}_{days}_{average_type.lower()}_*.png"))
    if path:
        show_chart(path, max_width=1850, max_height=650)
    else:
        st.warning(f"{days}-day {average_type} breadth chart not found. Run the combined analysis script to generate it.")


with tab_ma_breadth:
    ma_windows = ((8, "EMA"), (20, "SMA"), (50, "SMA"), (200, "SMA"))
    ma_tabs = st.tabs([f"{days}-Day {average_type}" for days, average_type in ma_windows] + ["Per Sector"])
    for (days, average_type), ma_tab in zip(ma_windows, ma_tabs[:-1]):
        with ma_tab:
            show_ma_breadth_chart("stocks_above_below", days, average_type)

    with ma_tabs[-1]:
        sector_tokens = set()
        for path in glob.glob(os.path.join(DATA_DIR, "stocks_sector_ma_*.png")):
            match = re.fullmatch(r"stocks_sector_ma_([A-Za-z0-9_]+)_(?:8_ema|(?:20|50|200)_sma)_\d{2}_\d{2}_\d{4}\.png",
                                 os.path.basename(path))
            if match and is_valid_png(path):
                sector_tokens.add(match[1])
        if sector_tokens:
            st.caption("Sector charts use today's sector classifications and exclude unclassified stocks.")
            groups = [(token.replace("_", " "), f"stocks_sector_ma_{token}") for token in sorted(sector_tokens)]
            technology_groups = [
                ("Semiconductors", "stocks_ma_group_Semiconductors"),
                ("Software", "stocks_ma_group_Software"),
                ("All Other Technology", "stocks_ma_group_All_Other_Technology"),
            ]
            insert_at = next((i + 1 for i, (name, _) in enumerate(groups) if name == "Technology"),
                             next((i for i, (name, _) in enumerate(groups) if name > "Technology"), len(groups)))
            groups[insert_at:insert_at] = technology_groups
            for (_, prefix), sector_tab in zip(groups, st.tabs([name for name, _ in groups])):
                with sector_tab:
                    for days, average_type in ma_windows:
                        show_ma_breadth_chart(prefix, days, average_type)
        else:
            st.warning("No sector SMA breadth charts found. Run the combined analysis script to generate them.")


def show_crossover_study(file_prefix: str, study_label: str) -> None:
    base_dir = DATA_DIR
    crossover_recent_tab, crossover_historical_tab = st.tabs(["Recent", "Historical"])

    pattern = os.path.join(base_dir, f"{file_prefix}_*_page_*_graph.png")
    matching_files = glob.glob(pattern)

    if matching_files:
        # Pick the latest date-run by using the newest modified file, then matching its date prefix
        latest_file = max(matching_files, key=os.path.getmtime)
        latest_name = os.path.basename(latest_file)
        latest_prefix = latest_name.split("_page_")[0]

        latest_run_pages = [
            file_path for file_path in matching_files
            if os.path.basename(file_path).startswith(latest_prefix + "_page_")
        ]

        def extract_page_number(path: str) -> int:
            name = os.path.basename(path)
            try:
                return int(name.split("_page_")[1].split("_graph.png")[0])
            except Exception:
                return 999999

        latest_run_pages = sorted(latest_run_pages, key=extract_page_number, reverse=True)
        with crossover_recent_tab:
            recent_columns = st.columns(2)
            for index, (column, page_path) in enumerate(zip(recent_columns, latest_run_pages[:2])):
                column.subheader(
                    "Last 3 Months" if study_label == "8 EMA / 20 SMA" and index == 1
                    else f"Page {extract_page_number(page_path)}"
                )
                show_chart(page_path, container=column)
            st.write(f"SPY daily candlestick pages with {study_label} crossover zones and summary stats.")
            if study_label == "MA 20/50":
                st.write("Green Zones show where the 20MA flips above the 50MA. Red Zones show where the 20MA flips below the 50MA.")
                st.write("This chart shows that when a 20/50ma crossover, the odds of price action to a certain direction increases.")
                st.write("This should help me in my short term trading by knowing what price should do.")
                st.write("The price action following a 20/50ma crossover is not guaranteed but the odds increase for a certain direction.")
            elif study_label == "MA 50/200":
                st.write("Green zones begin when the daily 50 SMA crosses above the 200 SMA; red zones begin when it crosses below.")
                st.write("Recent shows the current multi-year crossover page and summary statistics. Historical contains the earlier multi-year candlestick pages.")
                st.write("Uses unadjusted daily closes since 2000. Summary stats show historical zone ranges and trading-day lengths, including the developing latest zone; they are not a forecast.")
            else:
                st.write("Green zones begin when the daily 8 EMA crosses above the 20 SMA; red zones begin when it crosses below.")
                st.write("Recent shows the last three months. Historical contains all multi-year candlestick pages.")
                st.write("Uses unadjusted daily closes since 2000. Summary stats show historical zone ranges and trading-day lengths, including the developing latest zone; they are not a forecast.")
            st.write("The zones were calculated by looking for the maximum price gain or decline within the zone. This simply gives an idea to what direction price should be heading short term.")
        with crossover_historical_tab:
            for page_path in latest_run_pages[2:]:
                st.subheader(f"Page {extract_page_number(page_path)}")
                show_chart(page_path)
            if len(latest_run_pages) <= 2:
                st.info("No historical crossover pages available for this run.")
    else:
        with crossover_recent_tab:
            st.warning(f"{study_label} crossover graph images not found.")
        with crossover_historical_tab:
            st.info("No historical crossover pages available.")


with tab_20_50_crossover:
    show_crossover_study("spy_daily_data", "MA 20/50")

with tab_50_200_crossover:
    show_crossover_study("spy_daily_50ma_200sma", "MA 50/200")

with tab_8_20_crossover:
    show_crossover_study("spy_daily_8ema_20sma", "8 EMA / 20 SMA")

###############################################################################################################################################################

# 8_EMA Study
with tab_8ema_study:

    base_dir = DATA_DIR

    def show_8ema_csv(file_name: str, label: str) -> None:
        csv_path = os.path.join(base_dir, file_name)
        if not os.path.exists(csv_path):
            st.warning(f"{file_name} not found.")
            return
        try:
            ema_df = pd.read_csv(csv_path)
            if file_name == "TICKERS_FULL_PRICE_DATA.csv":
                dates = pd.to_datetime(ema_df["DATE"], errors="raise")
                if dates.isna().any() or ema_df["TICKER"].isna().any():
                    raise ValueError("Stock price data contains missing dates or tickers.")
                ema_df = ema_df.loc[dates.sort_values(kind="stable").index]
                ema_df = ema_df.drop_duplicates(subset="TICKER", keep="last").sort_values("TICKER")
        except Exception as e:
            st.error(f"⚠️ Failed to load {label} CSV file: {e}")
            return

        st.dataframe(ema_df, use_container_width=True, hide_index=True)

    ema_stocks_tab, ema_full_data_tab = st.tabs(["Stocks", "Full Data"])

    with ema_stocks_tab:
        ema_breadth_path = latest_valid_png(os.path.join(base_dir, "stocks_8_ema_breadth_*_graph.png"))
        if ema_breadth_path:
            show_chart(ema_breadth_path, max_width=1600, max_height=520)
        else:
            st.warning("Stock 8 EMA breadth chart not found. Run the combined analysis script to generate it.")
        ema_daily_path = latest_valid_png(os.path.join(base_dir, "stocks_8_ema_daily_net_*_graph.png"))
        if ema_daily_path:
            st.image(ema_daily_path, use_container_width=True)
        else:
            st.warning("Daily stock 8 EMA chart not found. Run the combined analysis script to generate it.")
    with ema_full_data_tab:
        show_8ema_csv("TICKERS_FULL_PRICE_DATA.csv", "stock")

###############################################################################################################################################################

# Drawdown
with tab_drawdown:
    drawdown_tickers = ["SPY", "QQQ", "SMH", "IWM", "BTC", "UVXY", "GLD"]
    for drawdown_ticker, drawdown_tab in zip(drawdown_tickers, st.tabs(drawdown_tickers)):
        with drawdown_tab:
            if drawdown_ticker == "UVXY":
                st.caption(
                    "Last 10 years: percentage distance from the 200-day simple moving average of adjusted closes. "
                    "Green is above the average; red is below."
                )
            else:
                st.caption("Up to 17 years (or available history if shorter): percentage below the running adjusted-close peak within the chart window. Zero marks a new or recovered peak.")
            drawdown_path = latest_valid_png(
                os.path.join(DATA_DIR, f"{drawdown_ticker.lower()}_drawdown_*.png")
            )
            if drawdown_path:
                if drawdown_ticker == "UVXY":
                    show_chart(drawdown_path)
                else:
                    show_chart(drawdown_path, max_width=1850, max_height=620)
            else:
                st.warning(f"{drawdown_ticker} drawdown chart not found. Run the combined analysis script to generate it.")

# 52-Week Highs/Lows
with tab_52_week:
    highs_lows_chart_tab, latest_ath_tab, highs_lows_dataset_tab = st.tabs(
        ["Chart", "Latest ATH Dates", "Full Dataset"]
    )
    with latest_ath_tab:
        latest_ath_path = latest_valid_png(os.path.join(DATA_DIR, "stocks_latest_ath_*_graph.png"))
        if latest_ath_path:
            show_chart(latest_ath_path, max_width=1850, max_height=650)
        else:
            st.warning("Latest ATH dates chart not found. Run the combined analysis script to generate it.")
        st.caption(
            "Each ticker contributes once, in the month of its most recent all-time intraday high."
            " Uses Yahoo's full available split-adjusted daily history; tied highs use the latest date."
            " ATH dates before 2020 remain in the table but are excluded from the chart."
            " Blank dates indicate unavailable data."
        )
        latest_ath_csvs = glob.glob(os.path.join(DATA_DIR, "stocks_latest_ath_dates_*.csv"))
        show_csv(max(latest_ath_csvs, key=os.path.getmtime) if latest_ath_csvs else None,
                 "Latest ATH Dates")
    with highs_lows_chart_tab:
        highs_lows_path = latest_valid_png(os.path.join(DATA_DIR, "stocks_52_week_highs_lows_*_graph.png"))
        if highs_lows_path:
            show_chart(highs_lows_path, max_width=1800, max_height=520)
            st.caption("Last 252 trading sessions (one trading year). Daily net = new 52-week highs minus new 52-week lows (intraday records vs the prior 252 sessions). Green dot = positive, red dot = negative.")
        else:
            st.warning("52-week highs/lows chart not found. Run the combined analysis script to generate it.")
    with highs_lows_dataset_tab:
        highs_lows_csvs = glob.glob(os.path.join(DATA_DIR, "stocks_52_week_highs_lows_*.csv"))
        if highs_lows_csvs:
            try:
                highs_lows_df = pd.read_csv(max(highs_lows_csvs, key=os.path.getmtime))
                st.dataframe(highs_lows_df.iloc[::-1], use_container_width=True, hide_index=True)
            except Exception as e:
                st.error(f"Could not read 52-week highs/lows data: {e}")

# Notes
with tab11:
    notes_mindset_tab, notes_fomo_tab, notes_spy_options_tab = st.tabs(["Mindset", "FOMO", "SPY Options"])

    with notes_mindset_tab:
        st.subheader("Psychology")
        st.write("Psychology is the most important aspect of trading")
        st.write("Psycology alone is the reason I have blown up accounts.")
        st.write(" ")
        st.write("Extreme Patience")
        st.write("      Each day I should be fine not taking a trade. Just patiently watch the market and my data. Then if something lines up I take it.")
        st.write("      Remember that this trading account is my entire future. Smart trades at the right time will compound into a fortune. Dumb trades at the wrong time will compound into a disaster.")
        st.write("      Most days I will be best off by just watching charts and doing nothing.")
        st.write("      The hardest thing is not trading at all. Most of the time staying away is the best decision.")
        st.write("      Being in a trade is one of the toughest places to be in because rational thinking goes away.")
        st.write("      What ive noticed is by being very-very patient, I am able to identify the best possible trade entries and get out quickly. Not being in a position gave me that ability to read markets correctly.")
        st.write(" ")
        st.write("Day Trading only ")
        st.write("      Try to not hold over the weekend - Dont trade Friday unless there is a quick day trade.")
        st.write("      My mind will be too focussed on news and Bitcoin over the weekend if I enter a position on friday.")
        st.write("      Not to mention the 3 days you lose out on theta.")
        st.write(" ")

        st.write(" ")
        st.write("Reality of Trading")
        st.write("      Its not about finding the perfect trade that will double your money. Its about finding opportunities where reward outweighs the risk and taking a shot.")

    with notes_fomo_tab:
        st.write("Trading Psychology:")
        st.write("FOMO:")
        st.write("Afraid of watching the market move in a direction without me.")
        st.write("Causes me to take stupid trades at the worst time because I’m afraid to watch the market keep moving while I’m on the sidelines.")
        st.write("What I need to realize is that if I’m putting the time into reading charts consistently, then I will find unlimited trades.")
        st.write("It is better for me to sit on the sidelines and wait for the charts to show a high reward/risk ratio setup than to force something just because I want action.") 
        st.write("When I am patient for my trades, I will make plenty of money.")
        st.write("Remember that my goal is to make 20% per week and compound that over time. This is ambitious but is totally doable if I am patient and am watching chart consistently.")
        st.write("Be GRATEFULL. Dont get all emotional and upset for missing a trade or taking a small loss. There is a new trade always. I am very lucky to be in the position I am in.")
        st.write("Just be patient and keep reading charts. The success will come.")
        st.write("Check intraday price changes. How do the top % gainers look and how do the bottom % losers look? That will determine market direction.")
        st.write("Seeing the losers show bottoming tails is bullish. Seeing the winners show topping tails is bearish. Are the losers at support?")

    with notes_spy_options_tab:
        st.write("A 1$ move in the SPY creates about a 20% option move gain on 1 week out expiration at the money options.")
        st.write("Its a quick move that i dont hold overnight. I need to be quick with a stop loss and make sure all indicators are in my favor.")

#######################################################################################################################################################################

# SPY/VIX Analysis
with tab_spy_vix:

    base_dir = DATA_DIR

    svix_tab1, svix_tab2, svix_tab3, svix_expected_move_tab = st.tabs([
        "VIX Daily Returns & % Positive Rate",
        "SPY Daily Returns & % Positive Rate",
        "VIX Avg Price & STD Dev Bands",
        "SPY Expected Move",
    ])

    with svix_expected_move_tab:
        current_session_tab, next_session_tab = st.tabs(["Current Session", "Next Session"])
        for session_tab, prefix, label in (
            (current_session_tab, "spy_expected_move_d_w", "Current Session"),
            (next_session_tab, "spy_expected_move_next_session", "Next Session"),
        ):
            with session_tab:
                expected_move_path = latest_valid_png(os.path.join(base_dir, f"{prefix}_*.png"))
                if expected_move_path:
                    show_chart(expected_move_path, max_width=1850, max_height=520)
                else:
                    st.warning(f"SPY {label} expected-move PNG not found. Run the combined analysis script to generate it.")

    with svix_tab1:
        vix_four_year_col, vix_last_five_col = st.columns(2)
        vix_weekday_path = latest_valid_png(
            os.path.join(base_dir, "vix_weekday_*_graph.png"), exclude_substring="_last_five_",
        )
        if vix_weekday_path:
            show_chart(vix_weekday_path, container=vix_four_year_col, max_width=850, max_height=620)
        else:
            vix_four_year_col.warning("VIX Weekday Returns & Hit Rate image not found.")
        vix_recent_path = latest_valid_png(os.path.join(base_dir, "vix_weekday_last_five_*_graph.png"))
        if vix_recent_path:
            show_chart(vix_recent_path, container=vix_last_five_col, max_width=850, max_height=620)
        else:
            vix_last_five_col.warning("VIX Last 5 weekday image not found.")

    with svix_tab2:
        spy_four_year_col, spy_last_five_col = st.columns(2)
        spy_four_year_col.subheader("Last 4 Years")
        spy_weekday_path = latest_valid_png(
            os.path.join(base_dir, "spy_weekday_*_graph.png"), exclude_substring="_last_five_",
        )
        if spy_weekday_path:
            show_chart(spy_weekday_path, container=spy_four_year_col, max_width=850, max_height=620)
        else:
            spy_four_year_col.warning("SPY Daily Returns & % Positive Rate image not found.")
        spy_last_five_col.subheader("Last 5 Occurrences per Weekday")
        spy_recent_path = latest_valid_png(os.path.join(base_dir, "spy_weekday_last_five_*_graph.png"))
        if spy_recent_path:
            show_chart(spy_recent_path, container=spy_last_five_col, max_width=850, max_height=620)
        else:
            spy_last_five_col.warning("SPY Last 5 weekday image not found.")

    with svix_tab3:
        matches = glob.glob(os.path.join(base_dir, "vix_analysis_*_graph.png"))
        if matches:
            show_chart(max(matches, key=os.path.getmtime), max_width=1850, max_height=650)
        else:
            st.warning("VIX Avg Price & STD Dev Bands image not found.")

#######################################################################################################################################################################

# Index Analysis
with tab_spy_analysis:

    base_dir = DATA_DIR

    day_tab1, day_tab2, median_gain_tab, combined_rank_tab, day_tab3, day_tab4, day_tab5, day_tab6, spy_top_month_tab, spy_ath_tab = st.tabs([
        "Daily SPY Gain Chart",
        "SPY Daily Positive Count Chart",
        "SPY Daily Median Gain Chart",
        "SPY Daily Combined Rank Chart",
        "Monthly Gain Chart",
        "Yearly Gain Chart",
        "SPY Last 10 Weeks",
        "Monthly Regression",
        "SPY_Top_Month",
        "SPY All-Time Highs",
    ])

    with spy_ath_tab:
        spy_ath_path = os.path.join(base_dir, "SPY_Yearly_All_Time_Highs.png")
        if os.path.exists(spy_ath_path):
            show_chart(spy_ath_path, max_width=1850, max_height=650)
        else:
            st.warning("SPY yearly all-time-high chart not found. Run the combined analysis script to generate it.")

    with spy_top_month_tab:
        top_month_path = latest_valid_png(os.path.join(base_dir, "spy_top_month_*.png"))
        if top_month_path:
            show_chart(top_month_path)
        else:
            st.warning("SPY top-month chart not found. Run the combined analysis script to generate it.")

    with day_tab1:
        gain_chart_path = os.path.join(base_dir, "Daily_SPY_Gain_Chart.png")
        if os.path.exists(gain_chart_path):
            st.image(gain_chart_path, use_container_width=True)
        else:
            st.warning("Daily SPY Gain Chart image not found.")

    with day_tab2:
        positive_count_path = os.path.join(base_dir, "SPY_Daily_Positive_Count_Chart.png")
        if os.path.exists(positive_count_path):
            st.image(positive_count_path, use_container_width=True)
        else:
            st.warning("SPY Daily Positive Count Chart image not found.")

    with median_gain_tab:
        median_gain_path = os.path.join(base_dir, "SPY_Daily_Median_Gain_Chart.png")
        if os.path.exists(median_gain_path):
            st.image(median_gain_path, use_container_width=True)
        else:
            st.warning("SPY Daily Median Gain Chart image not found.")

    with combined_rank_tab:
        combined_rank_path = os.path.join(base_dir, "SPY_Daily_Combined_Rank_Chart.png")
        if os.path.exists(combined_rank_path):
            st.image(combined_rank_path, use_container_width=True)
        else:
            st.warning("SPY Daily Combined Rank Chart image not found.")

    with day_tab3:
        for monthly_row in (["SPY", "QQQ", "IWM"], ["TLT", "BTC", "CL1!"]):
            monthly_cols = st.columns(len(monthly_row))
            for col, ticker in zip(monthly_cols, monthly_row):
                monthly_gain_path = os.path.join(base_dir, f"MONTHLY_{ticker}_Gain_Chart.png")
                if os.path.exists(monthly_gain_path):
                    col.image(monthly_gain_path, use_container_width=True)
                else:
                    col.warning(f"Monthly {ticker} Gain Chart image not found.")

    with day_tab4:
        for yearly_row in (
            ["SPY", "QQQ", "IWM"],
            ["CL1!", "BTC"],
            ["SMH", "TLT"],
        ):
            yearly_cols = st.columns(len(yearly_row))
            for col, ticker in zip(yearly_cols, yearly_row):
                yearly_gain_path = os.path.join(base_dir, f"YEARLY_{ticker}_Gain_Chart.png")
                if os.path.exists(yearly_gain_path):
                    col.image(yearly_gain_path, use_container_width=True)
                else:
                    col.warning(f"Yearly {ticker} Gain Chart image not found.")

    with day_tab5:
        spy_10wk_matches = glob.glob(os.path.join(base_dir, "spy_last_10_weeks_*_graph.png"))
        if spy_10wk_matches:
            latest_spy_10wk = max(spy_10wk_matches, key=os.path.getmtime)
            st.image(latest_spy_10wk, width=800)
        else:
            st.warning("SPY Last 10 Weeks image not found.")

    with day_tab6:
        trend_tickers = ["SPY", "QQQ", "IWM", "BTC"]
        for ticker, trend_tab in zip(trend_tickers, st.tabs(trend_tickers)):
            with trend_tab:
                trend_chart_path = os.path.join(base_dir, f"{ticker}_Monthly_Regression_Chart.png")
                if os.path.exists(trend_chart_path):
                    show_chart(trend_chart_path, max_width=1850, max_height=620)
                else:
                    st.warning(f"{ticker} Monthly Regression chart not found.")

#######################################################################################################################################################################

# YTD Analysis
with tab_ytd:

    base_dir = DATA_DIR
    sector_matches = glob.glob(os.path.join(base_dir, "ytd_analysis_*.xlsx"))
    all_stocks_matches = glob.glob(os.path.join(base_dir, "all_stocks_ytd_analysis_*.xlsx"))

    st.markdown(
        """
        <style>
        div[data-testid="stDataFrame"] div[role="columnheader"] {
            text-align: center !important;
            justify-content: center !important;
            font-size: 0.82rem !important;
        }
        div[data-testid="stDataFrame"] div[role="gridcell"] {
            text-align: center !important;
            justify-content: center !important;
            font-size: 0.82rem !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    row_height = 24
    ytd_sub_all, sub_tab_yearly, sub_tab_ytd, sub_tab_qtd, sub_tab_ytd_lines, sub_tab_datasets = st.tabs(
        ["All Stocks", "Yearly Table", "Year-to-Date", "Quarter-to-Date", "YTD Line Charts", "Full Datasets"]
    )
    with sub_tab_ytd_lines:
        ytd_line_symbols = [
            "HOOD", "SPCX", "ORCL", "TSLA", "META", "MSFT", "NVDA", "GOOGL",
            "AMZN", "QQQ", "SPY", "AAPL", "IWM", "SMH", "NFLX", "AMD", "LLY", "BTC", "CL1!",
        ]
        for ticker_tab, symbol in zip(st.tabs(ytd_line_symbols), ytd_line_symbols):
            with ticker_tab:
                line_path = latest_valid_png(os.path.join(base_dir, f"{symbol}_ytd_line_chart_*.png"))
                if line_path:
                    show_chart(line_path, max_width=1850, max_height=700)
                else:
                    st.warning(f"{symbol} YTD line chart not found. Run the combined analysis script to generate it.")
    with sub_tab_ytd:
        sub_tab_ytd_sector, sub_tab_favorites, sub_tab_groups = st.tabs(
            ["Sector ETFs", "Favorites", "Industry/Group YTD"]
        )

    with ytd_sub_all:
        ath_breadth_path = latest_valid_png(os.path.join(base_dir, "stocks_ath_breadth_*_graph.png"))
        if ath_breadth_path:
            show_chart(ath_breadth_path, max_width=1600, max_height=640)
            st.caption(
                "Percentages use stocks with valid % from ATH values in each group. "
                "Recorded highs use up to 20 years of available price history."
            )
        else:
            st.warning("Stock ATH breadth chart not found. Run the combined analysis script to generate it.")
        ath_history_path = latest_valid_png(os.path.join(base_dir, "stocks_ath_history_*_graph.png"))
        if ath_history_path:
            st.image(ath_history_path, use_container_width=True)
            st.caption(
                "Last ten years: percentage of the current tracked stocks with an available daily close "
                "below -19.99% from their recorded high as of that day. "
                "Available stocks vary by date; highs use up to 20 years of downloaded history."
            )
        else:
            st.warning("Historical stock ATH breadth chart not found. Run the combined analysis script to generate it.")

    with sub_tab_datasets:
        dataset_tabs = st.tabs(["All Stocks", "Sector ETFs"])
        for dataset_tab, matches, label in zip(
            dataset_tabs, (all_stocks_matches, sector_matches), ("All stocks", "Sector ETF"),
        ):
            with dataset_tab:
                if matches:
                    latest_dataset_file = max(matches, key=os.path.getmtime)
                    try:
                        dataset_df = pd.read_excel(latest_dataset_file)
                        table_height = min(900, max(360, row_height * (len(dataset_df) + 1) + 12))
                        st.dataframe(
                            dataset_df,
                            use_container_width=True,
                            height=table_height,
                            hide_index=True,
                            row_height=row_height,
                        )
                    except Exception as e:
                        st.error(f"Failed to load {label} YTD analysis XLSX file: {e}")
                else:
                    st.warning(f"{label} YTD analysis file not found.")

    sector_chart_width = 1200
    yearly_chart_width = 1600

    def latest_sector_chart(*filename_patterns: str) -> str | None:
        matches: list[str] = []
        for filename_pattern in filename_patterns:
            matches.extend(glob.glob(os.path.join(base_dir, filename_pattern)))
        unique_matches = list(set(matches))
        valid_matches = [path for path in unique_matches if is_valid_png(path)]
        if not valid_matches:
            return None
        return max(valid_matches, key=os.path.getmtime)

    with sub_tab_yearly:
        latest_file = latest_sector_chart(
            "sector_etf_yearly_gain_table_*.png",
            "sector_etf_yearly_gain_table.png",
        )
        if latest_file:
            show_chart(latest_file, width=yearly_chart_width, max_width=1600, max_height=700)
        else:
            st.warning("Yearly gain table image not found.")

    with sub_tab_ytd_sector:
        latest_file = latest_sector_chart(
            "etf_ytd_bar_chart_*.png",
            "etf_ytd_bar_chart.png",
        )
        if latest_file:
            show_chart(latest_file, width=sector_chart_width)
        else:
            st.warning("YTD bar chart image not found.")

    with sub_tab_qtd:
        latest_file = latest_sector_chart(
            "etf_qtd_bar_chart_*.png",
            "etf_qtd_bar_chart.png",
        )
        if latest_file:
            show_chart(latest_file, width=sector_chart_width)
        else:
            st.warning("QTD bar chart image not found.")

    with sub_tab_favorites:
        latest_file = latest_sector_chart(
            "favorite_trading_tickers_ytd_bar_chart_*.png",
            "favorite_trading_tickers_ytd_bar_chart.png",
        )
        if latest_file:
            show_chart(latest_file, width=sector_chart_width)
        else:
            st.warning("Favorites YTD bar chart image not found.")

    with sub_tab_groups:
        group_ytd_charts = [
            ("MAG7", "mag7_ytd_bar_chart"),
            ("Semiconductors", "semiconductor_stocks_ytd_bar_chart"),
            ("Semi Equipment & Materials", "semiconductor_equipment_materials_ytd_bar_chart"),
            ("Software Infrastructure", "software_infrastructure_ytd_bar_chart"),
            ("Software Application", "software_application_ytd_bar_chart"),
            ("Restaurants", "restaurants_ytd_bar_chart"),
            ("Residential Construction", "residential_construction_ytd_bar_chart"),
            ("Banks Diversified", "banks_diversified_ytd_bar_chart"),
            ("Credit Services", "credit_services_ytd_bar_chart"),
            ("Energy Sector", "energy_sector_ytd_bar_chart"),
            ("Utilities Sector", "utilities_sector_ytd_bar_chart"),
        ]
        for group_tab, (group_label, group_prefix) in zip(
            st.tabs([label for label, _ in group_ytd_charts]), group_ytd_charts
        ):
            with group_tab:
                latest_file = latest_sector_chart(f"{group_prefix}_*.png", f"{group_prefix}.png")
                if latest_file:
                    show_chart(latest_file, width=sector_chart_width)
                else:
                    st.warning(f"{group_label} YTD bar chart image not found.")

#######################################################################################################################################################################

# Candle Strength
with tab_candle_strength:

    base_dir = DATA_DIR
    candle_chart_tab, candle_sectors_tab, candle_dataset_tab = st.tabs(
        ["Chart", "Sectors", "Full Dataset"]
    )
    with candle_chart_tab:
        candle_breadth_path = latest_valid_png(os.path.join(base_dir, "candle_strength_breadth_*_graph.png"))
        if candle_breadth_path:
            st.image(candle_breadth_path, use_container_width=True)
            st.caption(
                "Each bar uses unique tickers with a valid value for that measure. "
                "Green is above 50%; red includes exactly 50% and below."
            )
        else:
            st.warning("Candle strength breadth chart not found. Run the combined analysis script to generate it.")
    with candle_sectors_tab:
        candle_sectors_path = latest_valid_png(
            os.path.join(base_dir, "candle_strength_sectors_*_graph.png")
        )
        if candle_sectors_path:
            st.image(candle_sectors_path, use_container_width=True)
            st.caption(
                "The 24 sector/index ETFs are sorted by their average Daily, Weekly, "
                "and Monthly candle-strength scores."
            )
        else:
            st.warning("Sector candle strength chart not found. Run the combined analysis script to generate it.")

with candle_dataset_tab:
    etf_matches = glob.glob(os.path.join(base_dir, "ETF_CANDLE_STRENGTH*.xlsx"))

    st.markdown(
        """
        <style>
        div[data-testid="stDataFrame"] div[role="columnheader"] {
            text-align: center !important;
            justify-content: center !important;
            font-size: 0.82rem !important;
        }
        div[data-testid="stDataFrame"] div[role="gridcell"] {
            text-align: center !important;
            justify-content: center !important;
            font-size: 0.82rem !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    row_height = 24
    st.subheader("ETF Candle Strength")
    if etf_matches:
        latest_etf_file = max(etf_matches, key=os.path.getmtime)
        try:
            etf_df = pd.read_excel(latest_etf_file)
            etf_table_height = min(900, max(360, row_height * (len(etf_df) + 1) + 12))
            st.dataframe(
                etf_df,
                use_container_width=True,
                height=etf_table_height,
                hide_index=True,
                row_height=row_height,
            )
        except Exception as e:
            st.error(f"⚠️ Failed to load ETF candle strength XLSX file: {e}")
    else:
        st.warning("ETF candle strength file not found.")

#######################################################################################################################################################################

# Price and Volume Stats
with tab_beta:

    unusual_volume_tab, volume_stats_tab = st.tabs(["Unusual Volume", "Volume Stats"])

    base_dir = DATA_DIR

    st.markdown(
        """
        <style>
        div[data-testid="stDataFrame"] div[role="columnheader"] {
            text-align: center !important;
            justify-content: center !important;
            font-size: 0.82rem !important;
        }
        div[data-testid="stDataFrame"] div[role="gridcell"] {
            text-align: center !important;
            justify-content: center !important;
            font-size: 0.82rem !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    with unusual_volume_tab:
        st.subheader("Unusual Volume")
        st.write("Tickers with today's relative volume greater than 1.99, sorted from highest to lowest.")
        volume_stats_path = os.path.join(base_dir, "STOCKS_VOLUME_STATS.csv")

        if os.path.exists(volume_stats_path):
            try:
                unusual_volume_df = prepare_unusual_volume_table(pd.read_csv(volume_stats_path))
                if unusual_volume_df.empty:
                    st.info("No tickers currently have today's relative volume greater than 1.99.")
                else:
                    unusual_volume_table_height = min(
                        900, max(120, 24 * (len(unusual_volume_df) + 1) + 12),
                    )
                    st.dataframe(
                        unusual_volume_df,
                        use_container_width=True,
                        height=unusual_volume_table_height,
                        hide_index=True,
                        row_height=24,
                    )
            except Exception as e:
                st.error(f"⚠️ Failed to load unusual volume data: {e}")
        else:
            st.warning("STOCKS_VOLUME_STATS.csv file not found.")

    with volume_stats_tab:
        st.subheader("Volume Stats")
        st.write("Latest daily volume, 20 trading day average volume, today's relative volume (current / 20 day average), and AVG_DAILY_PCT_MOVE (average absolute close-to-close % move over the last 20 trading days).")
        volume_stats_path = os.path.join(base_dir, "STOCKS_VOLUME_STATS.csv")
        show_csv(volume_stats_path if os.path.exists(volume_stats_path) else None, "STOCKS_VOLUME_STATS")

#######################################################################################################################################################################

# Fed Funds Rate - SPY
with tab_fed_funds_spy:

    base_dir = DATA_DIR

    fed_calendar_tab, cpi_tab, ppi_tab, pce_tab, yield_curve_tab, gdp_growth_tab, two_year_fed_tab, fed_datasets_tab = st.tabs(
        ["Calendar", "CPI", "PPI", "PCE", "Yield Curve", "GDP Growth", "2-Year Yield vs Fed Funds", "Full Datasets"]
    )
    with cpi_tab:
        cpi_upcoming_tab, historical_cpi_tab = st.tabs(["Upcoming Calendar", "Historical CPI"])
        with cpi_upcoming_tab:
            cpi_calendar_path = latest_valid_png(
                os.path.join(base_dir, "cpi_release_calendar_*.png")
            )
            if cpi_calendar_path:
                st.image(cpi_calendar_path, use_container_width=True)
            else:
                st.warning("CPI release calendar PNG not found. Run the combined analysis script to generate it.")
        with historical_cpi_tab:
            for chart_title, pattern in (
                ("20-Year Index History", "cpi_20_year_history_*.png"),
                ("Month-over-Month Change", "cpi_month_over_month_*.png"),
                ("Year-over-Year Change", "cpi_year_over_year_*.png"),
            ):
                st.subheader(chart_title)
                cpi_history_path = latest_valid_png(os.path.join(base_dir, pattern))
                if cpi_history_path:
                    st.image(cpi_history_path, use_container_width=True)
                else:
                    st.warning(f"{chart_title} CPI PNG not found. Run the combined analysis script to generate it.")
    with ppi_tab:
        ppi_upcoming_tab, historical_ppi_tab = st.tabs(["Upcoming Calendar", "Historical PPI"])
        with ppi_upcoming_tab:
            ppi_calendar_path = latest_valid_png(
                os.path.join(base_dir, "ppi_release_calendar_*.png")
            )
            if ppi_calendar_path:
                st.image(ppi_calendar_path, use_container_width=True)
            else:
                st.warning("PPI release calendar PNG not found. Run the combined analysis script to generate it.")
        with historical_ppi_tab:
            for chart_title, pattern in (
                ("20-Year Index History", "ppi_20_year_history_*.png"),
                ("Month-over-Month Change", "ppi_month_over_month_*.png"),
                ("Year-over-Year Change", "ppi_year_over_year_*.png"),
            ):
                st.subheader(chart_title)
                ppi_history_path = latest_valid_png(os.path.join(base_dir, pattern))
                if ppi_history_path:
                    st.image(ppi_history_path, use_container_width=True)
                else:
                    st.warning(f"{chart_title} PPI PNG not found. Run the combined analysis script to generate it.")
    with pce_tab:
        pce_upcoming_tab, historical_pce_tab = st.tabs(["Upcoming Calendar", "Historical PCE"])
        with pce_upcoming_tab:
            pce_calendar_path = latest_valid_png(
                os.path.join(base_dir, "pce_release_calendar_*.png")
            )
            if pce_calendar_path:
                st.image(pce_calendar_path, use_container_width=True)
            else:
                st.warning("PCE release calendar PNG not found. Run the combined analysis script to generate it.")
        with historical_pce_tab:
            headline_pce_tab, core_pce_tab = st.tabs(["Headline PCE", "Core PCE"])
            for pce_container, prefix, label in (
                (headline_pce_tab, "pce_headline", "Headline PCE"),
                (core_pce_tab, "pce_core", "Core PCE"),
            ):
                with pce_container:
                    for chart_title, suffix in (
                        ("20-Year Index History", "20_year_history"),
                        ("Month-over-Month Change", "month_over_month"),
                        ("Year-over-Year Change", "year_over_year"),
                    ):
                        st.subheader(chart_title)
                        pce_history_path = latest_valid_png(
                            os.path.join(base_dir, f"{prefix}_{suffix}_*.png")
                        )
                        if pce_history_path:
                            st.image(pce_history_path, use_container_width=True)
                        else:
                            st.warning(
                                f"{chart_title} {label} PNG not found. "
                                "Run the combined analysis script to generate it."
                            )
    with gdp_growth_tab:
        gdp_growth_path = latest_valid_png(os.path.join(base_dir, "gdp_quarterly_growth_*.png"))
        if gdp_growth_path:
            show_chart(gdp_growth_path, max_width=1850, max_height=650)
        else:
            st.warning("GDP growth PNG not found. Run the combined analysis script to generate it.")
    with two_year_fed_tab:
        target_range_tab, spread_tab = st.tabs(
            ["Yield vs Target Range", "2-Year Minus Fed Funds"]
        )
        with target_range_tab:
            two_year_fed_path = latest_valid_png(
                os.path.join(base_dir, "two_year_yield_fed_funds_*.png")
            )
            if two_year_fed_path:
                show_chart(two_year_fed_path, max_width=1850, max_height=650)
            else:
                st.warning("2-year yield/Fed Funds PNG not found. Run the combined analysis script to generate it.")
        with spread_tab:
            two_year_spread_path = latest_valid_png(
                os.path.join(base_dir, "two_year_fed_funds_spread_*.png")
            )
            if two_year_spread_path:
                show_chart(two_year_spread_path, max_width=1850, max_height=650)
            else:
                st.warning("2-year minus Fed Funds PNG not found. Run the combined analysis script to generate it.")
    with yield_curve_tab:
        yield_curve_path = latest_valid_png(os.path.join(base_dir, "treasury_yield_curve_*.png"))
        if yield_curve_path:
            show_chart(yield_curve_path, max_width=1600, max_height=720)
        else:
            st.warning("Treasury yield curve PNG not found. Run the combined analysis script to generate it.")
    with fed_calendar_tab:
        fed_calendar_path = latest_valid_png(os.path.join(base_dir, "fed_meeting_calendar_*.png"))
        if fed_calendar_path:
            show_chart(fed_calendar_path, max_width=1800, max_height=720)
        else:
            st.warning("Fed meeting calendar PNG not found. Run the combined analysis script to generate it.")

    with fed_datasets_tab:
        fed_meeting_matches = glob.glob(os.path.join(base_dir, "fed_meeting_dates_*.csv"))
        if fed_meeting_matches:
            latest_fed_meetings = max(fed_meeting_matches, key=os.path.getmtime)
            try:
                fed_meetings_df = pd.read_csv(latest_fed_meetings)
                upcoming_meetings = fed_meetings_df[fed_meetings_df["STATUS"] == "Upcoming"]
                prior_meetings = fed_meetings_df[fed_meetings_df["STATUS"] == "Prior"].iloc[::-1]
                st.write("Upcoming meetings")
                st.dataframe(upcoming_meetings, use_container_width=True, hide_index=True)
                st.write("Prior meetings (most recent first)")
                st.dataframe(prior_meetings, use_container_width=True, hide_index=True)
            except Exception as e:
                st.error(f"⚠️ Failed to load Fed meeting dates CSV file: {e}")
        else:
            st.warning("Fed meeting dates CSV file not found.")
