import sqlite3
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "complaints.db"
UPLOAD_DIR = BASE_DIR / "uploads"

# Ensure upload directory exists
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

def get_db():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
    finally:
        conn.close()

def get_db_connection():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    # Users Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('student', 'staff', 'admin')),
        department TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Categories Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS categories (
        category_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        description TEXT,
        icon TEXT
    )
    """)

    # Complaints Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS complaints (
        complaint_id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        assigned_to INTEGER,
        category_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        location TEXT NOT NULL,
        priority TEXT NOT NULL CHECK(priority IN ('Low', 'Medium', 'High', 'Urgent')),
        status TEXT NOT NULL CHECK(status IN ('Submitted', 'Under Review', 'Assigned', 'In Progress', 'Resolved', 'Closed')),
        image_url TEXT,
        resolution_notes TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (student_id) REFERENCES users (user_id) ON DELETE CASCADE,
        FOREIGN KEY (assigned_to) REFERENCES users (user_id) ON DELETE SET NULL,
        FOREIGN KEY (category_id) REFERENCES categories (category_id)
    )
    """)

    # Complaint Comments Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS complaint_comments (
        comment_id INTEGER PRIMARY KEY AUTOINCREMENT,
        complaint_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        comment_text TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (complaint_id) REFERENCES complaints (complaint_id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
    )
    """)

    conn.commit()
    seed_initial_data(conn)
    conn.close()

def seed_initial_data(conn):
    from backend.auth import get_password_hash

    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) as count FROM users")
    if cursor.fetchone()["count"] > 0:
        return

    # Seed Categories
    categories = [
        ("Hostel & Infrastructure", "Water supply, electricity, furniture, and room maintenance issues", "building"),
        ("IT & Network Services", "Wi-Fi connectivity, lab computer faults, ERP portal access", "wifi"),
        ("Academics & Classroom", "Projector glitches, timetable conflicts, teaching equipment", "book-open"),
        ("Sanitation & Hygiene", "Restroom cleanliness, waste disposal, cafeteria hygiene", "sparkles"),
        ("Security & Safety", "ID checks, gate security, parking, lost & found", "shield-check"),
        ("Library Services", "Book reservations, quiet zone disturbances, digital catalog access", "bookmark")
    ]
    cursor.executemany(
        "INSERT INTO categories (name, description, icon) VALUES (?, ?, ?)",
        categories
    )

    # Seed Users (Admin, Staff, Students)
    default_pass = get_password_hash("password123")
    users = [
        ("Campus Administrator", "admin@campus.edu", default_pass, "admin", "Administration"),
        ("Dr. Marcus Vance (Staff)", "dr.vance@campus.edu", default_pass, "staff", "IT & Network Services"),
        ("Eng. Sarah Jenkins (Staff)", "sarah.j@campus.edu", default_pass, "staff", "Hostel & Infrastructure"),
        ("Prof. Robert Shaw (Staff)", "robert.shaw@campus.edu", default_pass, "staff", "Academics & Classroom"),
        ("Alex Rivera (Student)", "alex.student@campus.edu", default_pass, "student", None),
        ("Elena Rostova (Student)", "elena.student@campus.edu", default_pass, "student", None)
    ]
    cursor.executemany(
        "INSERT INTO users (name, email, password_hash, role, department) VALUES (?, ?, ?, ?, ?)",
        users
    )

    # Seed Sample Complaints across various status workflow stages
    complaints = [
        (
            5, # Alex (Student)
            2, # Dr. Vance (Staff)
            2, # IT & Network Services
            "Wi-Fi Connectivity Dropping in Central Library 3rd Floor",
            "The 5GHz Wi-Fi access point in the eastern reading wing disconnects every 5-10 minutes, making research downloads fail.",
            "Central Library - 3rd Floor East Wing",
            "High",
            "In Progress",
            None,
            None,
            "2026-08-28 09:30:00"
        ),
        (
            5, # Alex (Student)
            3, # Sarah Jenkins (Staff)
            1, # Hostel & Infrastructure
            "Water Pressure Issue in Block B 2nd Floor Restroom",
            "Low water pressure observed in the morning peak hours (7 AM - 9 AM) in Block B hostel.",
            "Hostel Block B - Floor 2",
            "Medium",
            "Resolved",
            None,
            "Main pressure regulator valve in Block B utility room replaced. Pressure test nominal at 3.5 bar.",
            "2026-08-27 11:15:00"
        ),
        (
            6, # Elena (Student)
            None,
            3, # Academics & Classroom
            "Smart Projector HDMI Port Damaged in Hall 204",
            "The HDMI input 1 port is loose and shows flickering magenta display during morning lectures.",
            "Lecture Hall 204, Academic Block A",
            "Urgent",
            "Under Review",
            None,
            None,
            "2026-08-29 14:20:00"
        ),
        (
            6, # Elena (Student)
            None,
            4, # Sanitation & Hygiene
            "Cafeteria Drinking Water Filter Service Due",
            "Water dispenser on the north side of the main cafeteria is displaying a service warning light.",
            "Student Union Cafeteria, North Wall",
            "Low",
            "Submitted",
            None,
            None,
            "2026-08-30 08:45:00"
        ),
        (
            5, # Alex (Student)
            2, # Dr. Vance
            2, # IT & Network Services
            "Lab 4 Workstation #12 Power Supply Trip",
            "PC 12 does not boot up and trips the circuit breaker on the bench when switched on.",
            "Computer Science Building - Lab 4",
            "High",
            "Closed",
            None,
            "Replaced 650W PSU and re-tested bench circuit.",
            "2026-08-25 10:00:00"
        )
    ]

    for comp in complaints:
        cursor.execute("""
        INSERT INTO complaints 
        (student_id, assigned_to, category_id, title, description, location, priority, status, image_url, resolution_notes, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (comp[0], comp[1], comp[2], comp[3], comp[4], comp[5], comp[6], comp[7], comp[8], comp[9], comp[10], comp[10]))

    # Seed comments
    comments = [
        (1, 2, "Assigned to network diagnostics team. Router logs show buffer overrun. Inspecting AP-304 today at 3 PM."),
        (1, 5, "Thank you! I will be studying there in the afternoon to test stability."),
        (2, 3, "Plumbing team dispatched. Inspected supply pump."),
        (2, 3, "Replaced valve and verified water flow rate. Marked as resolved."),
        (5, 2, "Replacement PSU installed and workstation burn-in test passed.")
    ]
    cursor.executemany(
        "INSERT INTO complaint_comments (complaint_id, user_id, comment_text) VALUES (?, ?, ?)",
        comments
    )

    conn.commit()
