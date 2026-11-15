import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, session, flash

from functools import wraps
from werkzeug.security import check_password_hash
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]

DB_PATH = os.path.join(BASE_DIR, "fleet.db")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

# login necessities (definitely not how you spell that word, sorry friends!)
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if ("user_id") not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


@app.route("/login", methods=["GET", "POST"])

def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = get_db()
        user = conn.execute("SELECT * FROM User WHERE user_username = ?", (username,)).fetchone()
        conn.close()

        # check password vs hash
        if user and check_password_hash(user["user_password_hash"], password):
            session.clear()
            session["user_id"] = user["user_id"]
            session["username"] = user["user_username"]
            return redirect(url_for("index"))

        flash("Invalid username or password")

    return render_template("login.html")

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