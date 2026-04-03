from faker import Faker
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import random
import uuid

fake = Faker('en_IN')

# -------------------------
# CONFIG
# -------------------------
NUM_USERS = 100
DAYS = 365

# Spending Categories
categories = {
    'Food & Dining': {'avg': 500, 'std': 200, 'freq': 0.25},
    'Groceries':     {'avg': 2000, 'std': 500, 'freq': 0.10},
    'Transportation':{'avg': 300,  'std': 150, 'freq': 0.15},
    'Shopping':      {'avg': 1500, 'std': 800, 'freq': 0.12},
    'Entertainment': {'avg': 800,  'std': 400, 'freq': 0.08},
    'Healthcare':    {'avg': 2000, 'std': 1000,'freq': 0.05},
    'Travel':        {'avg': 8000, 'std': 4000,'freq': 0.02},
}

bill_categories = {
    'Electricity Bill': 2500,
    'Water Bill':        500,
    'Internet Bill':    1000,
    'Mobile Recharge':   700,
}

investment_types = ['SIP', 'Mutual Fund', 'PPF', 'Fixed Deposit']

# -------------------------
# INDIAN MERCHANT NAMES
# -------------------------
merchants = {
    'Food & Dining':    ['Swiggy', 'Zomato', "McDonald's", "Domino's", 'KFC', 'Burger King',
                         'Chaayos', 'Cafe Coffee Day', 'Haldirams', 'Bikanervala'],
    'Groceries':        ['BigBasket', 'DMart', 'Reliance Fresh', 'More Supermarket',
                         'Spencer\'s', 'Zepto', 'Blinkit', 'JioMart'],
    'Transportation':   ['Uber', 'Ola', 'Rapido', 'InDrive', 'Metro Card Recharge',
                         'IRCTC', 'RedBus', 'HP Petrol Pump', 'Indian Oil'],
    'Shopping':         ['Amazon India', 'Flipkart', 'Myntra', 'Meesho', 'Nykaa',
                         'Ajio', 'Shoppers Stop', 'Pantaloons', 'Croma', 'Reliance Digital'],
    'Entertainment':    ['Netflix', 'Amazon Prime', 'Hotstar', 'BookMyShow', 'SonyLIV',
                         'Zee5', 'JioSaavn', 'Spotify', 'PVR Cinemas', 'INOX'],
    'Healthcare':       ['Apollo Pharmacy', 'MedPlus', 'Practo', '1mg', 'PharmEasy',
                         'Manipal Hospital', 'Fortis Healthcare', 'Dr. Lal PathLabs'],
    'Travel':           ['MakeMyTrip', 'Goibibo', 'Yatra', 'Cleartrip', 'OYO Rooms',
                         'Treebo Hotels', 'IndiGo Airlines', 'Air India', 'IRCTC Travel'],
    'Bills & Utilities':['BESCOM', 'BSES', 'Tata Power', 'Jio', 'Airtel', 'BSNL',
                         'Vodafone Idea', 'Mahanagar Gas', 'MCGM Water'],
    'Investment':       ['Zerodha Coin', 'Groww', 'Paytm Money', 'HDFC MF', 'SBI MF',
                         'ICICI Prudential', 'Axis MF'],
}

def get_merchant(category):
    return random.choice(merchants.get(category, ['Unknown Merchant']))

# -------------------------
# GENERATE USERS
# -------------------------
def generate_users(num_users):
    users = []
    for user_id in range(1, num_users + 1):
        monthly_income = random.randint(30000, 150000)
        personality = random.choice(['saver', 'balanced', 'spender'])

        users.append({
            "user_id":            user_id,
            "name":               fake.name(),
            "age":                random.randint(22, 55),
            "city":               fake.city(),
            "employment_type":    random.choice(['Salaried', 'Self-Employed']),
            "marital_status":     random.choice(['Single', 'Married']),
            "dependents":         random.randint(0, 3),
            "monthly_income":     monthly_income,
            "spending_personality": personality,
            # Savings account: starting balance 1-6 months of income
            "savings_balance":    round(monthly_income * random.uniform(1, 6), 2),
        })

    return pd.DataFrame(users)

