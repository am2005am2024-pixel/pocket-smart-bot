import asyncio
import logging
import os
import sqlite3
from aiohttp import web
from google import genai
from google.genai import types
from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    Update,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

if not BOT_TOKEN:
    raise RuntimeError("Missing TELEGRAM_BOT_TOKEN environment variable.")
if not GEMINI_API_KEY:
    raise RuntimeError("Missing GEMINI_API_KEY environment variable.")

client = genai.Client(api_key=GEMINI_API_KEY)

conn = sqlite3.connect("trading_bot.db", check_same_thread=False)
cur = conn.cursor()
cur.execute(
    """
    CREATE TABLE IF NOT EXISTS user_stats (
        user_id INTEGER PRIMARY KEY,
        itm INTEGER NOT NULL DEFAULT 0,
        otm INTEGER NOT NULL DEFAULT 0
    )
    """
)
conn.commit()


def ensure_user(user_id: int) -> tuple[int, int]:
    cur.execute(
        "INSERT OR IGNORE INTO user_stats (user_id, itm, otm) VALUES (?, 0, 0)",
        (user_id,),
    )
    conn.commit()
    cur.execute("SELECT itm, otm FROM user_stats WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    if not row:
        return 0, 0
    return int(row[0]), int(row[1])


MAIN_KEYBOARD = ReplyKeyboardMarkup(
    [
        ["تحليل شارت 📸", "إحصائياتي 📊"],
        ["حجم الصفقة 💼", "القواعد الذهبية 📐"],
        ["نصيحة اليوم 💡", "مساعدة ❓"],
    ],
    resize_keyboard=True,
)


def get_result_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("ربح (ITM) 🍏", callback_data="win_itm"),
                InlineKeyboardButton("خسارة (OTM) 🍎", callback_data="loss_otm"),
            ]
        ]
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_user or not update.message:
        return
    ensure_user(update.effective_user.id)
    welcome_text = (
        "أهلاً بك في بوت تحليل الشارت الذكي 🎓\n\n"
        "أرسل صورة الشارت مباشرة لتحليلها، أو اختر من الأزرار بالأسفل.\n"
        "تنبيه: التحليل تعليمي ومعلوماتي وليس نصيحة مالية ⚠️"
    )
    await update.message.reply_text(welcome_text, reply_markup=MAIN_KEYBOARD)


async def handle_menu_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_user or not update.message:
        return
    text = (update.message.text or "").strip()
    user_id = update.effective_user.id
    itm, otm = ensure_user(user_id)

    if text == "إحصائياتي 📊":
        total = itm + otm
        win_rate = (itm / total * 100) if total > 0 else 0.0
        msg = (
            "📊 *إحصائيات صفقاتك*\n"
            "━━━━━━━━━━━━━━\n"
            f"🍏 صفقات رابحة (ITM): *{itm}*\n"
            f"🍎 صفقات خاسرة (OTM): *{otm}*\n"
            f"📌 إجمالي الصفقات: *{total}*\n"
            f"📈 نسبة النجاح: *{win_rate:.1f}%*"
        )
        await update.message.reply_text(msg, parse_mode="Markdown")

    elif text == "حجم الصفقة 💼":
        msg = (
            "💼 *إدارة رأس المال وحجم الصفقة*\n"
            "━━━━━━━━━━━━━━\n"
            "• التزم بنسبة ثابتة (1% إلى 2%) من رصيدك في الصفقة الواحدة.\n"
            "• تجنب مضاعفة حجم الصفقة عشوائياً بعد الخسارة."
        )
        await update.message.reply_text(msg, parse_mode="Markdown")

    elif text == "تحليل شارت 📸":
        msg = (
            "📸 *جاهز لتحليل الشارت!*\n"
            "أرسل صورة واضحة للشارت موضحاً فيها حركة الشموع والمستويات."
        )
        await update.message.reply_text(msg, parse_mode="Markdown")

    elif text == "القواعد الذهبية 📐":
        msg = (
            "📐 *القواعد الذهبية*\n"
            "1. التزم بالخطة ولا تدخل صفقة بدافع العاطفة.\n"
            "2. خذ راحة بعد خسارتين متتاليتين لإعادة التقييم.\n"
            "3. انتظر تأكيد المنطقة والرفض السعري قبل الدخول."
        )
        await update.message.reply_text(msg, parse_mode="Markdown")

    elif text == "نصيحة اليوم 💡":
        msg = (
            "💡 *نصيحة اليوم*\n"
            "جودة الإعداد أهم من كثرة الصفقات اليومية."
        )
        await update.message.reply_text(msg, parse_mode="Markdown")

    elif text == "مساعدة ❓":
        msg = (
            "❓ *طريقة الاستخدام*\n"
            "1. أرسل صورة الشارت إلى البوت.\n"
            "2. راجع نقاط التحليل المقترحة وشرط الإلغاء.\n"
            "3. بعد انتهاء الصفقة، اضغط على زر النتيجة لتسجيلها."
        )
        await update.message.reply_text(msg, parse_mode="Markdown")

    else:
        await update.message.reply_text(
            "أرسل صورة شارت أو اختر أحد الأزرار من القائمة بالأسفل.",
            reply_markup=MAIN_KEYBOARD,
        )


