import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify

from functools import wraps
from werkzeug.security import check_password_hash
from dotenv import load_dotenv
from datetime import date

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

# DASHBOARD....
# Every car & task pair w/ its due date & status
def get_schedule_rows(conn):
    return conn.execute("""
        WITH latest AS (
            SELECT car_id, maint_task_id, MAX(work_order_performed_on) AS last_performed
            FROM WorkOrder
            GROUP BY car_id, maint_task_id
        ),
        schedule AS (
            SELECT c.car_id, c.car_number, f.fleet_name, mt.maint_task_title, l.last_performed, DATE(l.last_performed, '+' || mt.maint_task_interval_days || ' days') AS due_date
            FROM Car c
            JOIN Fleet f ON f.fleet_id = c.fleet_id
            JOIN FleetTask ft ON ft.fleet_id = c.fleet_id
            JOIN MaintTask mt ON mt.maint_task_id = ft.maint_task_id
            LEFT JOIN latest l ON l.car_id = c.car_id AND l.maint_task_id = mt.maint_task_id
        )
        SELECT *,
               CASE
                   WHEN last_performed IS NULL OR due_date < DATE('now') THEN 'late'
                   WHEN due_date <= DATE('now', '+7 days')               THEN 'soon'
                   ELSE 'ok'
               END AS status,
               CAST(JULIANDAY(due_date) - JULIANDAY('now') AS INTEGER) AS days_left
        FROM schedule
        ORDER BY due_date
    """).fetchall()

@app.route("/")
@login_required
def index():
    conn = get_db()
    schedule = get_schedule_rows(conn)

    # fleet health = % of each fleetss car+task pairs that are not overdue
    fleets = {}
    for r in schedule:
        f = fleets.setdefault(r["fleet_name"], {"total": 0, "ok": 0, "late": 0})
        f["total"] += 1
        if r["status"] == "late":
            f["late"] += 1
        else:
            f["ok"] += 1
    for f in fleets.values():
        f["pct"] = round(100 * f["ok"] / f["total"]) if f["total"] else 0

    stats = {
        "cars": conn.execute("SELECT COUNT(*) FROM Car").fetchone()[0],
        "fleets": len(fleets),
        "late": sum(1 for r in schedule if r["status"] == "late"),
        "soon": sum(1 for r in schedule if r["status"] == "soon"),
        "month": conn.execute(
            "SELECT COUNT(*) FROM WorkOrder "
            "WHERE work_order_performed_on >= DATE('now', 'start of month')").fetchone()[0],
    }

    due_soon = [r for r in schedule if r["status"] == "soon"][:5]

    recent = conn.execute("""
        SELECT wo.work_order_performed_on, c.car_id, c.car_number, f.fleet_name, mt.maint_task_title
        FROM WorkOrder wo
        JOIN Car c ON c.car_id = wo.car_id
        JOIN Fleet f ON f.fleet_id = c.fleet_id
        JOIN MaintTask mt ON mt.maint_task_id = wo.maint_task_id
        ORDER BY wo.work_order_performed_on DESC, wo.work_order_id DESC
        LIMIT 6
    """).fetchall()
    conn.close()

    return render_template("index.html", stats=stats, fleets=fleets,
                           due_soon=due_soon, recent=recent)