# -------------------------
# GENERATE FINANCIAL DATA
# -------------------------
def generate_financial_data(users_df, days):
    transactions = []
    loans        = []
    investments  = []
    savings_log  = []   # monthly snapshot of savings balance

    start_date = datetime.now() - timedelta(days=days)

    for _, user in users_df.iterrows():
        user_id        = user['user_id']
        monthly_income = user['monthly_income']
        personality    = user['spending_personality']
        budget_factor  = {'saver': 0.5, 'balanced': 0.7, 'spender': 0.9}[personality]

        # ── Loans ──────────────────────────────────────────────
        has_loan   = random.random() < 0.4
        emi_amount = 0

        if has_loan:
            loan_amount    = random.randint(100000, 1000000)
            interest_rate  = random.uniform(8, 15)
            tenure_months  = random.choice([24, 36, 60])
            emi_amount     = round(loan_amount / tenure_months, 2)

            loans.append({
                "loan_id":       str(uuid.uuid4()),
                "user_id":       user_id,
                "loan_amount":   loan_amount,
                "interest_rate": round(interest_rate, 2),
                "tenure_months": tenure_months,
                "emi_amount":    emi_amount,
                "loan_type":     random.choice(['Home Loan', 'Car Loan', 'Personal Loan']),
            })

        # ── Investments ────────────────────────────────────────
        has_sip    = random.random() < 0.6
        sip_amount = random.randint(1000, 10000) if has_sip else 0

        if has_sip:
            investments.append({
                "investment_id":  str(uuid.uuid4()),
                "user_id":        user_id,
                "investment_type": random.choice(investment_types),
                "monthly_amount": sip_amount,
                "risk_level":     random.choice(['Low', 'Medium', 'High']),
                "platform":       get_merchant('Investment'),
            })

        # ── FIX: Assign fixed bill days ONCE per user ──────────
        bill_days = {bill: random.choice([5, 10, 15, 20])
                     for bill in bill_categories}

        # ── Savings tracking ───────────────────────────────────
        savings_balance = user['savings_balance']

        # ── Daily loop ─────────────────────────────────────────
        for day in range(days):
            current_date = start_date + timedelta(days=day)

            # Salary on 1st
            if current_date.day == 1:
                transactions.append({
                    "transaction_id": str(uuid.uuid4()),
                    "user_id":   user_id,
                    "date":      current_date,
                    "amount":    monthly_income,
                    "category":  "Salary",
                    "type":      "income",
                    "merchant":  "Employer",
                    "is_anomaly": False,
                })
                savings_balance += monthly_income

                # Occasional bonus
                if random.random() < 0.1:
                    bonus = random.randint(5000, 50000)
                    transactions.append({
                        "transaction_id": str(uuid.uuid4()),
                        "user_id":   user_id,
                        "date":      current_date,
                        "amount":    bonus,
                        "category":  "Bonus",
                        "type":      "income",
                        "merchant":  "Employer",
                        "is_anomaly": False,
                    })
                    savings_balance += bonus

            # Recurring bills — FIXED day per bill per user
            for bill, avg_amt in bill_categories.items():
                if current_date.day == bill_days[bill]:
                    amt = round(abs(np.random.normal(avg_amt, 200)), 2)
                    transactions.append({
                        "transaction_id": str(uuid.uuid4()),
                        "user_id":   user_id,
                        "date":      current_date,
                        "amount":    amt,
                        "category":  "Bills & Utilities",
                        "type":      "expense",
                        "merchant":  get_merchant('Bills & Utilities'),
                        "is_anomaly": False,
                    })
                    savings_balance -= amt

            # EMI on 7th
            if has_loan and current_date.day == 7:
                transactions.append({
                    "transaction_id": str(uuid.uuid4()),
                    "user_id":   user_id,
                    "date":      current_date,
                    "amount":    emi_amount,
                    "category":  "Loan EMI",
                    "type":      "expense",
                    "merchant":  "Bank EMI",
                    "is_anomaly": False,
                })
                savings_balance -= emi_amount

            # SIP on 3rd
            if has_sip and current_date.day == 3:
                transactions.append({
                    "transaction_id": str(uuid.uuid4()),
                    "user_id":   user_id,
                    "date":      current_date,
                    "amount":    sip_amount,
                    "category":  "Investment",
                    "type":      "expense",
                    "merchant":  get_merchant('Investment'),
                    "is_anomaly": False,
                })
                savings_balance -= sip_amount

            # Regular daily spending
            daily_prob = 0.6 if current_date.weekday() >= 5 else 0.4
            if random.random() < daily_prob:
                category = random.choices(
                    list(categories.keys()),
                    weights=[c['freq'] for c in categories.values()]
                )[0]

                cat_info   = categories[category]
                amount     = abs(np.random.normal(cat_info['avg'], cat_info['std']))
                amount     = round(amount * budget_factor, 2)
                is_anomaly = random.random() < 0.05

                if is_anomaly:
                    amount = round(amount * random.uniform(3, 7), 2)

                transactions.append({
                    "transaction_id": str(uuid.uuid4()),
                    "user_id":   user_id,
                    "date":      current_date,
                    "amount":    amount,
                    "category":  category,
                    "type":      "expense",
                    "merchant":  get_merchant(category),
                    "is_anomaly": is_anomaly,
                })
                savings_balance -= amount

            # Monthly savings snapshot (last day of each month)
            next_day = current_date + timedelta(days=1)
            if next_day.month != current_date.month:
                savings_log.append({
                    "user_id":         user_id,
                    "month":           current_date.strftime('%Y-%m'),
                    "savings_balance": round(max(savings_balance, 0), 2),  # floor at 0
                })

    return (
        pd.DataFrame(transactions),
        pd.DataFrame(loans),
        pd.DataFrame(investments),
        pd.DataFrame(savings_log),
    )

# -------------------------
# RUN
# -------------------------
if __name__ == "__main__":
    print("Generating users...")
    users_df = generate_users(NUM_USERS)

    print("Generating financial data (this takes ~30s)...")
    transactions_df, loans_df, investments_df, savings_df = generate_financial_data(users_df, DAYS)

    users_df.to_csv("users.csv", index=False)
    transactions_df.to_csv("transactions.csv", index=False)
    loans_df.to_csv("loans.csv", index=False)
    investments_df.to_csv("investments.csv", index=False)
    savings_df.to_csv("savings_balance.csv", index=False)

    print("\n✅ Dataset Generated Successfully")
    print(f"   Users:        {len(users_df)}")
    print(f"   Transactions: {len(transactions_df)}")
    print(f"   Loans:        {len(loans_df)}")
    print(f"   Investments:  {len(investments_df)}")
    print(f"   Savings Logs: {len(savings_df)}")
    print(f"\nSample transaction breakdown:")
    print(transactions_df.groupby('category')['amount'].agg(['count', 'mean']).round(2))