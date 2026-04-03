import streamlit as st
import requests
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
from datetime import date

API = "http://localhost:8000"

st.set_page_config(
    page_title="FinSight AI",
    page_icon="💰",
    layout="wide"
)

# ── Sidebar ───────────────────────────────────────────────
st.sidebar.title("💰 FinSight AI")
st.sidebar.markdown("Personal Finance Intelligence")

@st.cache_data(ttl=30)
def get_users():
    try:
        r = requests.get(f"{API}/api/users/")
        return r.json()["users"]
    except:
        return []

def api_get(path):
    try:
        r = requests.get(f"{API}{path}")
        return r.json()
    except Exception as e:
        st.error(f"API error: {e}")
        return None

users = get_users()
if not users:
    st.error("Backend not running. Start with: uvicorn main:app --reload")
    st.stop()

# ── User selector ─────────────────────────────────────────
user_options = {f"User {u['user_id']} — {u['name']} ({u['city']})": u['user_id'] for u in users}
selected_label = st.sidebar.selectbox("Select User", list(user_options.keys()))
user_id = user_options[selected_label]

page = st.sidebar.radio("Navigate", [
    "👤 Create Profile",
    "📊 Dashboard",
    "⚠️ Anomalies",
    "🔴 Risk Score",
    "📈 Forecast",
    "➕ Add Transaction",
    "💳 My Transactions",
    "🤖 AI Advisor",
])

st.sidebar.markdown("---")
st.sidebar.caption("Built with FastAPI + Streamlit")


# ══════════════════════════════════════════════════════════
# PAGE: CREATE PROFILE
# ══════════════════════════════════════════════════════════
if page == "👤 Create Profile":
    st.title("👤 Create Your Profile")
    st.caption("Fill in your details to get personalised financial analysis")

    with st.form("create_profile_form"):
        st.subheader("Personal Details")
        col1, col2 = st.columns(2)

        with col1:
            name            = st.text_input("Full Name", placeholder="e.g. Rahul Sharma")
            age             = st.number_input("Age", min_value=18, max_value=70, value=25)
            city            = st.text_input("City", placeholder="e.g. Mumbai")
            marital_status  = st.selectbox("Marital Status", ["Single", "Married"])

        with col2:
            monthly_income    = st.number_input("Monthly Income (₹)", min_value=5000, step=1000, value=50000)
            employment_type   = st.selectbox("Employment Type", ["Salaried", "Self-Employed"])
            dependents        = st.number_input("Number of Dependents", min_value=0, max_value=10, value=0)
            spending_personality = st.selectbox(
                "Spending Style",
                ["saver", "balanced", "spender"],
                help="Saver: spend <50% income | Balanced: ~70% | Spender: ~90%"
            )

        st.markdown("---")
        submitted = st.form_submit_button("Create My Profile", type="primary")

        if submitted:
            if not name or not city:
                st.error("Please fill in your name and city.")
            else:
                payload = {
                    "name":                 name,
                    "age":                  age,
                    "city":                 city,
                    "employment_type":      employment_type,
                    "marital_status":       marital_status,
                    "dependents":           dependents,
                    "monthly_income":       monthly_income,
                    "spending_personality": spending_personality,
                }
                try:
                    r = requests.post(f"{API}/api/users/create", json=payload)
                    if r.status_code == 200:
                        data = r.json()
                        st.success(f"Profile created for **{data['name']}**!")
                        st.info(f"Your User ID is **{data['user_id']}** — select yourself from the sidebar to see your analysis.")
                        st.cache_data.clear()
                    else:
                        st.error(f"Error: {r.json()}")
                except Exception as e:
                    st.error(f"Could not connect to backend: {e}")

    st.markdown("---")
    st.subheader("Next Steps After Creating Profile")
    st.markdown("""
    1. Select your name from the **sidebar dropdown**
    2. Go to **➕ Add Transaction** to enter your income and expenses
    3. Visit **📊 Dashboard** to see your spending breakdown
    4. Check **🔴 Risk Score** for your financial health
    5. Ask the **🤖 AI Advisor** anything about your finances
    """)


