import asyncio
import os
import sqlite3
from datetime import datetime
from aiohttp import web
from telegram import (
    Update,
    ReplyKeyboardMarkup,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)
from google import genai
from google.genai import types

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]

client = genai.Client(api_key=GEMINI_API_KEY)

conn = sqlite3.connect("trading_bot.db", check_same_thread=False)
cur = conn.cursor()
cur.execute(
    """
    CREATE TABLE IF NOT EXISTS user_stats (
        user_id INTEGER PRIMARY KEY,
        itm INTEGER DEFAULT 0,
        otm INTEGER DEFAULT 0
    )
    """
)
conn.commit()


def ensure_user(user_id: int) -> tuple[int, int]:
    cur.execute("SELECT itm, otm FROM user_stats WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    if row is None:
        cur.execute(
            "INSERT INTO user_stats (user_id, itm, otm) VALUES (?, 0, 0)",
            (user_id,),
        )
        conn.commit()
        return 0, 0
    return row[0], row[1]


MAIN_KEYBOARD = ReplyKeyboardMarkup(
    [
        ["إحصائياتي 📊", "حجم الصفقة 💼"],
        ["تحليل شارت 📷", "القواعد الذهبية 📐"],
        ["نصيحة اليوم 💡", "مساعدة ❓"],
    ],
    resize_keyboard=True,
)


def get_result_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🍏 ربحت الصفقة (ITM)", callback_data="win_itm"),
                InlineKeyboardButton("🍎 خسرت الصفقة (OTM)", callback_data="loss_otm"),
            ]
        ]
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ensure_user(update.effective_user.id)
    welcome_text = (
        "🎓 أهلاً بك في بوت تحليل الشارت الذكي!\n\n"
        "📷 أرسل صورة الشارت مباشرة لتحليلها، أو اختر من الأزرار بالأسفل.\n"
        "⚠️ تنويه: التحليلات لأغراض تعليمية وتقديرية وليست نصيحة استثمارية أو ضماناً للربح."
    )
    await update.message.reply_text(welcome_text, reply_markup=MAIN_KEYBOARD)


async def handle_menu_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    user_id = update.effective_user.id
    itm, otm = ensure_user(user_id)

    if text == "إحصائياتي 📊":
        total = itm + otm
        win_rate = (itm / total * 100) if total > 0 else 0.0
        msg = (
            "📊 *إحصائيات صفقاتك:*\n"
            "━━━━━━━━━━━━━━\n"
            f"🍏 صفقات رابحة (ITM): *{itm}*\n"
            f"🍎 صفقات خاسرة (OTM): *{otm}*\n"
            f"📌 إجمالي الصفقات: *{total}*\n"
            f"📈 نسبة النجاح: *{win_rate:.1f}%*"
        )
        await update.message.reply_text(msg, parse_mode="Markdown", reply_markup=MAIN_KEYBOARD)

    elif text == "حجم الصفقة 💼":
        msg = (
            "💼 *إدارة رأس المال وحجم الصفقة:*\n"
            "━━━━━━━━━━━━━━\n"
            "• لا تتجاوز *1% إلى 2%* من رصيد محفظتك في الصفقة الواحدة.\n"
            "• تجنب مضاعفة حجم الصفقة عشوائياً بعد الخسارة."
        )
        await update.message.reply_text(msg, parse_mode="Markdown", reply_markup=MAIN_KEYBOARD)

    elif text == "تحليل شارت 📷":
        msg = (
            "📷 *جاهز لتحليل الشارت!*\n"
            "أرسل صورة واضحة للشارت الآن (يُفضّل أن يظهر الزوج، الفريم، وحركة الشموع والأسعار)."
        )
        await update.message.reply_text(msg, parse_mode="Markdown", reply_markup=MAIN_KEYBOARD)

    elif text == "القواعد الذهبية 📐":
        msg = (
            "📐 *القواعد الذهبية للتداول:*\n"
            "━━━━━━━━━━━━━━\n"
            "1. التزم بالخطة ولا تدخل صفقة بدافع العاطفة.\n"
            "2. توقف مؤقتاً بعد خسارتين متتاليتين لإعادة التقييم.\n"
            "3. انتظر وضوح المنطقة والرفض السعري قبل الدخول."
        )
        await update.message.reply_text(msg, parse_mode="Markdown", reply_markup=MAIN_KEYBOARD)

    elif text == "نصيحة اليوم 💡":
        msg = (
            "💡 *نصيحة اليوم:*\n"
            "انضباطك في إدارة المخاطر واختيار الصفقات عالية الجودة أهم من كثرة الصفقات اليومية."
        )
        await update.message.reply_text(msg, parse_mode="Markdown", reply_markup=MAIN_KEYBOARD)

    elif text == "مساعدة ❓":
        msg = (
            "❓ *طريقة الاستخدام:*\n"
            "1. أرسل صورة الشارت إلى البوت.\n"
            "2. راجع بيانات التحليل المقترحة وشرط الإلغاء.\n"
            "3. بعد انتهاء الصفقة، اضغط على زر *(ITM)* أو *(OTM)* لتسجيل النتيجة في إحصائياتك."
        )
        await update.message.reply_text(msg, parse_mode="Markdown", reply_markup=MAIN_KEYBOARD)

    else:
        await update.message.reply_text(
            "أرسل صورة شارت لتحليلها أو اختر أحد الأزرار من القائمة بالأسفل.",
            reply_markup=MAIN_KEYBOARD,
        )


