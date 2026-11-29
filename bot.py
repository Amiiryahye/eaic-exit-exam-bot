import os
import logging
import random

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)

from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters
)

from database import initialize_database, get_connection


logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

NAME, STUDENT_ID, DEPARTMENT = range(3)


# ---------------------------------
# START AND HELP
# ---------------------------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "Welcome to EAIC Exit Examination Test!\n\n"
        "Choose a command:\n\n"
        "/practice - Start practice examination\n"
        "/mockexam - Start mock examination\n"
        "/subjects - Browse departments\n"
        "/register - Student registration\n"
        "/results - View your latest result\n"
        "/profile - View your profile\n"
        "/help - Help and instructions"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "EAIC Exit Examination Test\n\n"
        "/practice - Practice questions\n"
        "/mockexam - Mock examination\n"
        "/subjects - Browse subjects\n"
        "/register - Student registration\n"
        "/results - View results\n"
        "/profile - Student profile\n"
        "/about - About EAIC"
    )


async def register_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "EAIC Student Registration\n\n"
        "Full registration will be available soon."
    )


# ---------------------------------
# DEPARTMENT LIST
# ---------------------------------

def get_exam_departments():
    conn = get_connection()

    rows = conn.execute("""
        SELECT id, name
        FROM departments
        WHERE active = 1
        AND name IN ('Management', 'Comprehensive Nursing')
        ORDER BY name
    """).fetchall()

    conn.close()
    return rows


async def subjects_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    departments = get_exam_departments()

    if not departments:
        await update.effective_message.reply_text(
            "No examination departments are available yet."
        )
        return

    message = "Available Examination Departments:\n\n"

    for department in departments:
        message += f"- {department['name']}\n"

    await update.effective_message.reply_text(message)


# ---------------------------------
# CANDIDATE REGISTRATION
# ---------------------------------