# overdue query
# due date is calculated not stored (last work order + interval)
def get_overdue_rows(conn):
    return conn.execute(
        """WITH latest AS ( 
            SELECT car_id, maint_task_id, MAX(work_order_performed_on) AS last_performed 
            FROM WorkOrder 
            GROUP BY car_id, maint_task_id 
        ), 
        schedule AS ( 
            SELECT c.car_id, c.car_number, f.fleet_name, mt.maint_task_id, mt.maint_task_title, mt.maint_task_interval_days, l.last_performed, DATE(l.last_performed, '+' || mt.maint_task_interval_days || ' days') AS due_date 
            FROM Car c 
            JOIN Fleet f ON f.fleet_id = c.fleet_id 
            JOIN FleetTask ft ON ft.fleet_id = c.fleet_id 
            JOIN MaintTask mt ON mt.maint_task_id = ft.maint_task_id 
            LEFT JOIN latest l ON l.car_id = c.car_id AND l.maint_task_id = mt.maint_task_id 
        ) 
        SELECT *, CAST(JULIANDAY('now') - JULIANDAY(due_date) AS INTEGER) AS days_overdue 
        FROM schedule 
        WHERE last_performed IS NULL OR due_date < DATE('now') 
        ORDER BY due_date IS NOT NULL, due_date """).fetchall()


@app.route("/overdue")
@login_required
def overdue():
    conn = get_db()
    rows = get_overdue_rows(conn)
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

@app.route("/cars/<int:car_id>/history")
@login_required
def car_history(car_id):
    conn = get_db()
    car = conn.execute(
        """
        SELECT c.car_id, c.car_number, f.fleet_name
        FROM Car c JOIN Fleet f ON f.fleet_id = c.fleet_id
        WHERE c.car_id = ?""", (car_id,)).fetchone()
    if car is None:
        conn.close()
        flash("Car not found")
        return redirect(url_for("cars"))

    orders = conn.execute(
        """
        SELECT wo.work_order_performed_on, mt.maint_task_title, u.user_username, wo.work_order_notes
        FROM WorkOrder wo
        JOIN MaintTask mt ON mt.maint_task_id = wo.maint_task_id
        JOIN User u       ON u.user_id = wo.user_id
        WHERE wo.car_id = ?
        ORDER BY wo.work_order_performed_on DESC, wo.work_order_id DESC""", (car_id,)).fetchall()
    conn.close()
    return render_template("car_history.html", car=car, orders=orders)

# maintenence tasks:
@app.route("/tasks")
@login_required
def tasks():
    conn = get_db()
    rows = conn.execute(
        """ 
        SELECT mt.maint_task_id, mt.maint_task_title, mt.maint_task_interval_days, GROUP_CONCAT(f.fleet_name, ', ') AS fleets
        FROM MaintTask mt
        LEFT JOIN FleetTask ft ON ft.maint_task_id = mt.maint_task_id
        LEFT JOIN Fleet f ON f.fleet_id = ft.fleet_id
        GROUP BY mt.maint_task_id
        ORDER BY mt.maint_task_title
        """).fetchall()
    conn.close()
    return render_template("tasks.html", tasks=rows)


@app.route("/tasks/add", methods=["GET", "POST"])
@login_required
def add_task():
    conn = get_db()
    fleets = conn.execute("SELECT fleet_id, fleet_name FROM Fleet ORDER BY fleet_name").fetchall()

    if request.method == "POST":
        title = request.form["title"].strip()
        interval = request.form["interval_days"]
        f_ids = request.form.getlist("fleet_ids")

        try:
            cur = conn.execute("INSERT INTO MaintTask (maint_task_title, maint_task_interval_days) VALUES (?, ?)", (title, interval))
            save_fleet_links(conn, cur.lastrowid, f_ids)
            conn.commit()
            conn.close()
            flash(f"Task added: {title}")
            return redirect(url_for("tasks"))
        except sqlite3.IntegrityError:
            conn.rollback()
            flash("Interval has to be a whole number & positive")
    conn.close()
    return render_template("task_form.html", fleets=fleets, task=None, selected=[])

def save_fleet_links(conn, task_id, fleet_ids):
    # replace tasks FT rows w/ the checked fleets
    conn.execute("DELETE FROM FleetTask WHERE maint_task_id = ?", (task_id,))
    for f_id in fleet_ids:
        conn.execute("INSERT INTO FleetTask (fleet_id, maint_task_id) VALUES (?, ?)", (f_id, task_id))

