import os
import sqlite3
from flask import Flask, render_template

app = Flask(__name__)

# ik ur not gonna remeber to change this :P hiiiii
app.secret_key = "ilovebridge1234(changethislol)"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "fleet.db")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

@app.route("/")
def index():
    return render_template("index.html")

if __name__ == "__main__":
    app.run(debug=True, port=5001)