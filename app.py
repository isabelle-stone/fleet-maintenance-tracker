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

@app.route("/overdue")
@login_required
def overdue():
    conn = get_db()
    rows = conn.execute("""WITH latest AS (
        SELECT car_id, maint_task_id, 
        MAX(work_order_performed_on) AS last_performed 
        FROM WorkOrder
        GROUP BY car_id, maint_task_id
        ),
        schedule AS (
            SELECT c.car_id, c.car_number, f.fleet_name, mt.maint_task_title, mt.maint_task_interval_days, l.last_performed,
            DATE(l.last_performed, '+' || mt.maint_task_interval_days || ' days') AS due_date
            FROM Car c
            JOIN Fleet f ON f.fleet_id = c.fleet_id
            JOIN FleetTask ft ON ft.fleet_id = c.fleet_id
            JOIN MaintTask mt ON mt.maint_task_id = ft.maint_task_id
            LEFT JOIN latest l ON l.car_id = c.car_id AND l.maint_task_id = mt.maint_task_id
        )
        SELECT *, CAST(JULIANDAY('now') - JULIANDAY(due_date) AS INTEGER) AS days_overdue
        FROM schedule
        WHERE last_performed IS NULL OR due_date < DATE('now')
        ORDER BY due_date IS NOT NULL, due_date""").fetchall()
    conn.close()
    return render_template("overdue.html", rows=rows)


@app.route("/cars")
@login_required
def cars():
    conn = get_db()
    rows = conn.execute("""
        SELECT c.car_id, c.car_number, f.fleet_name
        FROM Car c
        JOIN Fleet f ON f.fleet_id = c.fleet_id
        ORDER BY f.fleet_name, c.car_number""").fetchall()
    conn.close()
    return render_template("cars.html", cars=rows)

@app.route("/cars/add", methods=["GET", "POST"])
@login_required
def add_car():
    conn = get_db()
    fleets = conn.execute("SELECT fleet_id, fleet_name FROM Fleet ORDER BY fleet_name").fetchall()

    if request.method == "POST":
        car_number = request.form["car_number"].strip()
        fleet_id = request.form["fleet_id"]
        try:
            conn.execute("INSERT INTO Car (car_number, fleet_id) VALUES (?, ?)", (car_number, fleet_id))
            conn.commit()
            conn.close()
            flash(f"Car {car_number} added")
            return redirect(url_for("cars"))
        except sqlite3.IntegrityError:
            flash(f"Car {car_number} already exists")

    conn.close()
    return render_template("car_form.html", fleets=fleets, car=None)

@app.route("/cars/<int:car_id>/edit", methods=["GET", "POST"])
@login_required
def edit_car(car_id):
    conn = get_db()
    car = conn.execute("SELECT * FROM Car WHERE car_id = ?", (car_id,)).fetchone()
    if car is None:
        conn.close()
        flash("Car not found")
        return redirect(url_for("cars"))

    fleets = conn.execute("SELECT fleet_id, fleet_name FROM Fleet ORDER BY fleet_name").fetchall()

    if request.method == "POST":
        car_number = request.form["car_number"].strip()
        fleet_id = request.form["fleet_id"]
        try:
            conn.execute("UPDATE Car SET car_number = ?, fleet_id = ? WHERE car_id = ?", (car_number, fleet_id, car_id))
            conn.commit()
            conn.close()
            flash(f"Car {car_number} updated")
            return redirect(url_for("cars"))
        except sqlite3.IntegrityError:
            flash(f"Car {car_number} already exists")

    conn.close()
    return render_template("car_form.html", fleets=fleets, car=car)

@app.route("/cars/<int:car_id>/delete", methods=["POST"])
@login_required
def delete_car(car_id):
    conn = get_db()
    try:
        conn.execute("DELETE FROM Car WHERE car_id = ?", (car_id,))
        conn.commit()
        flash("Car deleted")
    except sqlite3.IntegrityError:
        flash("Can't delete a car that has work orders")
    conn.close()
    return redirect(url_for("cars"))

# maintenence tasks:
@app.route("/tasks")
@login_required
def tasks():
    conn = get_db()
    rows = conn.execute(
        """ 
        SELECT mt.

        """).fetchall()
    conn.close()
    return render_template("tasks.html", tasks=rows)


if __name__ == "__main__":
    app.run(debug=True, port=5001)