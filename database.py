import sqlite3

DATABASE_NAME = "eaic_database.db"


def get_connection():
    conn = sqlite3.connect(DATABASE_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_database():
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Departments
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS departments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            code TEXT NOT NULL UNIQUE,
            active INTEGER DEFAULT 1
        )
    """)

    # 2. Programs
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS programs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            code TEXT NOT NULL UNIQUE,
            active INTEGER DEFAULT 1
        )
    """)

    # 3. Students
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

    # 4. Exam candidates
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            student_id TEXT NOT NULL,
            phone TEXT,
            qualification TEXT,
            profession TEXT,
            department_id INTEGER NOT NULL,
            previous_institution TEXT,
            exam_session TEXT,
            payment_receipt_path TEXT,
            status TEXT DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (department_id) REFERENCES departments(id)
        )
    """)

    # 5. Exam question bank
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            department_id INTEGER NOT NULL,
            topic TEXT NOT NULL,
            question_text TEXT NOT NULL,
            option_a TEXT NOT NULL,
            option_b TEXT NOT NULL,
            option_c TEXT NOT NULL,
            option_d TEXT NOT NULL,
            correct_answer TEXT NOT NULL
                CHECK(correct_answer IN ('A', 'B', 'C', 'D')),
            explanation TEXT,
            source_reference TEXT,
            difficulty TEXT DEFAULT 'Medium',
            status TEXT DEFAULT 'Draft',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (department_id) REFERENCES departments(id)
        )
    """)

    # 6. Exam attempts
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS exam_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id INTEGER NOT NULL,
            department_id INTEGER NOT NULL,
            total_questions INTEGER DEFAULT 50,
            score INTEGER DEFAULT 0,
            percentage REAL DEFAULT 0,
            status TEXT DEFAULT 'In Progress',
            started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP,
            FOREIGN KEY (candidate_id) REFERENCES candidates(id),
            FOREIGN KEY (department_id) REFERENCES departments(id)
        )
    """)

    # 7. Answers submitted by candidates
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS exam_answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            attempt_id INTEGER NOT NULL,
            question_id INTEGER NOT NULL,
            selected_answer TEXT,
            is_correct INTEGER DEFAULT 0,
            FOREIGN KEY (attempt_id) REFERENCES exam_attempts(id),
            FOREIGN KEY (question_id) REFERENCES questions(id),
            UNIQUE(attempt_id, question_id)
        )
    """)

    # 8. Uploaded study materials
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS study_materials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            department_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            file_name TEXT NOT NULL,
            file_path TEXT,
            material_type TEXT DEFAULT 'PDF',
            uploaded_by TEXT,
            status TEXT DEFAULT 'Pending Review',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (department_id) REFERENCES departments(id)
        )
    """)

    # Default departments
    departments = [
        ("Medical Laboratory", "MED.LAB"),
        ("Management", "MGT"),
        ("BSc Nursing", "BSC.NUR"),
        ("Clinical Nursing", "CLIN.NUR"),
        ("Comprehensive Nursing", "COMP.NUR")
    ]

    cursor.executemany("""
        INSERT OR IGNORE INTO departments (name, code)
        VALUES (?, ?)
    """, departments)

    # Default programs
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
    
def import_questions(question_list):
    conn = get_connection()
    cursor = conn.cursor()

    department = cursor.execute("""
        SELECT id FROM departments
        WHERE code = 'COMP.NUR'
    """).fetchone()

    if not department:
        conn.close()
        raise ValueError("COMP.NUR department not found!")

    department_id = department["id"]
    added = 0
    skipped = 0

    for q in question_list:
        existing = cursor.execute("""
            SELECT id FROM questions
            WHERE department_id = ?
            AND topic = ?
            AND question_text = ?
        """, (
            department_id,
            q["topic"],
            q["question_text"]
        )).fetchone()

        if existing:
            skipped += 1
            continue

        cursor.execute("""
            INSERT INTO questions (
                department_id, topic, question_text,
                option_a, option_b, option_c, option_d,
                correct_answer, explanation,
                source_reference, difficulty, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            department_id,
            q["topic"],
            q["question_text"],
            q["option_a"],
            q["option_b"],
            q["option_c"],
            q["option_d"],
            q["correct_answer"],
            q["explanation"],
            q["source_reference"],
            "Intermediate–Advanced",
            "Approved"
        ))

        added += 1

    conn.commit()
    conn.close()

    return added, skipped

if __name__ == "__main__":
    initialize_database()
    print("EAIC Database initialized successfully!")