async def handle_chart_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_user or not update.message or not update.message.photo:
        return
    ensure_user(update.effective_user.id)
    waiting_msg = await update.message.reply_text("⏳ جاري تحليل الشارت...")

    try:
        photo = update.message.photo[-1]
        tg_file = await photo.get_file()
        img_bytes = bytes(await tg_file.download_as_bytearray())

        prompt = (
            "أنت محلل فني للشارتات. اكتب تحليلاً مختصراً ومنظماً بالعربية بدون مقدمة أو خاتمة:\n"
            "🎯 القرار: [شراء - UP (Call) / بيع - DOWN (Put) / انتظار]\n"
            "📊 السياق: [الاتجاه والدعم/المقاومة والزخم الظاهر]\n"
            "⏰ الدخول: [عند افتتاح الشمعة القادمة أو شرط الدخول]\n"
            "🛑 الإلغاء: [الشرط الذي يبطل الفكرة]\n"
            "📌 تنبيه: لأغراض تعليمية فقط وليس نصيحة مالية."
        )

        response = client.models.generate_content(
         model="gemini-2.5-flash-lite",
            contents=[
                types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"),
                prompt,
            ],
        )

        analysis_text = (response.text or "").strip()
        if not analysis_text:
            analysis_text = "تعذر استخراج تحليل واضح، يرجى إرسال لقطة أوضح للشارت."

        await waiting_msg.delete()
        await update.message.reply_text(
            analysis_text,
            reply_markup=get_result_keyboard(),
        )
    except Exception as exc:
        logger.exception("Chart analysis failed: %s", exc)
        try:
            await waiting_msg.delete()
        except Exception:
            pass
        await update.message.reply_text(
            f"❌ حدث خطأ أثناء تحليل الصورة: {exc}",
            reply_markup=MAIN_KEYBOARD,
        )


async def handle_result_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query or not query.from_user:
        return
    await query.answer()

    user_id = query.from_user.id
    ensure_user(user_id)

    if query.data == "win_itm":
        cur.execute(
            "UPDATE user_stats SET itm = itm + 1 WHERE user_id = ?",
            (user_id,),
        )
        conn.commit()
        await query.edit_message_reply_markup(reply_markup=None)
        if query.message:
            await query.message.reply_text("🍏 تم تسجيل الصفقة كـ رابحة (ITM).")

    elif query.data == "loss_otm":
        cur.execute(
            "UPDATE user_stats SET otm = otm + 1 WHERE user_id = ?",
            (user_id,),
        )
        conn.commit()
        await query.edit_message_reply_markup(reply_markup=None)
        if query.message:
            await query.message.reply_text("🍎 تم تسجيل الصفقة كـ خاسرة (OTM).")


async def health_check(request: web.Request) -> web.Response:
    return web.Response(text="OK")


async def main() -> None:
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.PHOTO, handle_chart_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_menu_text))
    app.add_handler(CallbackQueryHandler(handle_result_callback))

    web_app = web.Application()
    web_app.router.add_get("/", health_check)
    web_app.router.add_get("/health", health_check)

    port = int(os.environ.get("PORT", "10000"))
    runner = web.AppRunner(web_app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()

    await app.initialize()
    await app.start()
    await app.updater.start_polling(allowed_updates=Update.ALL_TYPES)

    try:
        while True:
            await asyncio.sleep(3600)
    finally:
        await app.updater.stop()
        await app.stop()
        await app.shutdown()
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
