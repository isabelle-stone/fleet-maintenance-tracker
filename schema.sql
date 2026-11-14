PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS WorkOrder;
DROP TABLE IF EXISTS FleetTask;
DROP TABLE IF EXISTS Car;
DROP TABLE IF EXISTS MaintTask;
DROP TABLE IF EXISTS Fleet;
DROP TABLE IF EXISTS User;

CREATE TABLE Fleet (
    fleet_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    fleet_name  TEXT NOT NULL UNIQUE
);

CREATE TABLE Car (
    car_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    car_number  TEXT NOT NULL UNIQUE,
    fleet_id    INTEGER NOT NULL,
    FOREIGN KEY (fleet_id) REFERENCES Fleet(fleet_id)
);

CREATE TABLE MaintTask (
    maint_task_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    maint_task_title          TEXT NOT NULL,
    maint_task_interval_days  INTEGER NOT NULL CHECK (maint_task_interval_days > 0)
);

CREATE TABLE FleetTask (
    fleet_id       INTEGER NOT NULL,
    maint_task_id  INTEGER NOT NULL,
    PRIMARY KEY (fleet_id, maint_task_id),
    FOREIGN KEY (fleet_id) REFERENCES Fleet(fleet_id) ON DELETE CASCADE,
    FOREIGN KEY (maint_task_id) REFERENCES MaintTask(maint_task_id) ON DELETE CASCADE
);

CREATE TABLE User (
    user_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_username       TEXT NOT NULL UNIQUE,
    user_password_hash  TEXT NOT NULL
);

CREATE TABLE WorkOrder (
    work_order_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    car_id                  INTEGER NOT NULL,
    maint_task_id           INTEGER NOT NULL,
    user_id                 INTEGER NOT NULL,
    work_order_performed_on DATE NOT NULL,
    work_order_notes        TEXT,
    FOREIGN KEY (car_id) REFERENCES Car(car_id),
    FOREIGN KEY (maint_task_id) REFERENCES MaintTask(maint_task_id),
    FOREIGN KEY (user_id) REFERENCES User(user_id)
);