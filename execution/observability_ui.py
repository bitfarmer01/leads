from flask import Flask, render_template, jsonify
import sqlite3
import pandas as pd
import os
import json

app = Flask(__name__)
DB_PATH = ".tmp/pipeline_logs.db"

def get_logs():
    if not os.path.exists(DB_PATH):
        return []
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM logs ORDER BY id DESC")
    logs = cursor.fetchall()
    conn.close()
    return logs

@app.route('/')
def index():
    logs = get_logs()
    
    # Calculate summary
    total_leads = 0
    total_api_calls = 0
    for log in logs:
        if log[2] == 'Scrape' and log[3] == 'Success':
            total_leads += log[5]
        total_api_calls += log[6]
    
    est_cost = (total_leads * 0.002) + (len([l for l in logs if l[2] == 'Scrape' and l[3] == 'Success']) * 0.02)
    
    return render_template('index.html', logs=logs, summary={
        'total_leads': total_leads,
        'total_api_calls': total_api_calls,
        'est_cost': f"${est_cost:.2f}"
    })

@app.route('/enriched-data')
def enriched_data():
    files = [f for f in os.listdir(".tmp") if f.endswith(".json") and "enriched" in f]
    if not files:
        return "No enriched data found."
    
    latest_file = sorted(files)[-1]
    with open(os.path.join(".tmp", latest_file), "r") as f:
        data = json.load(f)
    return jsonify(data[:20]) # Return first 20 for preview

if __name__ == "__main__":
    app.run(port=5000, debug=True)