@app.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
@login_required
def edit_task(task_id):
    conn = get_db()
    task = conn.execute("SELECT * FROM MaintTask WHERE maint_task_id = ?", (task_id,)).fetchone()
    if task is None:
        conn.close()
        flash("Task not found")
        return redirect(url_for("tasks"))
    
    fleets = conn.execute("SELECT fleet_id, fleet_name FROM Fleet ORDER BY fleet_name").fetchall()
    selected = [r["fleet_id"] for r in conn.execute("SELECT fleet_id FROM FleetTask WHERE maint_task_id = ?", (task_id,))]

    if request.method == "POST":
        title = request.form["title"].strip() 
        interval = request.form["interval_days"] 
        f_ids = request.form.getlist("fleet_ids")

        try:
            conn.execute("UPDATE MaintTask SET maint_task_title = ?, maint_task_interval_days = ? WHERE maint_task_id = ?", (title, interval, task_id))
            save_fleet_links(conn, task_id, f_ids)
            conn.commit()
            conn.close()
            flash(f"Task updated: {title}")
            return redirect(url_for("tasks"))
        except sqlite3.IntegrityError:
            conn.rollback()
            flash("Interval has to be a whole number & positive")
    conn.close()
    return render_template("task_form.html", fleets=fleets, task=task, selected=selected)

@app.route("/tasks/<int:task_id>/delete", methods=["POST"]) 
@login_required 
def delete_task(task_id): 
    conn = get_db() 
    try: 
        conn.execute("DELETE FROM MaintTask WHERE maint_task_id = ?", (task_id,)) 
        conn.commit() 
        flash("Task deleted") 
    except sqlite3.IntegrityError: 
        flash("Can't delete a task that has work order") 
    conn.close() 
    return redirect(url_for("tasks"))

# Work orders:

# new work order
@app.route("/work-orders/new", methods=["GET", "POST"])
@login_required 
def new_work_order(): 
    conn = get_db() 
    cars = conn.execute(
        """ SELECT c.car_id, c.car_number, f.fleet_name 
        FROM Car c 
        JOIN Fleet f ON f.fleet_id = c.fleet_id 
        ORDER BY f.fleet_name, c.car_number """).fetchall()
    
    # car_id comes from the URL (?car_id=3) on GET.. or from form on POST 
    car_id = request.values.get("car_id", type=int) 
    task_id = request.values.get("task_id", type=int)

    # only the tasks that apply to chosen car's fleet ...
    tasks = [] 
    if car_id: 
        tasks = conn.execute(
            """ SELECT mt.maint_task_id, mt.maint_task_title 
            FROM Car c JOIN FleetTask ft ON ft.fleet_id = c.fleet_id 
            JOIN MaintTask mt ON mt.maint_task_id = ft.maint_task_id 
            WHERE c.car_id = ? 
            ORDER BY mt.maint_task_title """, (car_id,)).fetchall()
    
        if request.method == "POST": 
            performed_on = request.form["performed_on"] 
            notes = request.form["notes"].strip() or None 
            valid_task_ids = [t["maint_task_id"] for t in tasks] 
            
            if task_id not in valid_task_ids: 
                flash("That task does not apply to this car's fleet") 
            elif performed_on > date.today().isoformat(): 
                flash("Date can't be in the future") 
            else: 
                conn.execute(""" INSERT INTO WorkOrder (car_id, maint_task_id, user_id, work_order_performed_on, work_order_notes) VALUES (?, ?, ?, ?, ?) """, (car_id, task_id, session["user_id"], performed_on, notes)) 
                conn.commit() 
                conn.close() 
                flash("Work order logged") 
                return redirect(url_for("overdue"))
    conn.close() 
    return render_template("work_order_form.html", cars=cars, tasks=tasks, car_id=car_id, task_id=task_id, today=date.today().isoformat())

