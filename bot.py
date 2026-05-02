import os
import sys
import logging
from pathlib import Path
import google.generativeai as genai

# Load .env file when running locally (Railway injects env vars directly)
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass  # python-dotenv not installed → Railway handles env vars natively
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
    ConversationHandler,
)

# ─── Logging ────────────────────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ─── Config ─────────────────────────────────────────────────────────────────
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# Fail fast with a clear message — visible in Railway deploy logs
if not TELEGRAM_TOKEN:
    logger.critical("❌ TELEGRAM_TOKEN is not set! Add it in Railway → Variables.")
    sys.exit(1)
if not GEMINI_API_KEY:
    logger.critical("❌ GEMINI_API_KEY is not set! Add it in Railway → Variables.")
    sys.exit(1)

genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("gemini-1.5-flash")  # free-tier friendly

# ─── Conversation States ─────────────────────────────────────────────────────
CHOOSING_GENRE, TYPING_TOPIC, READING_STORY = range(3)

# ─── Story Genres ────────────────────────────────────────────────────────────
GENRES = {
    "folk": ("🏮 រឿងនិទាន", "Khmer folk tale / រឿងនិទានខ្មែរ"),
    "ghost": ("👻 រឿងខ្មោច", "Khmer ghost / horror story"),
    "love": ("💕 រឿងស្នេហ៍", "Khmer romantic love story"),
    "adventure": ("⚔️ រឿងផ្សងព្រេង", "Khmer adventure / hero story"),
    "fable": ("🐘 រឿងសត្វ", "Khmer animal fable with moral"),
    "legend": ("🌟 រឿងព្រេង", "Khmer legend / mythology"),
    "modern": ("🏙️ រឿងទំនើប", "Modern Khmer daily life story"),
    "children": ("🌈 រឿងកុមារ", "Khmer children's bedtime story"),
}

# ─── System Prompt ────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """អ្នកជាអ្នកនិទានរឿងខ្មែរដ៏ពូកែ និងជំនាញ។ 
សូមបង្កើតរឿងខ្មែរដែលមានគុណភាពខ្ពស់ ដោយប្រើភាសាខ្មែរសុទ្ធ វប្បធម៌ខ្មែរ 
និងរចនាប័ទ្មនិទានរឿងប្រពៃណីខ្មែរ។

ក្បួននិទានរឿង:
- ចាប់ផ្តើមរឿងដោយបែបទាក់ទាញ
- ប្រើភាសាខ្មែរស្អាត ងាយយល់ 
- បន្ថែមស្មារតីខ្មែរ ទំនៀមទម្លាប់ ឬជំនឿ
- រឿងគួរមានអំណានពី ១០០-២០០ ពាក្យ
- បញ្ចប់ដោយសាររឿង ឬអត្ថន័យស្រស់ស្អាត
- គ្រប់ "ថ្នាក់" ទាំងអស់ត្រូវសរសេរជាទម្រង់ paragraph
"""


# ─── Helpers ─────────────────────────────────────────────────────────────────
def genre_keyboard() -> InlineKeyboardMarkup:
    keys = []
    items = list(GENRES.items())
    for i in range(0, len(items), 2):
        row = [
            InlineKeyboardButton(items[i][1][0], callback_data=f"genre:{items[i][0]}")
        ]
        if i + 1 < len(items):
            row.append(
                InlineKeyboardButton(
                    items[i + 1][1][0], callback_data=f"genre:{items[i + 1][0]}"
                )
            )
        keys.append(row)
    return InlineKeyboardMarkup(keys)


def action_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🔄 រឿងថ្មីទៀត", callback_data="action:new"),
                InlineKeyboardButton("📖 ប្រភេទផ្សេង", callback_data="action:genres"),
            ],
            [InlineKeyboardButton("🏠 ទំព័រដើម", callback_data="action:home")],
        ]
    )


async def generate_story(genre_desc: str, topic: str) -> str:
    prompt = f"""{SYSTEM_PROMPT}

ប្រភេទរឿង: {genre_desc}
ប្រធានបទ: {topic}

