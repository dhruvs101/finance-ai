from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from database import get_db
from datetime import date
import uuid

router = APIRouter()


class UserCreate(BaseModel):
    name: str
    age: int
    city: str
    employment_type: str
    marital_status: str
    dependents: int
    monthly_income: float
    spending_personality: str


class TransactionIn(BaseModel):
    user_id: int
    amount: float
    category: str
    type: str
    merchant: str
    date: str
    note: str = ""


@router.get("/")
def list_users():
    with get_db() as conn:
        rows = conn.execute("""
            SELECT user_id, name, age, city, employment_type,
                   monthly_income, spending_personality
            FROM users ORDER BY user_id
        """).fetchall()
        return {"users": [dict(r) for r in rows]}


@router.get("/{user_id}")
def get_user(user_id: int):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found")
        return dict(row)


@router.post("/create")
def create_user(user: UserCreate):
    with get_db() as conn:
        # Get next user_id
        max_id = conn.execute("SELECT MAX(user_id) as m FROM users").fetchone()['m'] or 0
        new_id = max_id + 1

        conn.execute("""
            INSERT INTO users
                (user_id, name, age, city, employment_type, marital_status,
                 dependents, monthly_income, spending_personality, savings_balance)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            new_id, user.name, user.age, user.city,
            user.employment_type, user.marital_status,
            user.dependents, user.monthly_income,
            user.spending_personality,
            round(user.monthly_income * 2, 2)  # default 2 months savings
        ))
        conn.commit()

        return {
            "message":  "Profile created successfully!",
            "user_id":  new_id,
            "name":     user.name,
        }


@router.get("/{user_id}/transactions")
def get_user_transactions(user_id: int, limit: int = 50):
    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        rows = conn.execute("""
            SELECT transaction_id, date, amount, category, type, merchant, is_anomaly
            FROM transactions
            WHERE user_id = ?
            ORDER BY date DESC
            LIMIT ?
        """, (user_id, limit)).fetchall()

        return {
            "user_id":      user_id,
            "total":        len(rows),
            "transactions": [dict(r) for r in rows]
        }


@router.post("/transactions/add")
def add_transaction(txn: TransactionIn):
    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE user_id = ?", (txn.user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        if txn.type not in ("income", "expense"):
            raise HTTPException(status_code=400, detail="type must be 'income' or 'expense'")

        if txn.amount <= 0:
            raise HTTPException(status_code=400, detail="amount must be positive")

        txn_id = str(uuid.uuid4())
        conn.execute("""
            INSERT INTO transactions
                (transaction_id, user_id, date, amount, category, type, merchant, is_anomaly)
            VALUES (?, ?, ?, ?, ?, ?, ?, 0)
        """, (txn_id, txn.user_id, txn.date, txn.amount, txn.category, txn.type, txn.merchant))
        conn.commit()

        return {
            "message":        "Transaction added successfully",
            "transaction_id": txn_id,
            "user_id":        txn.user_id,
            "amount":         txn.amount,
            "category":       txn.category,
            "type":           txn.type,
            "date":           txn.date,
        }


@router.delete("/transactions/{transaction_id}")
def delete_transaction(transaction_id: str):
    with get_db() as conn:
        existing = conn.execute(
            "SELECT * FROM transactions WHERE transaction_id = ?", (transaction_id,)
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Transaction not found")

        conn.execute("DELETE FROM transactions WHERE transaction_id = ?", (transaction_id,))
        conn.commit()
        return {"message": "Transaction deleted", "transaction_id": transaction_id}