# ══════════════════════════════════════════════════════════
# PAGE: DASHBOARD
# ══════════════════════════════════════════════════════════
elif page == "📊 Dashboard":
    st.title("📊 Spending Dashboard")

    profile  = api_get(f"/api/users/{user_id}")
    cashflow = api_get(f"/api/spending/cashflow/{user_id}")
    patterns = api_get(f"/api/spending/patterns/{user_id}")

    if profile:
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Monthly Income",  f"₹{profile['monthly_income']:,}")
        col2.metric("Personality",     profile['spending_personality'].capitalize())
        col3.metric("City",            profile['city'])
        col4.metric("Savings Rate",    f"{patterns['savings_rate_pct']}%" if patterns else "N/A")

    st.markdown("---")
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Category Breakdown (This Month)")
        month     = date.today().strftime("%Y-%m")
        breakdown = api_get(f"/api/spending/breakdown/{user_id}?month={month}")

        if breakdown and breakdown["breakdown"]:
            df  = pd.DataFrame(breakdown["breakdown"])
            fig = px.pie(df, values="total", names="category",
                         title=f"Total: ₹{breakdown['total_spending']:,}",
                         color_discrete_sequence=px.colors.sequential.RdBu)
            fig.update_traces(textposition='inside', textinfo='percent+label')
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No spending data for this month yet. Add transactions first!")

    with col2:
        st.subheader("Cashflow — Last 6 Months")
        if cashflow and cashflow["cashflow"]:
            df  = pd.DataFrame(cashflow["cashflow"])
            fig = go.Figure()
            fig.add_bar(x=df["month"], y=df["income"],   name="Income",   marker_color="#2ecc71")
            fig.add_bar(x=df["month"], y=df["expenses"], name="Expenses", marker_color="#e74c3c")
            fig.add_scatter(x=df["month"], y=df["net"],  name="Net",
                            mode="lines+markers", line=dict(color="#3498db", width=2))
            fig.update_layout(barmode="group", xaxis_title="Month", yaxis_title="₹")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No cashflow data yet. Add some transactions first!")

    if patterns:
        st.markdown("---")
        st.subheader("Spending Patterns")
        col1, col2, col3 = st.columns(3)

        col1.metric("Peak Spending Day", patterns.get("peak_spending_day", "N/A"))

        top_merchants = patterns.get("top_merchants", [])
        if top_merchants:
            col2.markdown("**Top Merchants**")
            for m in top_merchants[:3]:
                col2.write(f"• {m['merchant']} — ₹{m['total_spent']:,}")

        day_patterns = patterns.get("day_type_patterns", [])
        if day_patterns:
            col3.markdown("**Weekend vs Weekday**")
            for d in day_patterns:
                col3.write(f"• {d['day_type'].capitalize()}: ₹{d['avg_spend']:,} avg")


# ══════════════════════════════════════════════════════════
# PAGE: ANOMALIES
# ══════════════════════════════════════════════════════════
elif page == "⚠️ Anomalies":
    st.title("⚠️ Unusual Transactions")
    st.caption("Transactions flagged as unusually large (3–7x category average)")

    data = api_get(f"/api/spending/anomalies/{user_id}")
    if data:
        st.metric("Total Anomalies Found", data["anomaly_count"])
        if data["anomalies"]:
            df = pd.DataFrame(data["anomalies"])
            df["amount"] = df["amount"].apply(lambda x: f"₹{x:,.2f}")
            st.dataframe(df, use_container_width=True)
        else:
            st.success("No anomalies found for this user.")


# ══════════════════════════════════════════════════════════
# PAGE: RISK SCORE
# ══════════════════════════════════════════════════════════
elif page == "🔴 Risk Score":
    st.title("🔴 Financial Risk Assessment")

    risk   = api_get(f"/api/risk/score/{user_id}")
    stress = api_get(f"/api/risk/stress/{user_id}")

    if risk:
        col1, col2 = st.columns(2)

        with col1:
            fig = go.Figure(go.Indicator(
                mode="gauge+number",
                value=risk["risk_score"],
                title={"text": f"Risk Score — {risk['risk_label']}"},
                gauge={
                    "axis":  {"range": [0, 100]},
                    "bar":   {"color": "#2ecc71" if risk["risk_score"] >= 70 else
                                       "#f39c12" if risk["risk_score"] >= 40 else "#e74c3c"},
                    "steps": [
                        {"range": [0,  40], "color": "#fadbd8"},
                        {"range": [40, 70], "color": "#fdebd0"},
                        {"range": [70,100], "color": "#d5f5e3"},
                    ]
                }
            ))
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            st.subheader("Score Breakdown")
            bd = risk["breakdown"]

            st.markdown("**Debt-to-Income**")
            st.progress(bd["debt_to_income"]["score"] / 100)
            st.caption(f"DTI Ratio: {bd['debt_to_income']['dti_ratio']} | EMI: ₹{bd['debt_to_income']['emi_amount']:,}")

            st.markdown("**Emergency Fund**")
            st.progress(bd["emergency_fund"]["score"] / 100)
            st.caption(f"Savings: ₹{bd['emergency_fund']['savings_balance']:,} | {bd['emergency_fund']['months_covered']} months covered")

            st.markdown("**Spending Anomalies**")
            st.progress(bd["spending_anomalies"]["score"] / 100)
            st.caption(f"Anomaly rate: {bd['spending_anomalies']['anomaly_rate_pct']}%")

            st.markdown("**Investment Habit**")
            st.progress(bd["investment_habit"]["score"] / 100)
            st.caption("Has investments ✅" if bd["investment_habit"]["has_investments"] else "No investments ❌")

    if stress:
        st.markdown("---")
        st.subheader("Financial Stress Indicator")
        color = {"Low": "green", "Medium": "orange", "High": "red"}[stress["stress_level"]]
        st.markdown(f"### :{color}[{stress['stress_level']} Stress]")
        st.caption(f"{stress['deficit_months']} deficit month(s) in last 3 months")
        if stress["last_3_months"]:
            df = pd.DataFrame(stress["last_3_months"])
            df["net"] = df["net"].apply(lambda x: f"₹{x:,.2f}")
            st.dataframe(df, use_container_width=True)


