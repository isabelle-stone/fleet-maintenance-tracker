import os 
import random
import sqlite3

from datetime import date, timedelta
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "fleet.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")

FLEETS = ["M7", "M9", "C3"]

# (car_number, fleet_name)
CARS = [ ("7001", "M7"), ("7002", "M7"), ("7003", "M7"), ("7004", "M7"), ("9001", "M9"), ("9002", "M9"), ("9003", "M9"), ("3001", "C3"), ("3002", "C3") ]

# (task title, interval in days)
TASKS = [
    ("Brake Inspection", 92),
    ("HVAC Filter Change", 92),
    ("Door System Check", 92),
    ("Third Rail Shoe Inspection", 92),
    ("Coupler Inspection", 184),
    ("Truck & Wheel Inspection", 368)
]

FLEET_TASKS = {
    "M7": ["Brake Inspection", "HVAC Filter Change", "Door System Check", "Truck & Wheel Inspection", "Third Rail Shoe Inspection", "Coupler Inspection"],
    "M9": ["Brake Inspection", "HVAC Filter Change", "Door System Check", "Truck & Wheel Inspection", "Third Rail Shoe Inspection", "Coupler Inspection"],
    "C3": ["Brake Inspection", "HVAC Filter Change", "Door System Check", "Truck & Wheel Inspection", "Coupler Inspection"]
}

# overdue car...
NEVER_SERVICED = "3002"

def main():
    # open/create fleet.db
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    cur = conn.cursor()

    # run schema.sql
    with open(SCHEMA_PATH) as f:
        cur.executescript(f.read())
    
    # insert each fleet
    cur.executemany("INSERT INTO Fleet (fleet_name) VALUES (?)", [(name,) for name in FLEETS])

    # insert each car
    for number, fleet in CARS:
        cur.execute(
            "INSERT INTO Car (car_number, fleet_id) "
            "SELECT ?, fleet_id FROM Fleet WHERE fleet_name = ?",
            (number, fleet)
        )

    # insert maint tasks
    cur.executemany("INSERT INTO MaintTask (maint_task_title, maint_task_interval_days) VALUES (?, ?)", TASKS)

    # linking tasks to fleets (junction table)
    for fleet, titles in FLEET_TASKS.items():
        for title in titles:
            cur.execute(
                "INSERT INTO FleetTask (fleet_id, maint_task_id) "
                "SELECT f.fleet_id, t.maint_task_id FROM Fleet f, MaintTask t "
                "WHERE f.fleet_name = ? AND t.maint_task_title = ?",
                (fleet, title)
            )
    
    # demo login
    cur.execute("INSERT INTO User (user_username, user_password_hash) VALUES (?, ?)", ("demo", generate_password_hash("demo123")))
    user_id = cur.lastrowid

    pairs = cur.execute(
        "SELECT c.car_id, c.car_number, t.maint_task_id, t.maint_task_interval_days "
        "FROM Car c "
        "JOIN FleetTask ft ON ft.fleet_id = c.fleet_id "
        "JOIN MaintTask t ON t.maint_task_id = ft.maint_task_id"
    ).fetchall()

    random.seed(45)
    today = date.today()

    for car_id, car_number, task_id, interval in pairs:
        if car_number == NEVER_SERVICED:
            continue
        last = random.randint(0, int(interval * 1.25))
        for days_ago in (last + interval, last):
            performed = (today - timedelta(days=days_ago)).isoformat()
            cur.execute(
                "INSERT INTO WorkOrder (car_id, maint_task_id, user_id, "
                "work_order_performed_on, work_order_notes) VALUES (?, ?, ?, ?, ?)",
                (car_id, task_id, user_id, performed, "Routine inspection")
            )
    
    conn.commit()
    conn.close()
    print("fleet.db seeded")
    

if __name__ == "__main__":
    main()