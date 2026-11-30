import os
import psycopg
from psycopg.rows import dict_row


def get_connection():
    """
    Connect to Supabase PostgreSQL using DATABASE_URL.
    DATABASE_URL must be configured in Render Environment.
    """

    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise RuntimeError(
            "DATABASE_URL is missing. "
            "Please configure it in Render Environment."
        )

    return psycopg.connect(
        database_url,
        row_factory=dict_row,
        sslmode="require"
    )


def initialize_database():
    """
    Initialize reference data.
    Existing Supabase tables are preserved.
    """

    departments = [
        ("Medical Laboratory", "MED.LAB"),
        ("Management", "MGT"),
        ("BSc Nursing", "BSC.NUR"),
        ("Clinical Nursing", "CLIN.NUR"),
        ("Comprehensive Nursing", "COMP.NUR"),
    ]

    programs = [
        ("Regular", "RE"),
        ("Weekend", "WE"),
        ("Evening", "EV"),
        ("Distance", "DIST"),
    ]

    with get_connection() as conn:
        with conn.cursor() as cursor:

            # Insert departments without duplicating existing records
            for name, code in departments:
                cursor.execute(
                    """
                    INSERT INTO departments (name, code, active)
                    VALUES (%s, %s, TRUE)
                    ON CONFLICT DO NOTHING
                    """,
                    (name, code)
                )

            # Insert academic programs
            for name, code in programs:
                cursor.execute(
                    """
                    INSERT INTO programs (name, code, active)
                    VALUES (%s, %s, TRUE)
                    ON CONFLICT DO NOTHING
                    """,
                    (name, code)
                )


def import_questions(question_list):
    """
    Import questions into the Comprehensive Nursing department.
    Duplicate questions are skipped.
    """

    added = 0
    skipped = 0

    with get_connection() as conn:
        with conn.cursor() as cursor:

            # Find Comprehensive Nursing department
            cursor.execute(
                """
                SELECT id
                FROM departments
                WHERE code = %s
                LIMIT 1
                """,
                ("COMP.NUR",)
            )

            department = cursor.fetchone()

            if not department:
                raise ValueError(
                    "Comprehensive Nursing department "
                    "was not found in Supabase."
                )

            department_id = department["id"]

            for question in question_list:

                # Check whether the question already exists
                cursor.execute(
                    """
                    SELECT id
                    FROM questions
                    WHERE department_id = %s
                    AND topic = %s
                    AND question_text = %s
                    LIMIT 1
                    """,
                    (
                        department_id,
                        question["topic"],
                        question["question_text"]
                    )
                )

                existing = cursor.fetchone()

                if existing:
                    skipped += 1
                    continue

                # Insert new question
                cursor.execute(
                    """
                    INSERT INTO questions (
                        department_id,
                        topic,
                        question_text,
                        option_a,
                        option_b,
                        option_c,
                        option_d,
                        correct_answer,
                        explanation,
                        source_reference,
                        difficulty,
                        status
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s
                    )
                    """,
                    (
                        department_id,
                        question["topic"],
                        question["question_text"],
                        question["option_a"],
                        question["option_b"],
                        question["option_c"],
                        question["option_d"],
                        question["correct_answer"],
                        question.get("explanation"),
                        question.get("source_reference"),
                        question.get("difficulty", "Intermediate"),
                        "Approved"
                    )
                )

                added += 1

    return added, skipped


if __name__ == "__main__":
    initialize_database()
    print("Supabase PostgreSQL connection initialized successfully.")
