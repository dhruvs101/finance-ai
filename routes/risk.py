from fastapi import APIRouter, HTTPException
from database import get_db

router = APIRouter()


@router.get("/score/{user_id}")
def risk_score(user_id: int):
    """
    Composite financial risk score (0–100, higher = healthier).
    Factors: debt-to-income, savings adequacy, spending consistency, anomaly rate.
    """
    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        user = dict(user)
        income = user['monthly_income']

        # ── Debt-to-Income ────────────────────────────────────
        loan = conn.execute(
            "SELECT emi_amount FROM loans WHERE user_id = ?", (user_id,)
        ).fetchone()
        emi        = loan['emi_amount'] if loan else 0
        dti_ratio  = round(emi / income, 3) if income else 0
        # Score: DTI < 0.2 = 100, DTI > 0.5 = 0
        dti_score  = max(0, min(100, round((0.5 - dti_ratio) / 0.3 * 100)))

        # ── Emergency Fund Adequacy ───────────────────────────
        latest_savings = conn.execute("""
            SELECT savings_balance FROM savings_balance
            WHERE user_id = ?
            ORDER BY month DESC LIMIT 1
        """, (user_id,)).fetchone()
        savings_bal = latest_savings['savings_balance'] if latest_savings else user.get('savings_balance', 0)

        avg_monthly_expense = conn.execute("""
            SELECT AVG(monthly_total) as avg FROM (
                SELECT SUM(amount) as monthly_total
                FROM transactions
                WHERE user_id = ? AND type = 'expense'
                GROUP BY strftime('%Y-%m', date)
            )
        """, (user_id,)).fetchone()['avg'] or 1

        months_covered = savings_bal / avg_monthly_expense
        # Score: 6+ months = 100, 0 months = 0
        savings_score = max(0, min(100, round((months_covered / 6) * 100)))

        # ── Anomaly Rate ──────────────────────────────────────
        total_txns   = conn.execute("SELECT COUNT(*) as c FROM transactions WHERE user_id = ?", (user_id,)).fetchone()['c']
        anomaly_txns = conn.execute("SELECT COUNT(*) as c FROM transactions WHERE user_id = ? AND is_anomaly = 1", (user_id,)).fetchone()['c']
        anomaly_rate = anomaly_txns / total_txns if total_txns else 0
        # Score: 0% anomalies = 100, 10%+ = 0
        anomaly_score = max(0, min(100, round((1 - anomaly_rate / 0.1) * 100)))

        # ── Investment Habit ──────────────────────────────────
        has_investment = conn.execute("SELECT 1 FROM investments WHERE user_id = ?", (user_id,)).fetchone()
        investment_score = 100 if has_investment else 0

        # ── Composite Score (weighted) ────────────────────────
        composite = round(
            dti_score        * 0.30 +
            savings_score    * 0.30 +
            anomaly_score    * 0.20 +
            investment_score * 0.20
        )

        risk_label = (
            "Low Risk"    if composite >= 70 else
            "Medium Risk" if composite >= 40 else
            "High Risk"
        )

        return {
            "user_id":      user_id,
            "risk_score":   composite,
            "risk_label":   risk_label,
            "breakdown": {
                "debt_to_income": {
                    "dti_ratio": dti_ratio,
                    "emi_amount": emi,
                    "score": dti_score
                },
                "emergency_fund": {
                    "savings_balance":  round(savings_bal, 2),
                    "months_covered":   round(months_covered, 1),
                    "score":            savings_score
                },
                "spending_anomalies": {
                    "anomaly_rate_pct": round(anomaly_rate * 100, 2),
                    "score":            anomaly_score
                },
                "investment_habit": {
                    "has_investments": bool(has_investment),
                    "score":           investment_score
                }
            }
        }


@router.get("/stress/{user_id}")
def financial_stress(user_id: int):
    """Financial stress indicator based on recent cashflow trends."""
    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Last 3 months cashflow
        months = conn.execute("""
            SELECT 
                strftime('%Y-%m', date) as month,
                SUM(CASE WHEN type='income'  THEN amount ELSE 0 END) as income,
                SUM(CASE WHEN type='expense' THEN amount ELSE 0 END) as expenses
            FROM transactions
            WHERE user_id = ?
              AND date >= date('now', '-3 months')
            GROUP BY month
            ORDER BY month
        """, (user_id,)).fetchall()

        deficit_months = sum(1 for m in months if m['expenses'] > m['income'])
        stress_level = (
            "High"   if deficit_months >= 2 else
            "Medium" if deficit_months == 1 else
            "Low"
        )

        return {
            "user_id":        user_id,
            "stress_level":   stress_level,
            "deficit_months": deficit_months,
            "last_3_months":  [
                {
                    "month":    m["month"],
                    "net":      round(m["income"] - m["expenses"], 2),
                    "status":   "deficit" if m["expenses"] > m["income"] else "surplus"
                }
                for m in months
            ]
        }
