import os
import json
import random
import asyncio
from datetime import datetime, timezone, timedelta
from pathlib import Path

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters
)

TOKEN = os.getenv("BOT_TOKEN", "").strip()
DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_FILE = DATA_DIR / "cat_point.json"
DB_LOCK = asyncio.Lock()

MENU = ReplyKeyboardMarkup(
    [
        ["🧠 مسابقه", "⚔️ دوئل"],
        ["💎 کیف الماس", "🏆 برترین‌ها"],
        ["👤 پروفایل", "🎁 جایزه روزانه"],
        ["🛍 فروشگاه", "📚 راهنما"],
    ],
    resize_keyboard=True,
)

QUIZZES = [
    ("پایتخت آلمان کدام شهر است؟", ["برلین", "مونیخ", "هامبورگ"], 0),
    ("کدام سیاره به سیاره سرخ معروف است؟", ["زهره", "مریخ", "مشتری"], 1),
    ("حاصل ۸ × ۷ چند می‌شود؟", ["۵۴", "۵۶", "۶۴"], 1),
    ("نماد شیمیایی اکسیژن چیست؟", ["O", "Ox", "Og"], 0),
    ("بزرگ‌ترین اقیانوس زمین کدام است؟", ["اطلس", "هند", "آرام"], 2),
    ("کدام جانور پستاندار است؟", ["کوسه", "دلفین", "قورباغه"], 1),
]

def load_db():
    if DB_FILE.exists():
        try:
            return json.loads(DB_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {"users": {}, "chat_games": {}}

db = load_db()

def user_key(user_id):
    return str(user_id)

def get_user(user):
    key = user_key(user.id)
    if key not in db["users"]:
        db["users"][key] = {
            "name": user.full_name or "بازیکن",
            "diamonds": 0, "points": 0, "xp": 0,
            "daily_at": None, "items": []
        }
    db["users"][key]["name"] = user.full_name or db["users"][key]["name"]
    return db["users"][key]

async def save_db():
    async with DB_LOCK:
        temp = DB_FILE.with_suffix(".tmp")
        temp.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(DB_FILE)

def level_for(xp):
    return 1 + xp // 100

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    get_user(update.effective_user)
    await save_db()
    msg = (
        "🐾 <b>به CAT POINT خوش اومدی!</b>\n"
        "<i>THE ULTIMATE GAME ZONE</i>\n\n"
        "🧠 مسابقه • ⚔️ دوئل • 💎 الماس\n"
        "🎯 بازی کن، امتیاز بگیر و سطح خودت رو بالا ببر.\n\n"
        "از دکمه‌های پایین استفاده کن یا /help رو بزن."
    )
    await update.effective_message.reply_text(msg, parse_mode=ParseMode.HTML, reply_markup=MENU)

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "📚 <b>راهنمای CAT POINT</b>\n\n"
        "/start شروع\n/profile پروفایل\n/balance موجودی\n/daily جایزه روزانه\n"
        "/quiz مسابقه\n/rps دوئل با ربات\n/leaderboard برترین‌ها\n/shop فروشگاه\n\n"
        "در گروه هم می‌تونی /quiz و /rps رو اجرا کنی.\n"
        "الماس‌ها فقط از راه فعالیت‌های ثابت به دست میان و هیچ شرط‌بندی یا پرداختی وجود نداره.",
        parse_mode=ParseMode.HTML, reply_markup=MENU
    )

async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = get_user(update.effective_user)
    await update.effective_message.reply_text(
        f"👤 <b>{u['name']}</b>\n"
        f"⭐ سطح: {level_for(u['xp'])}\n"
        f"🏅 امتیاز: {u['points']}\n"
        f"💎 الماس: {u['diamonds']}\n"
        f"✨ تجربه: {u['xp']} XP",
        parse_mode=ParseMode.HTML, reply_markup=MENU
    )

async def balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = get_user(update.effective_user)
    await update.effective_message.reply_text(
        f"💎 موجودی شما: <b>{u['diamonds']}</b> الماس",
        parse_mode=ParseMode.HTML, reply_markup=MENU
    )

