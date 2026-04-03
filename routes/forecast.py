from fastapi import APIRouter, HTTPException
from database import get_db
import statistics

router = APIRouter()


def simple_forecast(monthly_values: list[float]) -> float:
    """
    Weighted moving average forecast.
    More recent months get higher weight.
    """
    if not monthly_values:
        return 0.0
    n = len(monthly_values)
    weights = list(range(1, n + 1))  # [1, 2, 3, ...]
    weighted_sum = sum(v * w for v, w in zip(monthly_values, weights))
    return round(weighted_sum / sum(weights), 2)


@router.get("/next-month/{user_id}")
def forecast_next_month(user_id: int):
    """Predict next month's total spending using weighted moving average."""
    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        rows = conn.execute("""
            SELECT strftime('%Y-%m', date) as month,
                   ROUND(SUM(amount), 2) as total
            FROM transactions
            WHERE user_id = ? AND type = 'expense'
            GROUP BY month
            ORDER BY month
        """, (user_id,)).fetchall()

        if len(rows) < 2:
            raise HTTPException(status_code=400, detail="Not enough data to forecast")

        monthly_totals = [r['total'] for r in rows]
        months         = [r['month'] for r in rows]

        forecast = simple_forecast(monthly_totals)
        avg      = round(statistics.mean(monthly_totals), 2)
        trend    = "increasing" if monthly_totals[-1] > monthly_totals[-2] else "decreasing"

        return {
            "user_id":               user_id,
            "forecast_next_month":   forecast,
            "historical_avg":        avg,
            "trend":                 trend,
            "confidence":            "medium",  # simple model — be honest about it
            "based_on_months":       len(rows),
            "history": [
                {"month": m, "actual": t}
                for m, t in zip(months, monthly_totals)
            ]
        }


@router.get("/category/{user_id}")
def forecast_by_category(user_id: int):
    """Forecast next month's spending per category."""
    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        categories = conn.execute("""
            SELECT DISTINCT category FROM transactions
            WHERE user_id = ? AND type = 'expense'
        """, (user_id,)).fetchall()

        result = []
        for cat_row in categories:
            cat = cat_row['category']
            rows = conn.execute("""
                SELECT strftime('%Y-%m', date) as month,
                       ROUND(SUM(amount), 2) as total
                FROM transactions
                WHERE user_id = ? AND type = 'expense' AND category = ?
                GROUP BY month
                ORDER BY month
            """, (user_id, cat)).fetchall()

            if len(rows) < 2:
                continue

            monthly_totals = [r['total'] for r in rows]
            result.append({
                "category":       cat,
                "forecast":       simple_forecast(monthly_totals),
                "last_month_actual": monthly_totals[-1],
            })

        result.sort(key=lambda x: x['forecast'], reverse=True)

        return {
            "user_id":    user_id,
            "categories": result
        }


@router.get("/income-stability/{user_id}")
def income_stability(user_id: int):
    """Score income consistency (0-100). Salaried = high, variable = lower."""
    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        rows = conn.execute("""
            SELECT strftime('%Y-%m', date) as month,
                   ROUND(SUM(amount), 2) as total_income
            FROM transactions
            WHERE user_id = ? AND type = 'income'
            GROUP BY month
            ORDER BY month
        """, (user_id,)).fetchall()

        if len(rows) < 2:
            raise HTTPException(status_code=400, detail="Not enough income data")

        incomes = [r['total_income'] for r in rows]
        avg_income = statistics.mean(incomes)
        std_income = statistics.stdev(incomes) if len(incomes) > 1 else 0

        # Coefficient of variation — lower = more stable
        cv = std_income / avg_income if avg_income else 1
        stability_score = max(0, min(100, round((1 - cv) * 100)))

        return {
            "user_id":         user_id,
            "stability_score": stability_score,
            "label": (
                "Very Stable"     if stability_score >= 80 else
                "Stable"          if stability_score >= 60 else
                "Moderately Stable" if stability_score >= 40 else
                "Unstable"
            ),
            "avg_monthly_income": round(avg_income, 2),
            "income_std_dev":     round(std_income, 2),
        }
