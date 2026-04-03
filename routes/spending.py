from fastapi import APIRouter, HTTPException, Query
from database import get_db
from typing import Optional

router = APIRouter()


@router.get("/breakdown/{user_id}")
def category_breakdown(
    user_id: int,
    month: Optional[str] = Query(None, description="Format: YYYY-MM. Defaults to last 30 days.")
):
    """Category-wise spending breakdown for a user."""
    with get_db() as conn:
        # Check user exists
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        if month:
            rows = conn.execute("""
                SELECT category, 
                       COUNT(*) as txn_count,
                       ROUND(SUM(amount), 2) as total,
                       ROUND(AVG(amount), 2) as avg_amount
                FROM transactions
                WHERE user_id = ? 
                  AND type = 'expense'
                  AND strftime('%Y-%m', date) = ?
                GROUP BY category
                ORDER BY total DESC
            """, (user_id, month)).fetchall()
        else:
            rows = conn.execute("""
                SELECT category,
                       COUNT(*) as txn_count,
                       ROUND(SUM(amount), 2) as total,
                       ROUND(AVG(amount), 2) as avg_amount
                FROM transactions
                WHERE user_id = ?
                  AND type = 'expense'
                  AND date >= date('now', '-30 days')
                GROUP BY category
                ORDER BY total DESC
            """, (user_id,)).fetchall()

        total_spending = sum(r['total'] for r in rows)

        return {
            "user_id": user_id,
            "period": month or "last_30_days",
            "total_spending": round(total_spending, 2),
            "breakdown": [
                {
                    "category":    r["category"],
                    "total":       r["total"],
                    "txn_count":   r["txn_count"],
                    "avg_amount":  r["avg_amount"],
                    "percentage":  round((r["total"] / total_spending) * 100, 1) if total_spending else 0
                }
                for r in rows
            ]
        }


@router.get("/anomalies/{user_id}")
def get_anomalies(user_id: int):
    """Return flagged anomalous transactions for a user."""
    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        rows = conn.execute("""
            SELECT transaction_id, date, amount, category, merchant
            FROM transactions
            WHERE user_id = ? AND is_anomaly = 1
            ORDER BY date DESC
            LIMIT 50
        """, (user_id,)).fetchall()

        return {
            "user_id":       user_id,
            "anomaly_count": len(rows),
            "anomalies": [dict(r) for r in rows]
        }


@router.get("/patterns/{user_id}")
def spending_patterns(user_id: int):
    """Identify spending patterns — weekend vs weekday, top merchants, peak day."""
    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Weekend vs weekday
        patterns = conn.execute("""
            SELECT 
                CASE WHEN strftime('%w', date) IN ('0','6') THEN 'weekend' ELSE 'weekday' END as day_type,
                ROUND(AVG(amount), 2) as avg_spend,
                ROUND(SUM(amount), 2) as total_spend,
                COUNT(*) as txn_count
            FROM transactions
            WHERE user_id = ? AND type = 'expense'
            GROUP BY day_type
        """, (user_id,)).fetchall()

        # Top 5 merchants
        top_merchants = conn.execute("""
            SELECT merchant, COUNT(*) as visits, ROUND(SUM(amount), 2) as total_spent
            FROM transactions
            WHERE user_id = ? AND type = 'expense'
            GROUP BY merchant
            ORDER BY total_spent DESC
            LIMIT 5
        """, (user_id,)).fetchall()

        # Most active spending day of week
        peak_day = conn.execute("""
            SELECT strftime('%w', date) as dow,
                   COUNT(*) as txn_count,
                   ROUND(AVG(amount), 2) as avg_amount
            FROM transactions
            WHERE user_id = ? AND type = 'expense'
            GROUP BY dow
            ORDER BY txn_count DESC
            LIMIT 1
        """, (user_id,)).fetchone()

        day_names = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday']

        # Personality label
        personality = dict(user)['spending_personality']
        income      = dict(user)['monthly_income']
        avg_monthly = conn.execute("""
            SELECT ROUND(AVG(monthly_total), 2) as avg
            FROM (
                SELECT strftime('%Y-%m', date) as month, SUM(amount) as monthly_total
                FROM transactions
                WHERE user_id = ? AND type = 'expense'
                GROUP BY month
            )
        """, (user_id,)).fetchone()['avg'] or 0

        savings_rate = round(((income - avg_monthly) / income) * 100, 1) if income else 0

        return {
            "user_id":          user_id,
            "personality":      personality,
            "savings_rate_pct": savings_rate,
            "day_type_patterns": [dict(r) for r in patterns],
            "top_merchants":     [dict(r) for r in top_merchants],
            "peak_spending_day": day_names[int(peak_day['dow'])] if peak_day else None,
        }


@router.get("/cashflow/{user_id}")
def cashflow_summary(user_id: int):
    """Monthly income vs expense cashflow for the last 6 months."""
    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        rows = conn.execute("""
            SELECT 
                strftime('%Y-%m', date) as month,
                ROUND(SUM(CASE WHEN type='income'  THEN amount ELSE 0 END), 2) as income,
                ROUND(SUM(CASE WHEN type='expense' THEN amount ELSE 0 END), 2) as expenses
            FROM transactions
            WHERE user_id = ?
              AND date >= date('now', '-6 months')
            GROUP BY month
            ORDER BY month
        """, (user_id,)).fetchall()

        cashflow = []
        for r in rows:
            net = round(r['income'] - r['expenses'], 2)
            cashflow.append({
                "month":    r["month"],
                "income":   r["income"],
                "expenses": r["expenses"],
                "net":      net,
                "status":   "surplus" if net >= 0 else "deficit"
            })

        return {"user_id": user_id, "cashflow": cashflow}
