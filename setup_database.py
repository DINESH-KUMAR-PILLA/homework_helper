"""
setup_database.py
─────────────────
Creates the clinic SQLite database and populates it with realistic dummy data.

Usage:
    python setup_database.py

Output:
    clinic.db  (or the path set in DATABASE_PATH env-var)
    Printed summary: "✅ Created X patients, Y doctors, ..."
"""

from __future__ import annotations

import os
import random
import sqlite3
from datetime import date, datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

# ── Configuration ─────────────────────────────────────────────────────────────
DATABASE_PATH: str = os.getenv("DATABASE_PATH", "clinic.db")
random.seed(42)  # reproducible data

# ── Name & Location Pools ──────────────────────────────────────────────────────
FIRST_NAMES_M = [
    "Aarav", "Vivaan", "Aditya", "Arjun", "Rohan", "Rahul", "Karan", "Dev",
    "Nikhil", "Siddharth", "Vikram", "Ankit", "Suresh", "Manish", "Deepak",
    "Amit", "Rajesh", "Pradeep", "Sandeep", "Harish", "Gaurav", "Ravi",
    "Vishal", "Pankaj", "Akash", "Mohit", "Ritesh", "Ajay", "Vijay", "Dinesh",
]
FIRST_NAMES_F = [
    "Aanya", "Diya", "Priya", "Isha", "Riya", "Sneha", "Pooja", "Divya",
    "Neha", "Kavya", "Ananya", "Sanya", "Meera", "Nisha", "Swati", "Rekha",
    "Sunita", "Kavita", "Preeti", "Aarti", "Shilpa", "Deepa", "Geeta",
    "Radha", "Seema", "Usha", "Vandana", "Ankita", "Pallavi", "Shreya",
]
LAST_NAMES = [
    "Sharma", "Verma", "Singh", "Kumar", "Gupta", "Patel", "Mehta", "Joshi",
    "Nair", "Iyer", "Reddy", "Rao", "Shah", "Malhotra", "Bose", "Chopra",
    "Kapoor", "Mishra", "Tiwari", "Pandey", "Yadav", "Chauhan", "Srivastava",
    "Dubey", "Agarwal", "Bhatt", "Pillai", "Menon", "Desai", "Saxena",
]
CITIES = [
    "Mumbai", "Delhi", "Bangalore", "Chennai", "Pune",
    "Hyderabad", "Kolkata", "Jaipur",
]
# City distribution weights — Mumbai & Delhi busier
CITY_WEIGHTS = [22, 20, 18, 12, 10, 8, 6, 4]

DOCTOR_DATA = [
    # (name, specialization, department)
    ("Dr. Anjali Mehta",    "Dermatology",  "Skin & Hair"),
    ("Dr. Suresh Nair",     "Dermatology",  "Skin & Hair"),
    ("Dr. Priya Sharma",    "Dermatology",  "Skin & Hair"),
    ("Dr. Rajesh Kapoor",   "Cardiology",   "Heart Care"),
    ("Dr. Meena Iyer",      "Cardiology",   "Heart Care"),
    ("Dr. Arjun Reddy",     "Cardiology",   "Heart Care"),
    ("Dr. Kavita Singh",    "Orthopedics",  "Bone & Joint"),
    ("Dr. Vikram Joshi",    "Orthopedics",  "Bone & Joint"),
    ("Dr. Deepak Rao",      "Orthopedics",  "Bone & Joint"),
    ("Dr. Sunita Gupta",    "General",      "General Medicine"),
    ("Dr. Amit Verma",      "General",      "General Medicine"),
    ("Dr. Nisha Patel",     "General",      "General Medicine"),
    ("Dr. Siddharth Bose",  "Pediatrics",   "Child Health"),
    ("Dr. Rekha Chopra",    "Pediatrics",   "Child Health"),
    ("Dr. Manish Dubey",    "Pediatrics",   "Child Health"),
]