async def handle_chart_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ensure_user(update.effective_user.id)
    waiting_msg = await update.message.reply_text("⏳ جاري فحص صورة الشارت وإعداد التحليل...")

    try:
        photo = update.message.photo[-1]
        telegram_file = await photo.get_file()
        img_bytes = bytes(await telegram_file.download_as_bytearray())

        now_str = datetime.now().strftime("%H:%M:%S")
        prompt = (
            "أنت محلل شارتات تداول. انظر إلى الصورة المرفقة بدقة واكتب تحليلاً مختصراً ومنظماً باللغة العربية "
            "بهذا الشكل الدقيق دون زيادة مقدمة أو خاتمة خارج التنسيق:\n\n"
            "🎓 تحليل الشارت الاحترافي\n"
            "📌 ملخص الحركة: [اكتب ملاحظة قصيرة عن السيولة أو الدعم/المقاومة أو الزخم الظاهر]\n"
            "📊 الزوج والفريم: [اكتب الزوج والفريم الظاهر في الصورة أو 'غير ظاهر']\n"
            "🎯 القرار: [🟢 UP - شراء (Call) أو 🔴 DOWN - بيع (Put)]\n"
            f"🕒 وقت الشارت: {now_str}\n"
            "⏰ وقت الدخول: عند افتتاح الشمعة القادمة\n"
            "⏳ مدة الصفقة: 1 دقيقة\n"
            "💵 سعر الدخول المقترح: [اكتب مستوى سعري ظاهر قريب من السعر الحالي أو 'حسب منطقة الدخول']\n"
            "🛑 شرط إلغاء الإشارة: [اكتب شرط إغلاق شمعة عكسية قوية يبطل الفكرة]\n"
            "━━━━━━━━━━━━━━\n"
            "💼 إدارة المخاطر: لا تتجاوز 1% إلى 2% من محفظتك في هذه الصفقة.\n"
            "⚠️ تنويه: تحليل تقديري تعليمي عالي المخاطرة وليس نصيحة مالية.\n"
            "👇 بعد انتهاء الصفقة، اضغط النتيجة لتسجيلها في إحصائياتك:"
        )

        response = client.models.generate_content(
            model="gemini-3.8-flash",
            contents=[
                types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"),
                prompt,
            ],
        )

        analysis_text = (response.text or "").strip()
        if not analysis_text:
            analysis_text = (
                "تعذر استخراج تحليل واضح من الصورة، يرجى إرسال لقطة أوضح للشارت."
            )

        await waiting_msg.delete()
        await update.message.reply_text(
            analysis_text,
            reply_markup=get_result_keyboard(),
        )

    except Exception as exc:
        await waiting_msg.delete()
        await update.message.reply_text(
            f"❌ حدث خطأ أثناء تحليل الصورة:\n{exc}",
            reply_markup=MAIN_KEYBOARD,
        )


async def handle_result_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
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
        await query.message.reply_text("🟢 تم تسجيل الصفقة كـ: ربح (ITM)")

    elif query.data == "loss_otm":
        cur.execute(
            "UPDATE user_stats SET otm = otm + 1 WHERE user_id = ?",
            (user_id,),
        )
        conn.commit()
        await query.edit_message_reply_markup(reply_markup=None)
        await query.message.reply_text("🔴 تم تسجيل الصفقة كـ: خسارة (OTM)")


async def health_check(request):
    return web.Response(text="OK")


async def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.PHOTO, handle_chart_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_menu_text))
    app.add_handler(CallbackQueryHandler(handle_result_callback))

    web_app = web.Application()
    web_app.router.add_get("/", health_check)
    web_app.router.add_get("/health", health_check)

    port = int(os.environ.get("PORT", 10000))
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
  
