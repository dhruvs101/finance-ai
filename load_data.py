import sqlite3
import pandas as pd
import os

DB_PATH = "financial.db"
CSV_FILES = {
    "users":           "users.csv",
    "transactions":    "transactions.csv",
    "loans":           "loans.csv",
    "investments":     "investments.csv",
    "savings_balance": "savings_balance.csv",
}

def load_csvs_to_sqlite():
    # Check all CSVs exist
    for table, filename in CSV_FILES.items():
        if not os.path.exists(filename):
            print(f"❌ Missing: {filename} — make sure you're in the right folder")
            return

    conn = sqlite3.connect(DB_PATH)

    for table, filename in CSV_FILES.items():
        print(f"Loading {filename} → table '{table}'...")
        df = pd.read_csv(filename)

        # Clean up date column for transactions
        if 'date' in df.columns:
            df['date'] = pd.to_datetime(df['date']).dt.strftime('%Y-%m-%d')

        df.to_sql(table, conn, if_exists='replace', index=False)
        print(f"   ✅ {len(df)} rows loaded")

    # Create useful indexes for fast queries
    cursor = conn.cursor()
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_txn_user ON transactions(user_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_txn_date ON transactions(date)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_txn_category ON transactions(category)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_loans_user ON loans(user_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_investments_user ON investments(user_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_savings_user ON savings_balance(user_id)")
    conn.commit()

    # Quick validation
    print("\n📊 Table Summary:")
    for table in CSV_FILES.keys():
        count = cursor.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"   {table:<20} {count:>7} rows")

    print(f"\n✅ Database ready: {DB_PATH}")
    conn.close()

if __name__ == "__main__":
    load_csvs_to_sqlite()