# Treatment names by specialization
TREATMENTS: dict[str, list[tuple[str, float, float, int, int]]] = {
    # specialization: [(name, min_cost, max_cost, min_dur, max_dur)]
    "Dermatology": [
        ("Acne Treatment", 500, 2000, 20, 45),
        ("Laser Hair Removal", 1500, 5000, 30, 60),
        ("Chemical Peel", 800, 3000, 30, 45),
        ("Skin Biopsy", 1200, 2500, 15, 30),
        ("Vitiligo Treatment", 600, 2000, 20, 40),
    ],
    "Cardiology": [
        ("ECG", 300, 800, 15, 30),
        ("Echocardiogram", 1500, 4000, 45, 90),
        ("Stress Test", 2000, 5000, 60, 120),
        ("Holter Monitoring", 1000, 2500, 20, 40),
        ("Cardiac Consultation", 500, 1500, 30, 60),
    ],
    "Orthopedics": [
        ("X-Ray Analysis", 400, 1000, 15, 30),
        ("Physiotherapy Session", 500, 1500, 45, 60),
        ("Joint Injection", 1500, 4000, 20, 40),
        ("Bone Density Test", 800, 2000, 20, 30),
        ("Fracture Management", 2000, 5000, 60, 120),
    ],
    "General": [
        ("General Consultation", 200, 600, 15, 30),
        ("Blood Test Panel", 300, 800, 10, 20),
        ("Vaccination", 150, 500, 10, 20),
        ("Health Checkup", 800, 2000, 45, 90),
        ("Wound Dressing", 300, 800, 15, 30),
    ],
    "Pediatrics": [
        ("Child Wellness Visit", 300, 700, 20, 40),
        ("Growth Assessment", 400, 900, 20, 30),
        ("Immunisation", 200, 600, 10, 20),
        ("Developmental Screening", 600, 1500, 30, 60),
        ("Fever Management", 300, 700, 15, 30),
    ],
}

APPOINTMENT_NOTES = [
    "Patient reported improvement.",
    "Follow-up in 2 weeks.",
    "Prescribed medication adjusted.",
    "Lab results reviewed.",
    "Patient anxious; counselling provided.",
    "Referred to specialist.",
    "Diet plan discussed.",
    "Post-surgery review.",
    "Routine checkup; all normal.",
    "Symptoms recurring; further tests ordered.",
]


# ── Helpers ───────────────────────────────────────────────────────────────────

def rand_date_in_past(max_days: int = 365) -> date:
    """Return a random date within the past max_days days."""
    return date.today() - timedelta(days=random.randint(0, max_days))


def rand_datetime_in_past(max_days: int = 365) -> datetime:
    delta_days = random.randint(0, max_days)
    delta_hours = random.randint(8, 17)
    delta_minutes = random.choice([0, 15, 30, 45])
    return datetime.now() - timedelta(days=delta_days) + timedelta(
        hours=delta_hours - datetime.now().hour,
        minutes=delta_minutes - datetime.now().minute,
    )


def nullable(value: str, null_prob: float = 0.15) -> str | None:
    """Return value or None based on null_prob."""
    return None if random.random() < null_prob else value


def rand_phone() -> str:
    return f"+91 {random.randint(6,9)}{random.randint(100000000, 999999999)}"


