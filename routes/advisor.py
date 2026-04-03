from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from database import get_db
from dotenv import load_dotenv
import os
import httpx

load_dotenv()

router = APIRouter()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
print(f"GROQ KEY LOADED: {bool(GROQ_API_KEY)}")

GROQ_URL  = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "llama-3.3-70b-versatile"


class AdvisorRequest(BaseModel):
    user_id: int
    question: str


def build_user_context(user_id: int) -> str:
    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not user:
            return ""
        user = dict(user)

        avg_expense = conn.execute("""
            SELECT ROUND(AVG(monthly_total), 2) as avg FROM (
                SELECT SUM(amount) as monthly_total
                FROM transactions WHERE user_id = ? AND type = 'expense'
                GROUP BY strftime('%Y-%m', date)
            )
        """, (user_id,)).fetchone()['avg'] or 0

        top_cat = conn.execute("""
            SELECT category, ROUND(SUM(amount), 2) as total
            FROM transactions WHERE user_id = ? AND type = 'expense'
            GROUP BY category ORDER BY total DESC LIMIT 1
        """, (user_id,)).fetchone()

        loan = conn.execute(
            "SELECT emi_amount, loan_type FROM loans WHERE user_id = ?", (user_id,)
        ).fetchone()

        savings = conn.execute("""
            SELECT savings_balance FROM savings_balance
            WHERE user_id = ? ORDER BY month DESC LIMIT 1
        """, (user_id,)).fetchone()

        savings_bal = savings['savings_balance'] if savings else user.get('savings_balance', 0)

        context = f"""
User Profile:
- Age: {user['age']}, City: {user['city']}
- Employment: {user['employment_type']}, Marital Status: {user['marital_status']}
- Dependents: {user['dependents']}
- Monthly Income: Rs.{user['monthly_income']:,}
- Spending Personality: {user['spending_personality']}
- Avg Monthly Expenses: Rs.{avg_expense:,}
- Top Spending Category: {top_cat['category'] if top_cat else 'N/A'} (Rs.{top_cat['total'] if top_cat else 0:,})
- Active Loan: {f"{loan['loan_type']} with EMI Rs.{loan['emi_amount']:,}" if loan else 'None'}
- Current Savings Balance: Rs.{savings_bal:,}
"""
        return context.strip()


@router.post("/ask")
async def ask_advisor(req: AdvisorRequest):
    if not GROQ_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="GROQ_API_KEY not set. Get a free key at https://console.groq.com"
        )

    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (req.user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

    user_context = build_user_context(req.user_id)

    system_prompt = """You are a helpful, friendly Indian personal finance advisor.
You speak in simple, clear English. You give practical, actionable advice.
You understand Indian financial products: SIPs, PPF, FDs, UPI, EMIs, etc.
Always be encouraging and non-judgmental. Keep responses concise (under 200 words).
Base your advice strictly on the user's financial data provided."""

    user_prompt = f"""Here is the user's financial profile:

{user_context}

User's question: {req.question}

Give a helpful, personalized response based on their actual data."""

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            GROQ_URL,
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": GROQ_MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "max_tokens": 400,
                "temperature": 0.7,
            }
        )

    if response.status_code != 200:
        raise HTTPException(status_code=502, detail=f"Groq API error: {response.text}")

    answer = response.json()["choices"][0]["message"]["content"]
    return {
        "user_id": req.user_id,
        "question": req.question,
        "answer": answer,
        "model": GROQ_MODEL,
    }


@router.get("/summary/{user_id}")
async def financial_summary(user_id: int):
    if not GROQ_API_KEY:
        raise HTTPException(status_code=503, detail="GROQ_API_KEY not set.")

    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

    user_context = build_user_context(user_id)

    prompt = f"""Based on this user's financial data:

{user_context}

Write a short, friendly financial health summary (3-4 sentences).
Mention: overall financial health, one thing they are doing well, one area to improve.
Use simple language, no jargon."""

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            GROQ_URL,
            headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
            json={
                "model": GROQ_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 300,
                "temperature": 0.6,
            }
        )

    if response.status_code != 200:
        raise HTTPException(status_code=502, detail=f"Groq API error: {response.text}")

    summary = response.json()["choices"][0]["message"]["content"]
    return {"user_id": user_id, "summary": summary}