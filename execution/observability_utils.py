import sqlite3
import os
from datetime import datetime

DB_PATH = ".tmp/pipeline_logs.db"

def init_db():
    """Initialize the observability database."""
    os.makedirs(".tmp", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            step_name TEXT,
            status TEXT,
            input_count INTEGER,
            output_count INTEGER,
            api_calls INTEGER,
            details TEXT
        )
    ''')
    conn.commit()
    conn.close()

def log_step(step_name, status, input_count=0, output_count=0, api_calls=0, details=""):
    """Log a pipeline step's progress."""
    init_db() # Ensure DB exists
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO logs (timestamp, step_name, status, input_count, output_count, api_calls, details)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (datetime.now().strftime("%H:%M:%S"), step_name, status, input_count, output_count, api_calls, str(details)))
    conn.commit()
    conn.close()