def rand_email(first: str, last: str) -> str:
    domains = ["gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "rediffmail.com"]
    suffix = random.randint(1, 999)
    return f"{first.lower()}.{last.lower()}{suffix}@{random.choice(domains)}"


# ── Schema ────────────────────────────────────────────────────────────────────

DDL = """
CREATE TABLE IF NOT EXISTS patients (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name      TEXT    NOT NULL,
    last_name       TEXT    NOT NULL,
    email           TEXT,
    phone           TEXT,
    date_of_birth   DATE,
    gender          TEXT,
    city            TEXT,
    registered_date DATE
);

CREATE TABLE IF NOT EXISTS doctors (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL,
    specialization  TEXT,
    department      TEXT,
    phone           TEXT
);

CREATE TABLE IF NOT EXISTS appointments (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id       INTEGER,
    doctor_id        INTEGER,
    appointment_date DATETIME,
    status           TEXT,
    notes            TEXT,
    FOREIGN KEY (patient_id) REFERENCES patients(id),
    FOREIGN KEY (doctor_id)  REFERENCES doctors(id)
);

CREATE TABLE IF NOT EXISTS treatments (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id   INTEGER,
    treatment_name   TEXT,
    cost             REAL,
    duration_minutes INTEGER,
    FOREIGN KEY (appointment_id) REFERENCES appointments(id)
);

CREATE TABLE IF NOT EXISTS invoices (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id     INTEGER,
    invoice_date   DATE,
    total_amount   REAL,
    paid_amount    REAL,
    status         TEXT,
    FOREIGN KEY (patient_id) REFERENCES patients(id)
);
"""


# ── Seed functions ─────────────────────────────────────────────────────────────

def create_doctors(cursor: sqlite3.Cursor) -> list[dict]:
    rows = []
    for name, spec, dept in DOCTOR_DATA:
        phone = rand_phone()
        cursor.execute(
            "INSERT INTO doctors (name, specialization, department, phone) VALUES (?,?,?,?)",
            (name, spec, dept, phone),
        )
        rows.append({"id": cursor.lastrowid, "name": name, "specialization": spec})
    return rows


def create_patients(cursor: sqlite3.Cursor, count: int = 200) -> list[dict]:
    rows = []
    for _ in range(count):
        gender = random.choice(["M", "F"])
        first = random.choice(FIRST_NAMES_M if gender == "M" else FIRST_NAMES_F)
        last = random.choice(LAST_NAMES)
        dob = rand_date_in_past(365 * 60)  # up to 60 years ago
        city = random.choices(CITIES, weights=CITY_WEIGHTS, k=1)[0]
        email = nullable(rand_email(first, last), null_prob=0.15)
        phone = nullable(rand_phone(), null_prob=0.10)
        reg_date = rand_date_in_past(365)
        cursor.execute(
            """INSERT INTO patients
               (first_name, last_name, email, phone, date_of_birth, gender, city, registered_date)
               VALUES (?,?,?,?,?,?,?,?)""",
            (first, last, email, phone, dob.isoformat(), gender, city, reg_date.isoformat()),
        )
        rows.append({"id": cursor.lastrowid})
    return rows


def create_appointments(
    cursor: sqlite3.Cursor,
    patients: list[dict],
    doctors: list[dict],
    count: int = 500,
) -> list[dict]:
    """
    Create appointments with uneven distributions:
      • Top 3 doctors get ~40 % of appointments
      • Some patients are repeat visitors (Pareto-like)
    """
    # Doctor weights — top 3 get a bigger share
    doc_ids = [d["id"] for d in doctors]
    doc_weights = [10, 10, 10, 6, 6, 6, 5, 5, 5, 4, 4, 4, 3, 3, 3]  # top 3 heaviest

    # Patient weights — 20 % of patients get 60 % of appointments
    pat_ids = [p["id"] for p in patients]
    heavy_count = max(1, len(pat_ids) // 5)
    pat_weights = [5] * heavy_count + [1] * (len(pat_ids) - heavy_count)

    statuses = ["Scheduled", "Completed", "Cancelled", "No-Show"]
    status_weights = [15, 60, 15, 10]

    rows = []
    for _ in range(count):
        patient_id = random.choices(pat_ids, weights=pat_weights, k=1)[0]
        doctor_id = random.choices(doc_ids, weights=doc_weights, k=1)[0]
        appt_date = rand_datetime_in_past(365)
        status = random.choices(statuses, weights=status_weights, k=1)[0]
        notes = nullable(random.choice(APPOINTMENT_NOTES), null_prob=0.20)
        cursor.execute(
            """INSERT INTO appointments (patient_id, doctor_id, appointment_date, status, notes)
               VALUES (?,?,?,?,?)""",
            (patient_id, doctor_id, appt_date.strftime("%Y-%m-%d %H:%M:%S"), status, notes),
        )
        rows.append({"id": cursor.lastrowid, "patient_id": patient_id,
                     "doctor_id": doctor_id, "status": status})
    return rows


def create_treatments(
    cursor: sqlite3.Cursor,
    appointments: list[dict],
    doctors: list[dict],
    count: int = 350,
) -> int:
    """Create treatments only for Completed appointments."""
    completed = [a for a in appointments if a["status"] == "Completed"]
    if not completed:
        return 0

    # Build doctor → specialization lookup
    doc_spec = {d["id"]: d["specialization"] for d in doctors}

    created = 0
    # Sample 'count' Completed appointments (with replacement if needed)
    targets = random.choices(completed, k=count)
    for appt in targets:
        spec = doc_spec.get(appt["doctor_id"], "General")
        options = TREATMENTS.get(spec, TREATMENTS["General"])
        name, min_c, max_c, min_d, max_d = random.choice(options)
        cost = round(random.uniform(min_c, max_c), 2)
        duration = random.randint(min_d, max_d)
        cursor.execute(
            """INSERT INTO treatments (appointment_id, treatment_name, cost, duration_minutes)
               VALUES (?,?,?,?)""",
            (appt["id"], name, cost, duration),
        )
        created += 1
    return created


def create_invoices(
    cursor: sqlite3.Cursor,
    appointments: list[dict],
    count: int = 300,
) -> int:
    """
    Create invoices for patients who had Completed appointments.
    total_amount is randomly assigned; paid_amount depends on status.
    """
    # Patients with at least one completed appointment
    eligible_patient_ids = list({a["patient_id"] for a in appointments if a["status"] == "Completed"})
    if not eligible_patient_ids:
        return 0

    statuses = ["Paid", "Pending", "Overdue"]
    status_weights = [50, 30, 20]

    created = 0
    targets = random.choices(eligible_patient_ids, k=count)
    for patient_id in targets:
        total = round(random.uniform(200, 5000), 2)
        status = random.choices(statuses, weights=status_weights, k=1)[0]
        if status == "Paid":
            paid = total
        elif status == "Overdue":
            paid = 0.0
        else:  # Pending — partial payment
            paid = round(random.uniform(0, total * 0.8), 2)
        inv_date = rand_date_in_past(365)
        cursor.execute(
            """INSERT INTO invoices (patient_id, invoice_date, total_amount, paid_amount, status)
               VALUES (?,?,?,?,?)""",
            (patient_id, inv_date.isoformat(), total, paid, status),
        )
        created += 1
    return created


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    # Remove existing DB to start fresh
    if os.path.exists(DATABASE_PATH):
        os.remove(DATABASE_PATH)
        print(f"  Removed existing database: {DATABASE_PATH}")

    conn = sqlite3.connect(DATABASE_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    cursor = conn.cursor()

    # Create schema
    conn.executescript(DDL)
    conn.commit()
    print("  Schema created.")

    # Seed data
    print("  Inserting doctors …")
    doctors = create_doctors(cursor)
    conn.commit()

    print("  Inserting patients …")
    patients = create_patients(cursor, count=200)
    conn.commit()

    print("  Inserting appointments …")
    appointments = create_appointments(cursor, patients, doctors, count=500)
    conn.commit()

    print("  Inserting treatments …")
    treatment_count = create_treatments(cursor, appointments, doctors, count=350)
    conn.commit()

    print("  Inserting invoices …")
    invoice_count = create_invoices(cursor, appointments, count=300)
    conn.commit()

    conn.close()

    print(
        f"\n✅ Created {len(patients)} patients, {len(doctors)} doctors, "
        f"{len(appointments)} appointments, {treatment_count} treatments, "
        f"{invoice_count} invoices."
    )
    print(f"   Database saved to: {os.path.abspath(DATABASE_PATH)}")


if __name__ == "__main__":
    main()