async def daily(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = get_user(update.effective_user)
    now = datetime.now(timezone.utc)
    last = u.get("daily_at")
    if last:
        try:
            previous = datetime.fromisoformat(last)
            remaining = timedelta(hours=24) - (now - previous)
            if remaining.total_seconds() > 0:
                hours = int(remaining.total_seconds() // 3600)
                mins = int((remaining.total_seconds() % 3600) // 60)
                await update.effective_message.reply_text(
                    f"⏳ جایزه امروز رو گرفتی! {hours} ساعت و {mins} دقیقه دیگه برگرد.",
                    reply_markup=MENU
                )
                return
        except ValueError:
            pass
    u["daily_at"] = now.isoformat()
    u["diamonds"] += 10
    u["xp"] += 5
    await save_db()
    await update.effective_message.reply_text(
        "🎁 <b>جایزه روزانه دریافت شد!</b>\n💎 +۱۰ الماس  |  ✨ +۵ XP",
        parse_mode=ParseMode.HTML, reply_markup=MENU
    )

async def quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q, choices, answer = random.choice(QUIZZES)
    buttons = [[InlineKeyboardButton(choice, callback_data=f"quiz:{answer}:{i}")]
               for i, choice in enumerate(choices)]
    buttons.append([InlineKeyboardButton("لغو", callback_data="quiz:cancel")])
    await update.effective_message.reply_text(
        f"🧠 <b>چالش CAT POINT</b>\n\n{q}\n\nبرای پاسخ یکی از گزینه‌ها رو بزن:",
        parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons)
    )

async def quiz_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data.split(":")
    if data[1] == "cancel":
        await query.edit_message_text("مسابقه لغو شد.")
        return
    correct, chosen = int(data[1]), int(data[2])
    if chosen == correct:
        u = get_user(query.from_user)
        u["points"] += 1
        u["diamonds"] += 2
        u["xp"] += 10
        await save_db()
        await query.edit_message_text("✅ آفرین! پاسخ درست بود.\n🏅 +۱ امتیاز | 💎 +۲ الماس | ✨ +۱۰ XP")
    else:
        await query.edit_message_text("❌ این بار درست نبود؛ دوباره امتحان کن!")

async def rps(update: Update, context: ContextTypes.DEFAULT_TYPE):
    choices = ["سنگ", "کاغذ", "قیچی"]
    buttons = [[InlineKeyboardButton(x, callback_data=f"rps:{x}") for x in choices]]
    await update.effective_message.reply_text(
        "⚔️ <b>دوئل دوستانه</b>\nیکی رو انتخاب کن:",
        parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons)
    )

async def rps_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    player = query.data.split(":", 1)[1]
    bot = random.choice(["سنگ", "کاغذ", "قیچی"])
    if player == bot:
        result = "🤝 مساوی شد!"
    elif (player, bot) in [("سنگ", "قیچی"), ("کاغذ", "سنگ"), ("قیچی", "کاغذ")]:
        result = "🎉 تو بردی!"
    else:
        result = "این دور رو ربات برد؛ دوباره تلاش کن!"
    await query.edit_message_text(f"⚔️ انتخاب تو: {player}\n🤖 انتخاب ربات: {bot}\n\n{result}\n\n<i>این دوئل بدون شرط و هزینه است.</i>", parse_mode=ParseMode.HTML)

async def leaderboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    users = sorted(db["users"].values(), key=lambda x: (x.get("points", 0), x.get("xp", 0)), reverse=True)[:10]
    if not users:
        text = "هنوز بازیکنی ثبت نشده؛ اولین نفر باش!"
    else:
        lines = ["🏆 <b>برترین بازیکنان CAT POINT</b>\n"]
        for i, u in enumerate(users, 1):
            lines.append(f"{i}. {u.get('name','بازیکن')} — 🏅 {u.get('points',0)} امتیاز")
        text = "\n".join(lines)
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=MENU)

SHOP = {
    "star": ("⭐ نشان ستاره", 20),
    "cat": ("🐱 نشان گربه", 30),
    "crown": ("👑 نشان تاج", 50),
}

async def shop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = [[InlineKeyboardButton(f"{name} — 💎 {price}", callback_data=f"buy:{key}")]
            for key, (name, price) in SHOP.items()]
    await update.effective_message.reply_text(
        "🛍 <b>فروشگاه CAT POINT</b>\nآیتم دلخواهت رو انتخاب کن:",
        parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(rows)
    )

async def buy_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    key = query.data.split(":", 1)[1]
    if key not in SHOP:
        return
    name, price = SHOP[key]
    u = get_user(query.from_user)
    if key in u["items"]:
        await query.edit_message_text("این نشان رو قبلاً خریدی.")
    elif u["diamonds"] < price:
        await query.edit_message_text(f"الماس کافی نداری. قیمت این آیتم {price} الماسه.")
    else:
        u["diamonds"] -= price
        u["items"].append(key)
        await save_db()
        await query.edit_message_text(f"🎉 خرید موفق!\n{name} به کلکسیونت اضافه شد.")

async def text_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    if text == "🧠 مسابقه":
        await quiz(update, context)
    elif text == "⚔️ دوئل":
        await rps(update, context)
    elif text == "💎 کیف الماس":
        await balance(update, context)
    elif text == "🏆 برترین‌ها":
        await leaderboard(update, context)
    elif text == "👤 پروفایل":
        await profile(update, context)
    elif text == "🎁 جایزه روزانه":
        await daily(update, context)
    elif text == "🛍 فروشگاه":
        await shop(update, context)
    elif text == "📚 راهنما":
        await help_cmd(update, context)

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    print(f"خطای ربات: {context.error!r}")

def main():
    if not TOKEN:
        raise RuntimeError("متغیر محیطی BOT_TOKEN تنظیم نشده است.")
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("profile", profile))
    app.add_handler(CommandHandler("balance", balance))
    app.add_handler(CommandHandler("daily", daily))
    app.add_handler(CommandHandler("quiz", quiz))
    app.add_handler(CommandHandler("rps", rps))
    app.add_handler(CommandHandler("leaderboard", leaderboard))
    app.add_handler(CommandHandler("shop", shop))
    app.add_handler(CallbackQueryHandler(quiz_callback, pattern=r"^quiz:"))
    app.add_handler(CallbackQueryHandler(rps_callback, pattern=r"^rps:"))
    app.add_handler(CallbackQueryHandler(buy_callback, pattern=r"^buy:"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_menu))
    app.add_error_handler(error_handler)
    print("CAT POINT is running...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
