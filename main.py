from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import sqlite3
from datetime import datetime, timedelta

app = FastAPI()

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# DB
conn = sqlite3.connect("ekox.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    balance INTEGER DEFAULT 0,
    clicks INTEGER DEFAULT 0,
    last_reset TEXT,
    ref_by TEXT
)
""")
conn.commit()

HOURLY_LIMIT = 1000

class Click(BaseModel):
    user_id: str

class Start(BaseModel):
    user_id: str
    ref: str | None = None


@app.post("/start")
def start(data: Start):
    cursor.execute("SELECT user_id FROM users WHERE user_id=?", (data.user_id,))
    if not cursor.fetchone():
        cursor.execute(
            "INSERT INTO users (user_id, last_reset, ref_by) VALUES (?, ?, ?)",
            (data.user_id, datetime.utcnow().isoformat(), data.ref)
        )
        # referal bonus
        if data.ref:
            cursor.execute("UPDATE users SET balance = balance + 50 WHERE user_id=?", (data.ref,))
            cursor.execute("UPDATE users SET balance = balance + 50 WHERE user_id=?", (data.user_id,))
        conn.commit()
    return {"ok": True}


@app.post("/click")
def click(data: Click):
    cursor.execute("SELECT balance, clicks, last_reset FROM users WHERE user_id=?", (data.user_id,))
    row = cursor.fetchone()
    if not row:
        return {"error": "user not found"}

    balance, clicks, last_reset = row
    last_reset = datetime.fromisoformat(last_reset)

    if datetime.utcnow() - last_reset >= timedelta(hours=1):
        clicks = 0
        last_reset = datetime.utcnow()

    if clicks >= HOURLY_LIMIT:
        return {"limit": True, "balance": balance}

    clicks += 1
    balance += 1

    cursor.execute("""
        UPDATE users SET balance=?, clicks=?, last_reset=?
        WHERE user_id=?
    """, (balance, clicks, last_reset.isoformat(), data.user_id))
    conn.commit()

    return {"balance": balance, "clicks": clicks}


@app.get("/balance/{user_id}")
def balance(user_id: str):
    cursor.execute("SELECT balance FROM users WHERE user_id=?", (user_id,))
    row = cursor.fetchone()
    return {"balance": row[0] if row else 0}