សូមសរសេររឿងខ្មែរមួយពីប្រធានបទខាងលើ:"""

    try:
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        logger.error(f"Gemini error: {e}")
        return "❌ សូមទោស! មានបញ្ហាក្នុងការបង្កើតរឿង។ សូមព្យាយាមម្តងទៀត។"


# ─── Handlers ─────────────────────────────────────────────────────────────────
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user = update.effective_user
    await update.message.reply_text(
        f"🙏 សួស្តី {user.first_name}!\n\n"
        "🎭 *ស្វាគមន៍មកកាន់ Bot និទានរឿងខ្មែរ AI!*\n\n"
        "ខ្ញុំអាចបង្កើតរឿងខ្មែរគ្រប់ប្រភេទ ដោយប្រើ AI ទំនើប។\n"
        "សូមជ្រើសរើសប្រភេទរឿងដែលអ្នកចូលចិត្ត ⬇️",
        parse_mode="Markdown",
        reply_markup=genre_keyboard(),
    )
    return CHOOSING_GENRE


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "📚 *របៀបប្រើ Bot*\n\n"
        "/start - ចាប់ផ្តើមថ្មី\n"
        "/story - បង្កើតរឿង\n"
        "/help - ជំនួយ\n\n"
        "1️⃣ ជ្រើសប្រភេទរឿង\n"
        "2️⃣ វាយប្រធានបទ ឬឈ្មោះតួអង្គ\n"
        "3️⃣ ទទួលរឿងខ្មែរស្រស់ស្អាត! 🎉",
        parse_mode="Markdown",
    )


async def story_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "📖 *ជ្រើសរើសប្រភេទរឿង:*",
        parse_mode="Markdown",
        reply_markup=genre_keyboard(),
    )
    return CHOOSING_GENRE


async def genre_chosen(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    genre_key = query.data.split(":")[1]
    genre_label, genre_desc = GENRES[genre_key]
    context.user_data["genre_key"] = genre_key
    context.user_data["genre_label"] = genre_label
    context.user_data["genre_desc"] = genre_desc

    await query.edit_message_text(
        f"✅ ប្រភេទ: *{genre_label}*\n\n"
        "✍️ សូមវាយ *ប្រធានបទ* ឬ *ឈ្មោះតួអង្គ* ដែលអ្នកចង់ (ជាភាសាខ្មែរ ឬអង់គ្លេស):\n\n"
        "_ឧទាហរណ៍: កញ្ញាក្នុងព្រៃ, ក្មេងជិតទន្លេ, ស្នេហ៍ក្នុងភ្នំ..._",
        parse_mode="Markdown",
    )
    return TYPING_TOPIC


async def topic_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    topic = update.message.text.strip()
    genre_label = context.user_data.get("genre_label", "")
    genre_desc = context.user_data.get("genre_desc", "")
    context.user_data["topic"] = topic

    thinking_msg = await update.message.reply_text(
        f"🪄 *AI កំពុងនិទានរឿង...*\n\n"
        f"📖 ប្រភេទ: {genre_label}\n"
        f"🏷️ ប្រធានបទ: {topic}\n\n"
        "_សូមរង់ចាំបន្តិច..._",
        parse_mode="Markdown",
    )

    story = await generate_story(genre_desc, topic)
    await thinking_msg.delete()

    await update.message.reply_text(
        f"📜 *រឿង: {topic}*\n"
        f"🏷️ {genre_label}\n"
        f"{'─' * 30}\n\n"
        f"{story}\n\n"
        f"{'─' * 30}\n"
        f"_✨ បង្កើតដោយ AI Khmer Storyteller_",
        parse_mode="Markdown",
        reply_markup=action_keyboard(),
    )
    return READING_STORY


async def action_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    action = query.data.split(":")[1]

    if action == "new":
        genre_label = context.user_data.get("genre_label", "")
        genre_desc = context.user_data.get("genre_desc", "")
        topic = context.user_data.get("topic", "")

        if not topic:
            await query.edit_message_reply_markup(reply_markup=None)
            await query.message.reply_text(
                "✍️ សូមវាយប្រធានបទថ្មី:", reply_markup=None
            )
            return TYPING_TOPIC

        thinking_msg = await query.message.reply_text(
            "🪄 *AI កំពុងបង្កើតរឿងថ្មី...*", parse_mode="Markdown"
        )
        story = await generate_story(genre_desc, topic)
        await thinking_msg.delete()
        await query.message.reply_text(
            f"📜 *រឿងថ្មី: {topic}*\n"
            f"🏷️ {genre_label}\n"
            f"{'─' * 30}\n\n"
            f"{story}\n\n"
            f"{'─' * 30}\n"
            f"_✨ បង្កើតដោយ AI Khmer Storyteller_",
            parse_mode="Markdown",
            reply_markup=action_keyboard(),
        )
        return READING_STORY

    elif action == "genres":
        await query.edit_message_reply_markup(reply_markup=None)
        await query.message.reply_text(
            "📖 *ជ្រើសរើសប្រភេទរឿង:*",
            parse_mode="Markdown",
            reply_markup=genre_keyboard(),
        )
        return CHOOSING_GENRE

    elif action == "home":
        await query.edit_message_reply_markup(reply_markup=None)
        await query.message.reply_text(
            "🏠 *ទំព័រដើម*\n\n"
            "🎭 Bot និទានរឿងខ្មែរ AI\n"
            "ប្រើ /start ឬ /story ដើម្បីបង្កើតរឿងថ្មី!",
            parse_mode="Markdown",
        )
        return ConversationHandler.END

    return READING_STORY


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("👋 សូមជួបគ្នាម្តងទៀត! ប្រើ /start ដើម្បីចាប់ផ្តើម។")
    return ConversationHandler.END


async def unknown(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "❓ ខ្ញុំមិនយល់ពាក្យបញ្ជានេះទេ។\n"
        "ប្រើ /help ដើម្បីមើលការណែនាំ ឬ /start ដើម្បីចាប់ផ្តើម។"
    )


# ─── Main ─────────────────────────────────────────────────────────────────────
def main() -> None:
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler("start", start),
            CommandHandler("story", story_command),
        ],
        states={
            CHOOSING_GENRE: [CallbackQueryHandler(genre_chosen, pattern=r"^genre:")],
            TYPING_TOPIC: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, topic_received)
            ],
            READING_STORY: [CallbackQueryHandler(action_handler, pattern=r"^action:")],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True,
    )

    app.add_handler(conv_handler)
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.COMMAND, unknown))

    logger.info("🎭 Khmer Storytelling Bot started!")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