# ══════════════════════════════════════════════════════════
# PAGE: FORECAST
# ══════════════════════════════════════════════════════════
elif page == "📈 Forecast":
    st.title("📈 Spending Forecast")

    col1, col2 = st.columns(2)

    with col1:
        forecast = api_get(f"/api/forecast/next-month/{user_id}")
        if forecast and "forecast_next_month" in forecast:
            st.subheader("Next Month Prediction")
            st.metric("Forecasted Spending",
                      f"₹{forecast['forecast_next_month']:,}",
                      delta=f"Trend: {forecast['trend']}")
            st.caption(f"Historical avg: ₹{forecast['historical_avg']:,} | Based on {forecast['based_on_months']} months")

            if forecast["history"]:
                df  = pd.DataFrame(forecast["history"])
                fig = px.line(df, x="month", y="actual", title="Historical Spending",
                              markers=True, color_discrete_sequence=["#3498db"])
                fig.add_hline(y=forecast["forecast_next_month"], line_dash="dash",
                              line_color="red", annotation_text="Forecast")
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Not enough transaction data to forecast yet. Add at least 2 months of transactions.")

    with col2:
        stability = api_get(f"/api/forecast/income-stability/{user_id}")
        if stability and "stability_score" in stability:
            st.subheader("Income Stability")
            st.metric("Stability Score", f"{stability['stability_score']}/100",
                      delta=stability["label"])
            st.caption(f"Avg monthly income: ₹{stability['avg_monthly_income']:,}")
        else:
            st.info("Add income transactions to see stability score.")

        cat_forecast = api_get(f"/api/forecast/category/{user_id}")
        if cat_forecast and cat_forecast.get("categories"):
            st.subheader("Category Forecasts")
            df  = pd.DataFrame(cat_forecast["categories"])
            fig = px.bar(df, x="category", y="forecast",
                         title="Next Month by Category",
                         color="forecast", color_continuous_scale="Blues")
            fig.update_layout(xaxis_tickangle=-30)
            st.plotly_chart(fig, use_container_width=True)


# ══════════════════════════════════════════════════════════
# PAGE: ADD TRANSACTION
# ══════════════════════════════════════════════════════════
elif page == "➕ Add Transaction":
    st.title("➕ Add Transaction")

    # Show selected user
    profile = api_get(f"/api/users/{user_id}")
    if profile:
        st.info(f"Adding transaction for: **{profile['name']}** (User {user_id})")

    with st.form("add_txn_form"):
        col1, col2 = st.columns(2)

        with col1:
            amount   = st.number_input("Amount (₹)", min_value=1.0, step=10.0)
            txn_type = st.selectbox("Type", ["expense", "income"])
            category = st.selectbox("Category", [
                "Food & Dining", "Groceries", "Transportation", "Shopping",
                "Entertainment", "Healthcare", "Travel", "Bills & Utilities",
                "Investment", "Salary", "Bonus", "Loan EMI", "Other"
            ])

        with col2:
            merchant = st.text_input("Merchant / Description", placeholder="e.g. Swiggy")
            txn_date = st.date_input("Date", value=date.today())

        submitted = st.form_submit_button("Add Transaction", type="primary")

        if submitted:
            if not merchant:
                st.error("Please enter a merchant name.")
            else:
                payload = {
                    "user_id":  user_id,
                    "amount":   amount,
                    "category": category,
                    "type":     txn_type,
                    "merchant": merchant,
                    "date":     str(txn_date),
                }
                try:
                    r = requests.post(f"{API}/api/users/transactions/add", json=payload)
                    if r.status_code == 200:
                        st.success(f"Transaction added successfully!")
                        st.cache_data.clear()
                    else:
                        st.error(f"Error: {r.json()}")
                except Exception as e:
                    st.error(f"Could not connect to backend: {e}")


