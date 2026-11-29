
import sqlite3

DATABASE_NAME = "eaic_database.db"


def get_connection():
    conn = sqlite3.connect(DATABASE_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database():
    conn = get_connection()
    cursor = conn.cursor()

    # Departments
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS departments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            code TEXT NOT NULL UNIQUE,
            active INTEGER DEFAULT 1
        )
    """)

    # Programs
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS programs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            code TEXT NOT NULL UNIQUE,
            active INTEGER DEFAULT 1
        )
    """)

    # Students
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            student_id TEXT UNIQUE,
            department_id INTEGER,
            program_id INTEGER,
            telegram_id INTEGER,
            academic_year_ec TEXT,
            status TEXT DEFAULT 'Pending Approval',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (department_id) REFERENCES departments(id),
            FOREIGN KEY (program_id) REFERENCES programs(id)
        )
    """)

    # Default EAIC Departments
    departments = [
        ("Medical Laboratory", "MED.LAB"),
        ("Management", "MGT"),
        ("BSc Nursing", "BSC.NUR"),
        ("Clinical Nursing", "CLIN.NUR")
    ]

    cursor.executemany("""
        INSERT OR IGNORE INTO departments (name, code)
        VALUES (?, ?)
    """, departments)

    # Default EAIC Programs
    programs = [
        ("Regular", "RE"),
        ("Weekend", "WE"),
        ("Evening", "EV"),
        ("Distance", "DIST")
    ]

    cursor.executemany("""
        INSERT OR IGNORE INTO programs (name, code)
        VALUES (?, ?)
    """, programs)

    conn.commit()
    conn.close()


if __name__ == "__main__":
    initialize_database()
    print("EAIC Database initialized successfully!")
