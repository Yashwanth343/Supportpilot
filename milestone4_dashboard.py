"""
SupportPilot — Streamlit Analytics Dashboard
===========================================
Interactive support analytics and automated escalation dashboard.

Run locally:
    streamlit run milestone4_dashboard.py
"""

import streamlit as st
import pandas as pd
import plotly.express as px
from milestone4_engine import (
    BENCHMARK_DATA,
    check_escalation,
    get_dataframe,
    calculate_metrics,
    get_escalated_records
)

# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------
st.set_page_config(
    page_title="SupportPilot Dashboard",
    page_icon="🎫",
    layout="wide"
)

st.title("🎫 SupportPilot – AI Ticket Resolution Agent")
st.subheader("Dashboard & Automatic Escalation")

# Sidebar DataSource Toggle
st.sidebar.header("⚙️ Data Source")
data_source = st.sidebar.radio(
    "Choose Dataset:",
    ["Benchmark Dataset", "Live Enterprise Database Tickets"],
    index=0
)

use_db = (data_source == "Live Enterprise Database Tickets")
df = get_dataframe(use_database=use_db)
metrics = calculate_metrics(df)

# --------------------------------------------------
# KPI DASHBOARD
# --------------------------------------------------
st.markdown("## 📊 Support Analytics")

# Top 4 Metrics
col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Tickets", metrics["total_tickets"])
col2.metric("AI Resolution Rate", f"{metrics['ai_resolution_rate']:.1f}%")
col3.metric("Avg Resolution Time", f"{metrics['average_resolution_time']:.1f} min")
col4.metric("Customer Satisfaction", f"{metrics['customer_satisfaction']:.1f}/5")

# Secondary 4 Metrics
col5, col6, col7, col8 = st.columns(4)
col5.metric("Classification Accuracy", f"{metrics['classification_accuracy']:.1f}%")
col6.metric("Resolution Success", f"{metrics['resolution_success_rate']:.1f}%")
col7.metric("KB Coverage", f"{metrics['kb_coverage']:.1f}%")
col8.metric("System Uptime", f"{metrics['system_uptime']}%")

# Extra 9th Metric
st.metric("Average AI Response Time", f"{metrics['average_ai_response_time']:.2f} sec")

st.markdown("---")

# --------------------------------------------------
# --------------------------------------------------
# CHART 1 – TICKET CATEGORY
# --------------------------------------------------
st.markdown("## 📈 Ticket Analysis")
category_count = (
    df["category"]
    .value_counts()
    .reset_index()
)
category_count.columns = [
    "Category",
    "Tickets"
]
fig_category = px.bar(
    category_count,
    x="Category",
    y="Tickets",
    title="Tickets by Category"
)
st.plotly_chart(
    fig_category,
    use_container_width=True
)

# --------------------------------------------------
# CHART 2 – RESOLUTION STATUS
# --------------------------------------------------
status_count = (
    df["status"]
    .value_counts()
    .reset_index()
)
status_count.columns = [
    "Status",
    "Tickets"
]
fig_status = px.pie(
    status_count,
    names="Status",
    values="Tickets",
    title="AI Resolution vs Escalation"
)
st.plotly_chart(
    fig_status,
    use_container_width=True
)

# --------------------------------------------------
# CHART 3 – PRIORITY
# --------------------------------------------------
priority_count = (
    df["priority"]
    .value_counts()
    .reset_index()
)
priority_count.columns = [
    "Priority",
    "Tickets"
]
fig_priority = px.bar(
    priority_count,
    x="Priority",
    y="Tickets",
    title="Tickets by Priority"
)
st.plotly_chart(
    fig_priority,
    use_container_width=True
)

st.markdown("---")

# --------------------------------------------------
# ESCALATION SECTION
# --------------------------------------------------
st.markdown("## 🚨 Automatic Escalation")
escalated_tickets = df[df["status"] == "Escalate"]
st.write(f"Tickets requiring human intervention: **{len(escalated_tickets)}**")

display_cols = [
    "ticket_id",
    "category",
    "priority",
    "ai_confidence",
    "resolution_success",
    "customer_requested_human",
    "status"
]
existing_display_cols = [c for c in display_cols if c in escalated_tickets.columns]
st.dataframe(escalated_tickets[existing_display_cols], use_container_width=True)

# --------------------------------------------------
# HUMAN INTERVENTION MONITOR
# --------------------------------------------------
st.markdown("## 👨‍💻 Human Intervention Monitor")
for _, ticket in escalated_tickets.iterrows():
    st.warning(
        f"Ticket {ticket['ticket_id']} requires human support | "
        f"Priority: {ticket['priority']} | "
        f"AI Confidence: {ticket['ai_confidence']:.2f}"
    )

# --------------------------------------------------
# FOOTER
# --------------------------------------------------
st.markdown("---")
st.success("SupportPilot monitoring is active.")
