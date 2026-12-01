"""Streamlit page (UI layer): inputs, stock analysis, suggested portfolio, comparison, scenario, strategy and limits,
disclaimer.

Run from the repository root:  streamlit run app.py
"""
import pandas as pd
import streamlit as st

import data_loader
from metrics import build_metrics_table
from portfolio import (SCENARIO_DROP, allocate, equal_weight_comparison, final_value, portfolio_return,
                       scenario_drop)
from strategies import get_strategy
from validation import PROFILES, parse_amount


@st.cache_data(show_spinner=False)
def load_universe(path):
    """Metrics table and metadata for the snapshot in path. Raises data_loader.SnapshotError."""
    prices, metadata = data_loader.load_snapshot(path)
    return build_metrics_table(prices, metadata), metadata


def escape(body):
    """Keep dollar signs literal; Streamlit Markdown reads $...$ as maths."""
    return body.replace("$", "\\$")


def money(value):
    return f"${value:,.2f}"


def percent(value):
    return f"{value:.2%}"


def show_analysis(table):
    st.header("Stock analysis")
    st.write(f"All {len(table)} stocks in the universe, lowest volatility first. Historical return is the change "
             "in adjusted close over the window; volatility is the annualised standard deviation of daily "
             "returns. The lowest third by volatility is the Conservative band, the highest third the Growth "
             "band, the rest the Balanced band.")
    st.table(pd.DataFrame({
        "Ticker": table["ticker"],
        "Company": table["name"],
        "Sector": table["sector"],
        "Historical return": table["return"].map(percent),
        "Volatility": table["volatility"].map(percent),
        "Risk band": table["band"],
    }), hide_index=True)


def show_suggestion(table, amount, profile):
    strategy = get_strategy(profile)
    try:
        selection = strategy.select(table)
    except ValueError as error:
        st.error(escape(f"No suggestion is possible with this snapshot: {error}"))
        return
    picks = table.set_index("ticker").loc[list(selection.tickers)]
    dollars = allocate(amount, selection.weights)
    ret = portfolio_return(selection.weights, picks["return"])
    value = final_value(amount, ret)

    st.header(escape(f"Suggested portfolio: {profile}, {money(amount)}"))
    st.table(pd.DataFrame({
        "Ticker": [*selection.tickers, "Total"],
        "Weight": [*map(percent, selection.weights), percent(sum(selection.weights))],
        "Allocation": [*map(money, dollars), money(sum(dollars))],
        "Historical return": [*picks["return"].map(percent), ""],
        "Sector": [*picks["sector"], ""],
        "Company": [*picks["name"], ""],
    }), hide_index=True)
    st.markdown(escape(f"Portfolio historical return: **{percent(ret)}**  \n"
                       f"Estimated final value: **{money(value)}**"))
    st.write("Estimated final value = amount × (1 + portfolio historical return), the value the amount would "
             "have reached over the window. Fractional shares are assumed. Dollar amounts are rounded to cents, "
             "and the last holding takes any leftover cents so the total equals the amount exactly.")

    st.header("Why these stocks")
    reasons, summary = strategy.explain(table, selection)
    st.markdown(escape("\n".join(f"- {reason}" for reason in reasons)))
    st.header(f"How the {profile} profile affected the result")
    st.markdown(escape(summary))

    st.header("Equal-weight comparison")
    equal_ret, equal_value = equal_weight_comparison(amount, picks["return"])
    weights = "/".join(f"{w * 100:.0f}" for w in selection.weights)
    st.table(pd.DataFrame({
        "Weights": [f"Suggested ({weights})", "Equal (25% each)"],
        "Historical return": [percent(ret), percent(equal_ret)],
        "Estimated final value": [money(value), money(equal_value)],
    }), hide_index=True)
    st.write("The same four stocks in both rows.")

    drop = f"{SCENARIO_DROP:.0%}"
    st.header(f"Scenario: every holding falls {drop}")
    values, loss, remaining = scenario_drop(dollars)
    st.table(pd.DataFrame({
        "Ticker": [*selection.tickers, "Total"],
        "Invested": [*map(money, dollars), money(amount)],
        f"Value after a {drop} fall": [*map(money, values), money(remaining)],
    }), hide_index=True)
    st.markdown(escape(f"Total loss: **{money(loss)}**  \nRemaining value: **{money(remaining)}**"))
    st.write(f"Because every holding falls by the same {drop}, the total loss is {drop} of the amount invested "
             "whatever the weights are. Holding values are rounded to cents, and the last holding takes any "
             "leftover cents so the values add up to the remaining value exactly.")


def show_strategy_and_limits():
    st.header("How the strategy works and its limits")
    st.write("The 20 stocks are split into three risk bands by volatility, and the chosen risk profile picks the band. "
             "Inside that band, stocks are taken by historical return over the year, highest first, until there are "
             "four, with at most two from one sector and at least three sectors in all. If the band cannot give four "
             "stocks this way, the nearest stocks by volatility are added to it. Each profile has its own fixed "
             "weights.")
    st.markdown("Limits:\n\n"
                "- It uses one year of prices, and past results do not predict future ones.\n"
                "- The stocks are chosen and measured on the same year, which flatters the results.\n"
                "- The 20 stocks are large companies that are successful today.\n"
                "- Four stocks from at least three sectors is limited diversification.\n"
                "- Volatility is the only risk measure. Fees, taxes and how stocks move together are ignored.")


def show_disclaimer(metadata):
    window = metadata["window"]
    st.header("Disclaimer")
    st.markdown("**Educational only. This is not financial advice. "
                "Past performance does not predict future results.**")
    st.markdown(escape(f"Data source: Yahoo Finance via yfinance {metadata['yfinance_version']}. "
                       f"Window: adjusted daily closes from {window['first_close']} to {window['last_close']}. "
                       f"Downloaded on {metadata['download_date']}."))


st.set_page_config(page_title="Stock Portfolio Suggestion Engine")
st.title("Stock Portfolio Suggestion Engine")
st.write("Enter an amount and a risk profile to get a four-stock suggestion from a fixed 20-stock universe, "
         "based on one year of historical prices.")

try:
    table, metadata = load_universe(data_loader.DEFAULT_SNAPSHOT_DIR)
except data_loader.SnapshotError as error:
    st.error(escape(f"Could not load the price snapshot. Run `python scripts/fetch_snapshot.py` from the project "
                    f"folder, then reload this page.\n\nDetails: {error}"))
    st.stop()

amount, amount_error = parse_amount(st.text_input("Investment amount in USD (100 to 10,000,000)", value="10000"))
if amount_error:
    st.error(escape(amount_error))
profile = st.selectbox("Risk profile", PROFILES)

show_analysis(table)
if amount is not None:
    show_suggestion(table, amount, profile)
show_strategy_and_limits()
show_disclaimer(metadata)
