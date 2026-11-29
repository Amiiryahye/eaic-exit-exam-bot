
import os
import logging

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes
)

from database import initialize_database

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Welcome to EAIC Exit Examination Test!\n\n"
        "Your examination preparation starts here.\n\n"
        "Use /help to see available commands."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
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
    await update.message.reply_text(
        "EAIC Student Registration\n\n"
        "Student registration will be available soon.\n"
        "Please follow the instructions from the Registrar Office."
    )


async def coming_soon(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "This feature is being prepared. Please check again soon."
    )


def main():
    token = os.environ.get("BOT_TOKEN")
    render_url = os.environ.get("RENDER_EXTERNAL_URL")

    if not token or not render_url:
        raise RuntimeError(
            "BOT_TOKEN or RENDER_EXTERNAL_URL is missing."
        )

    # Initialize EAIC Database
    initialize_database()

    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("register", register_command))

    for command in [
        "practice",
        "mockexam",
        "subjects",
        "results",
        "profile",
        "about"
    ]:
        app.add_handler(CommandHandler(command, coming_soon))

    app.run_webhook(
        listen="0.0.0.0",
        port=int(os.environ.get("PORT", 10000)),
        url_path=token,
        webhook_url=f"{render_url}/{token}"
    )


if __name__ == "__main__":
    main()
