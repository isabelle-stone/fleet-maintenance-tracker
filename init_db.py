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
    conn.execute("PRAGMA foregein_keys = ON")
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

    
    
    


if __name__ == "__main__":
    main()