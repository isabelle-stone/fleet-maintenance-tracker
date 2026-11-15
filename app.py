import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, session, flash

from functools import wraps
from werkzeug.security import check_password_hash
from dotenv import load_dotenv


app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "fleet.db")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/")
@login_required
def index():
    return render_template("index.html")

if __name__ == "__main__":
    app.run(debug=True, port=5001)