async def start_exam(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    context.user_data["exam_mode"] = update.effective_message.text
    context.user_data.pop("current_question_id", None)

    await update.effective_message.reply_text(
        "EAIC Exit Examination\n\n"
        "Please enter your Full Name:"
    )

    return NAME


async def get_full_name(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    full_name = update.message.text.strip()

    if len(full_name) < 3 or len(full_name) > 100:
        await update.message.reply_text(
            "Please enter a valid full name."
        )
        return NAME

    context.user_data["full_name"] = full_name

    await update.message.reply_text(
        "Please enter your Student ID:"
    )

    return STUDENT_ID


async def get_student_id(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    student_id = update.message.text.strip()

    if len(student_id) < 2 or len(student_id) > 50:
        await update.message.reply_text(
            "Please enter a valid Student ID."
        )
        return STUDENT_ID

    context.user_data["student_id"] = student_id

    departments = get_exam_departments()

    if not departments:
        await update.message.reply_text(
            "Departments are not available yet. Please contact EAIC."
        )
        return ConversationHandler.END

    keyboard = []

    for department in departments:
        keyboard.append([
            InlineKeyboardButton(
                department["name"],
                callback_data=f"dept:{department['id']}"
            )
        ])

    await update.message.reply_text(
        "Select your Examination Department:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

    return DEPARTMENT


# ---------------------------------
# CREATE EXAM
# ---------------------------------

async def select_department(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query
    await query.answer()

    department_id = int(query.data.split(":")[1])

    conn = get_connection()

    department = conn.execute("""
        SELECT id, name
        FROM departments
        WHERE id = ? AND active = 1
    """, (department_id,)).fetchone()

    if not department:
        conn.close()
        await query.message.reply_text(
            "Invalid department. Please start again."
        )
        return ConversationHandler.END

    # Save candidate for practice examination
    cursor = conn.execute("""
        INSERT INTO candidates (
            full_name,
            student_id,
            department_id,
            status
        )
        VALUES (?, ?, ?, 'Practice')
    """, (
        context.user_data["full_name"],
        context.user_data["student_id"],
        department_id
    ))

    candidate_id = cursor.lastrowid
    context.user_data["candidate_id"] = candidate_id
    context.user_data["department_id"] = department_id

    # Get 50 approved questions
    questions = conn.execute("""
        SELECT id
        FROM questions
        WHERE department_id = ?
        AND status = 'Approved'
        ORDER BY RANDOM()
        LIMIT 50
    """, (department_id,)).fetchall()

    if len(questions) < 50:
        conn.commit()
        conn.close()

        await query.message.reply_text(
            f"Your information has been received.\n\n"
            f"Department: {department['name']}\n"
            f"Approved questions available: {len(questions)}/50\n\n"
            "The examination is not ready yet. "
            "EAIC is preparing the question bank."
        )

        return ConversationHandler.END

    # Create examination attempt
    cursor = conn.execute("""
        INSERT INTO exam_attempts (
            candidate_id,
            department_id,
            total_questions,
            status
        )
        VALUES (?, ?, 50, 'In Progress')
    """, (candidate_id, department_id))

    attempt_id = cursor.lastrowid
    context.user_data["attempt_id"] = attempt_id

    # Save selected questions
    for question in questions:
        conn.execute("""
            INSERT INTO exam_answers (
                attempt_id,
                question_id
            )
            VALUES (?, ?)
        """, (attempt_id, question["id"]))

    conn.commit()
    conn.close()

    await query.message.reply_text(
        f"Your examination is starting!\n\n"
        f"Department: {department['name']}\n"
        "Total Questions: 50\n"
        "Question Type: Multiple Choice\n\n"
        "Select one answer for each question."
    )

    await show_next_question(query.message, context)

    return ConversationHandler.END


# ---------------------------------
# DISPLAY QUESTIONS
# ---------------------------------

async def show_next_question(message, context):
    attempt_id = context.user_data.get("attempt_id")

    if not attempt_id:
        await message.reply_text(
            "No active examination was found. Please start again."
        )
        return

    conn = get_connection()

    row = conn.execute("""
        SELECT
            q.id,
            q.question_text,
            q.option_a,
            q.option_b,
            q.option_c,
            q.option_d
        FROM exam_answers ea
        JOIN questions q ON q.id = ea.question_id
        WHERE ea.attempt_id = ?
        AND ea.selected_answer IS NULL
        ORDER BY ea.id
        LIMIT 1
    """, (attempt_id,)).fetchone()

    if not row:
        result = conn.execute("""
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(is_correct), 0) AS score
            FROM exam_answers
            WHERE attempt_id = ?
        """, (attempt_id,)).fetchone()

        total = result["total"]
        score = result["score"]
        percentage = (score / total * 100) if total else 0

        conn.execute("""
            UPDATE exam_attempts
            SET score = ?,
                percentage = ?,
                status = 'Completed',
                completed_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (score, percentage, attempt_id))

        conn.commit()
        conn.close()

        context.user_data["last_attempt_id"] = attempt_id

        await message.reply_text(
            "EXAMINATION COMPLETED!\n\n"
            f"Total Questions: {total}\n"
            f"Correct Answers: {score}\n"
            f"Incorrect Answers: {total - score}\n"
            f"Your Score: {score}/{total}\n"
            f"Percentage: {percentage:.1f}%\n\n"
            "Thank you for taking the EAIC Practice Examination."
        )
        return

    context.user_data["current_question_id"] = row["id"]

    answered_count = conn.execute("""
        SELECT COUNT(*) AS total
        FROM exam_answers
        WHERE attempt_id = ?
        AND selected_answer IS NOT NULL
    """, (attempt_id,)).fetchone()["total"]

    conn.close()

    question_number = answered_count + 1

    keyboard = [
        [
            InlineKeyboardButton(
                f"A. {row['option_a']}",
                callback_data="answer:A"
            )
        ],
        [
            InlineKeyboardButton(
                f"B. {row['option_b']}",
                callback_data="answer:B"
            )
        ],
        [
            InlineKeyboardButton(
                f"C. {row['option_c']}",
                callback_data="answer:C"
            )
        ],
        [
            InlineKeyboardButton(
                f"D. {row['option_d']}",
                callback_data="answer:D"
            )
        ]
    ]

    await message.reply_text(
        f"Question {question_number}/50\n\n"
        f"{row['question_text']}",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


# ---------------------------------
# CHECK ANSWERS
# ---------------------------------

async def handle_answer(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query
    await query.answer()

    attempt_id = context.user_data.get("attempt_id")
    question_id = context.user_data.get("current_question_id")

    if not attempt_id or not question_id:
        await query.message.reply_text(
            "No active question was found. Please start again."
        )
        return

    selected_answer = query.data.split(":")[1]

    conn = get_connection()

    question = conn.execute("""
        SELECT correct_answer
        FROM questions
        WHERE id = ?
    """, (question_id,)).fetchone()

    if not question:
        conn.close()
        return

    is_correct = int(
        selected_answer == question["correct_answer"]
    )

    cursor = conn.execute("""
        UPDATE exam_answers
        SET selected_answer = ?,
            is_correct = ?
        WHERE attempt_id = ?
        AND question_id = ?
        AND selected_answer IS NULL
    """, (
        selected_answer,
        is_correct,
        attempt_id,
        question_id
    ))

    conn.commit()
    conn.close()

    if cursor.rowcount == 0:
        await query.message.reply_text(
            "This question has already been answered."
        )
        return

    context.user_data.pop("current_question_id", None)

    await show_next_question(query.message, context)


# ---------------------------------
# RESULTS AND PROFILE
# ---------------------------------

async def results_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    attempt_id = context.user_data.get("last_attempt_id")

    if not attempt_id:
        await update.effective_message.reply_text(
            "No completed examination is available in this session."
        )
        return

    conn = get_connection()

    result = conn.execute("""
        SELECT score, total_questions, percentage, status
        FROM exam_attempts
        WHERE id = ?
    """, (attempt_id,)).fetchone()

    conn.close()

    if result:
        await update.effective_message.reply_text(
            "Your Latest Examination Result\n\n"
            f"Score: {result['score']}/{result['total_questions']}\n"
            f"Percentage: {result['percentage']:.1f}%\n"
            f"Status: {result['status']}"
        )


async def profile_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    full_name = context.user_data.get("full_name")
    student_id = context.user_data.get("student_id")
    department_id = context.user_data.get("department_id")

    if not full_name or not student_id:
        await update.effective_message.reply_text(
            "Please start an examination first to create your profile."
        )
        return

    conn = get_connection()

    department = conn.execute("""
        SELECT name FROM departments WHERE id = ?
    """, (department_id,)).fetchone()

    conn.close()

    department_name = department["name"] if department else "Not selected"

    await update.effective_message.reply_text(
        "Candidate Profile\n\n"
        f"Full Name: {full_name}\n"
        f"Student ID: {student_id}\n"
        f"Department: {department_name}"
    )


# ---------------------------------
# CANCEL
# ---------------------------------

async def cancel(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    await update.effective_message.reply_text(
        "Registration cancelled. You can start again using /practice."
    )
    return ConversationHandler.END


async def coming_soon(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    await update.effective_message.reply_text(
        "This feature is being prepared. Please check again soon."
    )
async def leaderboard_command(update, context):
    conn = get_connection()

    rows = conn.execute("""
        SELECT
            c.full_name,
            d.name AS department_name,
            ea.score,
            ea.total_questions,
            ea.percentage
        FROM exam_attempts ea
        JOIN candidates c ON c.id = ea.candidate_id
        JOIN departments d ON d.id = ea.department_id
        WHERE ea.status = 'Completed'
        ORDER BY ea.percentage DESC, ea.score DESC
        LIMIT 10
    """).fetchall()

    conn.close()

    if not rows:
        await update.effective_message.reply_text(
            "No examination results are available yet."
        )
        return

    message = "🏆 EAIC TOP 10 STUDENTS\n\n"

    for position, row in enumerate(rows, start=1):
        message += (
            f"{position}. {row['full_name']}\n"
            f"Department: {row['department_name']}\n"
            f"Score: {row['score']}/{row['total_questions']}\n"
            f"Percentage: {row['percentage']:.1f}%\n\n"
        )

    await update.effective_message.reply_text(message)

# ---------------------------------
# MAIN APPLICATION
# ---------------------------------

def main():
    token = os.environ.get("BOT_TOKEN")
    render_url = os.environ.get("RENDER_EXTERNAL_URL")

    if not token or not render_url:
        raise RuntimeError(
            "BOT_TOKEN or RENDER_EXTERNAL_URL is missing."
        )

    initialize_database()

    app = Application.builder().token(token).build()

    exam_conversation = ConversationHandler(
        entry_points=[
            CommandHandler("practice", start_exam),
            CommandHandler("mockexam", start_exam)
        ],
        states={
            NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_full_name)
            ],
            STUDENT_ID: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_student_id)
            ],
            DEPARTMENT: [
                CallbackQueryHandler(
                    select_department,
                    pattern=r"^dept:\d+$"
                )
            ]
        },
        fallbacks=[
            CommandHandler("cancel", cancel)
        ],
        allow_reentry=True
    )

    app.add_handler(exam_conversation)

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("register", register_command))

    app.add_handler(CommandHandler("subjects", subjects_command))
    app.add_handler(CommandHandler("departments", subjects_command))

    app.add_handler(CommandHandler("results", results_command))
    app.add_handler(CommandHandler("myresults", results_command))

    app.add_handler(CommandHandler("profile", profile_command))
    app.add_handler(CommandHandler("myprofile", profile_command))

    app.add_handler(CommandHandler("about", coming_soon)) 
    app.add_handler(CommandHandler("leaderboard", leaderboard_command))
    app.add_handler(
        CallbackQueryHandler(
            handle_answer,
            pattern=r"^answer:[ABCD]$"
        )
    )

    app.run_webhook(
        listen="0.0.0.0",
        port=int(os.environ.get("PORT", 10000)),
        url_path=token,
        webhook_url=f"{render_url}/{token}"
    )


if __name__ == "__main__":
    main()