# ══════════════════════════════════════════════════════════
# PAGE: MY TRANSACTIONS
# ══════════════════════════════════════════════════════════
elif page == "💳 My Transactions":
    st.title("💳 My Transactions")

    profile = api_get(f"/api/users/{user_id}")
    if profile:
        st.info(f"Showing transactions for: **{profile['name']}** (User {user_id})")

    data = api_get(f"/api/users/{user_id}/transactions")

    if data and data["transactions"]:
        st.metric("Total Transactions", data["total"])

        df = pd.DataFrame(data["transactions"])

        # Filters
        col1, col2 = st.columns(2)
        with col1:
            type_filter = st.selectbox("Filter by Type", ["All", "income", "expense"])
        with col2:
            cat_filter = st.selectbox("Filter by Category", ["All"] + sorted(df["category"].unique().tolist()))

        if type_filter != "All":
            df = df[df["type"] == type_filter]
        if cat_filter != "All":
            df = df[df["category"] == cat_filter]

        # Summary metrics
        total_income  = df[df["type"] == "income"]["amount"].sum()
        total_expense = df[df["type"] == "expense"]["amount"].sum()
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Income",   f"₹{total_income:,.2f}")
        col2.metric("Total Expenses", f"₹{total_expense:,.2f}")
        col3.metric("Net",            f"₹{total_income - total_expense:,.2f}")

        # Table
        display_df = df.copy()
        display_df["amount"] = display_df["amount"].apply(lambda x: f"₹{x:,.2f}")
        st.dataframe(display_df, use_container_width=True)

        # Delete transaction
        st.markdown("---")
        st.subheader("Delete a Transaction")
        txn_ids = df["transaction_id"].tolist()
        if txn_ids:
            selected_txn = st.selectbox("Select Transaction ID to delete", txn_ids)
            if st.button("Delete", type="primary"):
                try:
                    r = requests.delete(f"{API}/api/users/transactions/{selected_txn}")
                    if r.status_code == 200:
                        st.success("Transaction deleted!")
                        st.cache_data.clear()
                        st.rerun()
                    else:
                        st.error(f"Error: {r.json()}")
                except Exception as e:
                    st.error(f"Error: {e}")
    else:
        st.info("No transactions yet. Go to ➕ Add Transaction to get started!")


# ══════════════════════════════════════════════════════════
# PAGE: AI ADVISOR
# ══════════════════════════════════════════════════════════
elif page == "🤖 AI Advisor":
    st.title("🤖 AI Financial Advisor")
    st.caption("Powered by Groq — Llama 3.3 70B")

    profile = api_get(f"/api/users/{user_id}")
    if profile:
        st.info(f"Advising: **{profile['name']}** | Income: ₹{profile['monthly_income']:,}/month | {profile['city']}")

    if st.button("Generate My Financial Summary"):
        with st.spinner("Analysing your finances..."):
            summary = api_get(f"/api/advisor/summary/{user_id}")
            if summary and "summary" in summary:
                st.success(summary["summary"])
            elif summary:
                st.error(f"Advisor error: {summary}")

    st.markdown("---")
    st.subheader("Ask Me Anything")
    st.caption("Examples: Am I saving enough? How can I reduce my Food expenses? Should I invest more?")

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

    question = st.chat_input("Ask about your finances...")
    if question:
        st.session_state.chat_history.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.write(question)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    r = requests.post(f"{API}/api/advisor/ask",
                                      json={"user_id": user_id, "question": question})
                    if r.status_code == 200:
                        answer = r.json()["answer"]
                    elif r.status_code == 503:
                        answer = "Groq API key not set. Add GROQ_API_KEY to your .env file."
                    else:
                        answer = f"Error: {r.json()}"
                except Exception as e:
                    answer = f"Could not connect to backend: {e}"

                st.write(answer)
                st.session_state.chat_history.append({"role": "assistant", "content": answer})

    if st.session_state.chat_history:
        if st.button("Clear Chat"):
            st.session_state.chat_history = []
            st.rerun()