# REST API:
# returned as json instead of html...
# similar to login_required but returns a JSON 401 instead of redirecting to login 
def api_login_required(view): 
    @wraps(view) 
    def wrapped(*args, **kwargs): 
        if "user_id" not in session: 
            return jsonify({"error": "login required"}), 401 
        return view(*args, **kwargs)
    return wrapped 

# GET /api/cars: every car with its fleet 
@app.route("/api/cars") 
@api_login_required 
def api_cars(): 
    conn = get_db() 
    rows = conn.execute(
        """ SELECT c.car_id, c.car_number, f.fleet_name 
        FROM Car c JOIN Fleet f ON f.fleet_id = c.fleet_id 
        ORDER BY f.fleet_name, c.car_number """).fetchall() 
    conn.close() 
    # convert each row to a dict because sqlite3.Row cant be turned into JSON directly
    return jsonify([dict(r) for r in rows]) 

# GET /api/cars/<id>/history: one car's work orders, newest first 
@app.route("/api/cars/<int:car_id>/history") 
@api_login_required 
def api_car_history(car_id): 
    conn = get_db() 
    car = conn.execute("SELECT car_id FROM Car WHERE car_id = ?", (car_id,)).fetchone() 
    if car is None:
        conn.close() 
        return jsonify({"error": "car not found"}), 404
    rows = conn.execute(
        """ 
        SELECT wo.work_order_id, wo.work_order_performed_on, mt.maint_task_title, u.user_username, wo.work_order_notes 
        FROM WorkOrder wo 
        JOIN MaintTask mt ON mt.maint_task_id = wo.maint_task_id 
        JOIN User u ON u.user_id = wo.user_id 
        WHERE wo.car_id = ? 
        ORDER BY wo.work_order_performed_on DESC, wo.work_order_id DESC 
        """, (car_id,)).fetchall() 
    conn.close() 
    return jsonify([dict(r) for r in rows])

# GET /api/overdue: same list as the overdue page 
@app.route("/api/overdue")
@api_login_required 
def api_overdue(): 
    conn = get_db() 
    rows = get_overdue_rows(conn) 
    conn.close() 
    return jsonify([dict(r) for r in rows])

# POST /api/work-orders: log a work order with JSON 
# {"car_id": 9, "task_id": 1, "performed_on": "2026-12-02", "notes": "blah blah"} 
# performed_on & notes are optional, date defaults to today
@app.route("/api/work-orders", methods=["POST"]) 
@api_login_required 
def api_create_work_order(): 
    data = request.get_json(silent=True) or {}  
    car_id = data.get("car_id") 
    task_id = data.get("task_id") 
    performed_on = data.get("performed_on", date.today().isoformat()) 
    notes = data.get("notes")

    try: 
        if date.fromisoformat(performed_on) > date.today(): 
            return jsonify({"error": "date can't be in the future"}), 400 
    except (TypeError, ValueError): 
        return jsonify({"error": "performed_on must be YYYY-MM-DD"}), 400
    
    # check if the car exists AND if the task applies to its fleet
    conn = get_db() 
    valid = conn.execute(
        """ 
        SELECT 1 
        FROM Car c 
        JOIN FleetTask ft ON ft.fleet_id = c.fleet_id 
        WHERE c.car_id = ? AND ft.maint_task_id = ? 
        """, (car_id, task_id)).fetchone() 
    if valid is None: 
        conn.close() 
        return jsonify({"error": "car not found, or task doesn't apply to its fleet"}), 400 
    
    cur = conn.execute(
        """ 
        INSERT INTO WorkOrder (car_id, maint_task_id, user_id, work_order_performed_on, work_order_notes) 
        VALUES (?, ?, ?, ?, ?) 
        """, (car_id, task_id, session["user_id"], performed_on, notes)) 
    conn.commit() 
    new_id = cur.lastrowid 
    conn.close() 
    return jsonify({"work_order_id": new_id}), 201  

if __name__ == "__main__":
    app.run(debug=True, port=5001)