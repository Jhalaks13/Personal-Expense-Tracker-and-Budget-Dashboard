"""
Personal Expense Tracker and Budget Dashboard (Streamlit + Plotly).

Run locally from the project root:
    streamlit run dashboard/app.py
"""

from pathlib import Path
import sys

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Ensure project root is importable regardless of launch working directory
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from dashboard.dashboard_utils import (
    build_category_summary,
    build_merchant_drilldown,
    build_monthly_category_budget_status,
    build_monthly_trend,
    build_payment_method_summary,
    compute_kpis,
    filter_budgets,
    filter_expenses,
    format_inr,
    load_cleaned_expenses,
    load_monthly_budgets,
)

# Page configuration
st.set_page_config(
    page_title="Personal Expense Tracker & Budget Dashboard",
    page_icon="💳",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Subtle, clean styling for executive KPI cards and responsive layout
st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }
    .kpi-card {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 1rem 1.1rem;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
    }
    .kpi-label {
        font-size: 0.82rem;
        font-weight: 600;
        color: #64748B;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        margin-bottom: 0.25rem;
    }
    .kpi-value {
        font-size: 1.45rem;
        font-weight: 700;
        color: #0F172A;
        line-height: 1.2;
    }
    .kpi-sub {
        font-size: 0.78rem;
        color: #64748B;
        margin-top: 0.3rem;
    }
    .kpi-green { color: #059669; }
    .kpi-red   { color: #DC2626; }
    .kpi-navy  { color: #1E3A8A; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def get_source_data():
    """Load processed expenses and monthly budgets cleanly with Streamlit cache."""
    expenses = load_cleaned_expenses()
    budgets = load_monthly_budgets()
    return expenses, budgets


def render_kpi_card(label: str, value: str, subtext: str, tone_class: str = "") -> None:
    """Render a clean, consistent HTML KPI card."""
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value {tone_class}">{value}</div>
            <div class="kpi-sub">{subtext}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    expenses_df, budgets_df = get_source_data()

    # Header
    st.title("Personal Expense Tracker & Budget Dashboard")
    st.caption(
        "Interactive FY 2025 Analytics | Net Spending = Expenses - Refunds | "
        "Source: Python-cleaned transactions & monthly category budgets"
    )

    # Sidebar Filters
    st.sidebar.header("Dashboard Filters")

    all_months = sorted(
        set(expenses_df["month"].unique()).union(set(budgets_df["month"].unique()))
    )
    all_categories = sorted(
        set(expenses_df["category"].unique()).union(set(budgets_df["category"].unique()))
    )
    all_payment_methods = sorted(expenses_df["payment_method"].unique().tolist())
    all_tx_types = ["Expense", "Refund"]

    selected_months = st.sidebar.multiselect(
        "Month (YYYY-MM)",
        options=all_months,
        default=all_months,
    )
    selected_categories = st.sidebar.multiselect(
        "Category",
        options=all_categories,
        default=all_categories,
    )
    selected_payments = st.sidebar.multiselect(
        "Payment Method",
        options=all_payment_methods,
        default=all_payment_methods,
    )
    selected_tx_types = st.sidebar.multiselect(
        "Transaction Type",
        options=all_tx_types,
        default=all_tx_types,
    )

    st.sidebar.divider()
    st.sidebar.info(
        f"**Dataset Scope:** {len(expenses_df):,} cleaned transactions "
        f"({expenses_df['transaction_date'].min()} to {expenses_df['transaction_date'].max()}) "
        f"& {len(budgets_df):,} monthly budget targets."
    )

    # Apply filters
    filtered_exp = filter_expenses(
        expenses_df,
        months=selected_months,
        categories=selected_categories,
        payment_methods=selected_payments,
        transaction_types=selected_tx_types,
    )
    filtered_bud = filter_budgets(
        budgets_df,
        months=selected_months,
        categories=selected_categories,
    )

    if not selected_months or not selected_categories or not selected_tx_types:
        st.warning("Select at least one Month, Category, and Transaction Type in the sidebar.")
        return

    if selected_tx_types == ["Refund"]:
        st.info(
            "Showing **Refund** transactions only (`Total Expenses = ₹0.00`). "
            "Refunds reduce net spending and are never counted as positive expenses."
        )

    # Compute KPIs & Aggregations
    kpis = compute_kpis(filtered_exp, filtered_bud)
    monthly_df = build_monthly_trend(filtered_exp, filtered_bud)
    category_df = build_category_summary(filtered_exp, filtered_bud)
    payment_df = build_payment_method_summary(filtered_exp)
    breach_detail_df = build_monthly_category_budget_status(filtered_exp, filtered_bud)

    # Top KPI Card Row
    col1, col2, col3, col4, col5, col6 = st.columns(6)
    with col1:
        render_kpi_card(
            "Total Expenses",
            format_inr(kpis["total_expenses"]),
            f"{kpis['expense_count']:,} purchase txns",
            "kpi-navy",
        )
    with col2:
        render_kpi_card(
            "Total Refunds",
            format_inr(kpis["total_refunds"]),
            f"{kpis['refund_count']:,} refund txns",
            "kpi-green",
        )
    with col3:
        render_kpi_card(
            "Net Spending",
            format_inr(kpis["net_spending"]),
            "Expenses - Refunds",
            "kpi-navy",
        )
    with col4:
        render_kpi_card(
            "Total Budget",
            format_inr(kpis["total_budget"]),
            f"{kpis['budgeted_pairs_count']:,} category-months",
        )
    with col5:
        rem_tone = "kpi-green" if kpis["remaining_budget"] >= 0 else "kpi-red"
        rem_sub = (
            f"Budgeted only: {format_inr(kpis['remaining_budget_budgeted_only'])}"
            if kpis["uncategorised_count"] > 0 and "Uncategorised" in selected_categories
            else "Budget - Net Spending"
        )
        render_kpi_card(
            "Remaining Budget",
            format_inr(kpis["remaining_budget"]),
            rem_sub,
            rem_tone,
        )
    with col6:
        breach_tone = "kpi-red" if kpis["budget_breaches"] > 0 else "kpi-green"
        render_kpi_card(
            "Budget Breaches",
            f"{kpis['budget_breaches']:,}",
            "Category-months exceeded",
            breach_tone,
        )

    st.markdown("")

    # Row 1: Monthly Spending Trend (Line) & Category-wise Donut Chart
    r1_left, r1_right = st.columns((1.35, 1.0))

    with r1_left:
        st.subheader("Monthly Spending Trend vs Budget")
        if monthly_df.empty:
            st.info("No monthly data available for the active filters.")
        else:
            fig_trend = go.Figure()
            fig_trend.add_trace(
                go.Scatter(
                    x=monthly_df["month"],
                    y=monthly_df["net_spending"],
                    mode="lines+markers",
                    name="Net Spending",
                    line=dict(color="#1E3A8A", width=3),
                    marker=dict(size=8),
                    customdata=monthly_df[["gross_expenses", "total_refunds", "transaction_count"]],
                    hovertemplate=(
                        "<b>%{x}</b><br>"
                        "Net Spending: ₹%{y:,.2f}<br>"
                        "Gross Expenses: ₹%{customdata[0]:,.2f}<br>"
                        "Refunds: ₹%{customdata[1]:,.2f}<br>"
                        "Transactions: %{customdata[2]}<extra></extra>"
                    ),
                )
            )
            if monthly_df["total_budget"].sum() > 0:
                fig_trend.add_trace(
                    go.Scatter(
                        x=monthly_df["month"],
                        y=monthly_df["total_budget"],
                        mode="lines",
                        name="Allocated Budget",
                        line=dict(color="#64748B", width=2, dash="dash"),
                        hovertemplate="<b>%{x}</b><br>Budget: ₹%{y:,.2f}<extra></extra>",
                    )
                )
            fig_trend.update_layout(
                height=370,
                margin=dict(l=20, r=20, t=20, b=20),
                xaxis_title="Month",
                yaxis_title="Amount (INR)",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                hovermode="x unified",
            )
            st.plotly_chart(fig_trend, width="stretch")

    with r1_right:
        st.subheader("Category-wise Net Spending")
        donut_df = category_df[category_df["net_spending"] > 0].copy()
        if donut_df.empty:
            st.info("No positive category net spending for the current filter selection.")
        else:
            fig_donut = px.pie(
                donut_df,
                names="category",
                values="net_spending",
                hole=0.52,
                color_discrete_sequence=px.colors.qualitative.Safe,
            )
            fig_donut.update_traces(
                textposition="inside",
                textinfo="percent+label",
                hovertemplate=(
                    "<b>%{label}</b><br>"
                    "Net Spending: ₹%{value:,.2f}<br>"
                    "Share: %{percent}<extra></extra>"
                ),
            )
            fig_donut.update_layout(
                height=370,
                margin=dict(l=10, r=10, t=20, b=20),
                showlegend=False,
            )
            st.plotly_chart(fig_donut, width="stretch")

    # Row 2: Budget vs Actual Bar Chart & Payment Method Distribution
    r2_left, r2_right = st.columns((1.35, 1.0))

    with r2_left:
        st.subheader("Budget vs Actual Net Spending by Category")
        bva_chart_df = category_df[category_df["total_budget"] > 0].copy()
        if bva_chart_df.empty:
            st.info("Select at least one budgeted category to view Budget vs Actual.")
        else:
            bva_chart_df = bva_chart_df.sort_values("net_spending", ascending=True)
            actual_colors = [
                "#DC2626" if row["net_spending"] > row["total_budget"] else "#1E3A8A"
                for _, row in bva_chart_df.iterrows()
            ]
            fig_bva = go.Figure()
            fig_bva.add_trace(
                go.Bar(
                    y=bva_chart_df["category"],
                    x=bva_chart_df["total_budget"],
                    name="Allocated Budget",
                    orientation="h",
                    marker_color="#94A3B8",
                    hovertemplate="<b>%{y}</b><br>Budget: ₹%{x:,.2f}<extra></extra>",
                )
            )
            fig_bva.add_trace(
                go.Bar(
                    y=bva_chart_df["category"],
                    x=bva_chart_df["net_spending"],
                    name="Net Spending",
                    orientation="h",
                    marker_color=actual_colors,
                    customdata=bva_chart_df[["remaining_budget", "utilization_pct", "total_refunds"]],
                    hovertemplate=(
                        "<b>%{y}</b><br>"
                        "Net Spending: ₹%{x:,.2f}<br>"
                        "Remaining: ₹%{customdata[0]:,.2f}<br>"
                        "Utilization: %{customdata[1]:.1f}%<br>"
                        "Refunds Subtracted: ₹%{customdata[2]:,.2f}<extra></extra>"
                    ),
                )
            )
            fig_bva.update_layout(
                barmode="group",
                height=390,
                margin=dict(l=20, r=20, t=20, b=20),
                xaxis_title="Amount (INR)",
                yaxis_title="",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(fig_bva, width="stretch")

    with r2_right:
        st.subheader("Payment Method Distribution")
        pm_positive = payment_df[payment_df["net_spending"] > 0].copy()
        if not pm_positive.empty:
            fig_pm = px.pie(
                pm_positive,
                names="payment_method",
                values="net_spending",
                color_discrete_sequence=px.colors.qualitative.Set2,
            )
            metric_label = "Net Spending"
        elif not payment_df.empty and payment_df["total_refunds"].sum() > 0:
            fig_pm = px.pie(
                payment_df[payment_df["total_refunds"] > 0],
                names="payment_method",
                values="total_refunds",
                color_discrete_sequence=px.colors.qualitative.Set2,
            )
            metric_label = "Refund Amount"
        else:
            fig_pm = None
            metric_label = ""

        if fig_pm is None:
            st.info("No payment method data available for the active filters.")
        else:
            fig_pm.update_traces(
                textposition="inside",
                textinfo="percent+label",
                hovertemplate=(
                    "<b>%{label}</b><br>"
                    f"{metric_label}: ₹%{{value:,.2f}}<br>"
                    "Share: %{percent}<extra></extra>"
                ),
            )
            fig_pm.update_layout(
                height=390,
                margin=dict(l=10, r=10, t=20, b=20),
                legend=dict(orientation="h", yanchor="bottom", y=-0.05, xanchor="center", x=0.5),
            )
            st.plotly_chart(fig_pm, width="stretch")

    # Row 3: Monthly Expense Comparison (Gross vs Refunds vs Net)
    st.subheader("Monthly Expense Comparison (Gross Expenses, Refunds & Net Spending)")
    if monthly_df.empty:
        st.info("No monthly comparison data available for the active filters.")
    else:
        fig_mcomp = go.Figure()
        fig_mcomp.add_trace(
            go.Bar(
                x=monthly_df["month"],
                y=monthly_df["gross_expenses"],
                name="Gross Expenses",
                marker_color="#3B82F6",
                hovertemplate="<b>%{x}</b><br>Gross Expenses: ₹%{y:,.2f}<extra></extra>",
            )
        )
        fig_mcomp.add_trace(
            go.Bar(
                x=monthly_df["month"],
                y=monthly_df["total_refunds"],
                name="Total Refunds",
                marker_color="#10B981",
                hovertemplate="<b>%{x}</b><br>Refunds: ₹%{y:,.2f}<extra></extra>",
            )
        )
        fig_mcomp.add_trace(
            go.Bar(
                x=monthly_df["month"],
                y=monthly_df["net_spending"],
                name="Net Spending",
                marker_color="#1E3A8A",
                hovertemplate="<b>%{x}</b><br>Net Spending: ₹%{y:,.2f}<extra></extra>",
            )
        )
        fig_mcomp.update_layout(
            barmode="group",
            height=360,
            margin=dict(l=20, r=20, t=20, b=20),
            xaxis_title="Month",
            yaxis_title="Amount (INR)",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        st.plotly_chart(fig_mcomp, width="stretch")

    st.divider()

    # Category-Level Drill-Down & Budget Breach Monitoring
    st.subheader("Category-Level Drill-Down & Budget Breaches")
    drill_left, drill_right = st.columns((1.1, 1.2))

    with drill_left:
        drill_options = ["All"] + sorted(filtered_exp["category"].unique().tolist())
        drill_category = st.selectbox(
            "Select Category to Drill Down",
            options=drill_options,
            index=0,
        )
        cat_txns, merch_summary = build_merchant_drilldown(filtered_exp, drill_category)

        cat_kpis = compute_kpis(
            cat_txns,
            filtered_bud if drill_category == "All" else filtered_bud[filtered_bud["category"] == drill_category],
        )
        d1, d2, d3 = st.columns(3)
        d1.metric("Gross Expenses", format_inr(cat_kpis["total_expenses"]))
        d2.metric("Refunds", format_inr(cat_kpis["total_refunds"]))
        d3.metric("Net Spending", format_inr(cat_kpis["net_spending"]))

        if merch_summary.empty:
            st.info("No merchant records for this category and filter combination.")
        else:
            top_merchants = merch_summary.head(10).sort_values("net_spending", ascending=True)
            fig_merch = go.Figure(
                go.Bar(
                    x=top_merchants["net_spending"],
                    y=top_merchants["merchant"],
                    orientation="h",
                    marker_color="#1E3A8A",
                    customdata=top_merchants[["transaction_count", "total_refunds"]],
                    hovertemplate=(
                        "<b>%{y}</b><br>"
                        "Net Spending: ₹%{x:,.2f}<br>"
                        "Transactions: %{customdata[0]}<br>"
                        "Refunds: ₹%{customdata[1]:,.2f}<extra></extra>"
                    ),
                )
            )
            fig_merch.update_layout(
                title=f"Top Merchants ({drill_category})",
                height=340,
                margin=dict(l=15, r=15, t=40, b=20),
                xaxis_title="Net Spending (INR)",
                yaxis_title="",
            )
            st.plotly_chart(fig_merch, width="stretch")

    with drill_right:
        breach_view = breach_detail_df.copy()
        if drill_category != "All":
            breach_view = breach_view[breach_view["category"] == drill_category]

        only_breached = st.checkbox("Show Budget Exceeded rows only", value=True)
        if only_breached:
            breach_view = breach_view[breach_view["budget_status"] == "BUDGET EXCEEDED"]

        st.markdown(f"**Monthly Budget Check Table** ({len(breach_view)} rows)")
        if breach_view.empty:
            st.success("No budget breaches found for the current selection.")
        else:
            st.dataframe(
                breach_view[
                    [
                        "month",
                        "category",
                        "budget_amount",
                        "net_spending",
                        "remaining_budget",
                        "utilization_pct",
                        "budget_status",
                    ]
                ].sort_values(["month", "remaining_budget"]),
                width="stretch",
                hide_index=True,
                height=370,
            )

    st.divider()

    # Transaction Table Explorer
    st.subheader("Transaction Explorer")
    search_query = st.text_input(
        "Search by Transaction ID, Merchant, or Description",
        placeholder="e.g., Swiggy, Refund, TXN2025, Uncategorised...",
    ).strip().lower()

    tx_display = cat_txns.copy()
    if search_query:
        mask = (
            tx_display["transaction_id"].str.lower().str.contains(search_query, na=False)
            | tx_display["merchant"].str.lower().str.contains(search_query, na=False)
            | tx_display["description"].str.lower().str.contains(search_query, na=False)
        )
        tx_display = tx_display[mask]

    st.caption(f"Showing {len(tx_display):,} matching transaction(s)")
    display_cols = [
        "transaction_id",
        "transaction_date",
        "month",
        "category",
        "merchant",
        "description",
        "payment_method",
        "transaction_type",
        "amount",
    ]
    st.dataframe(
        tx_display[display_cols],
        width="stretch",
        hide_index=True,
        height=360,
    )

    csv_bytes = tx_display[display_cols].to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download Filtered Transactions (CSV)",
        data=csv_bytes,
        file_name="filtered_expenses.csv",
        mime="text/csv",
    )


if __name__ == "__main__":
    main()
