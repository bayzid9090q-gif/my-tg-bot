import os
import json
import logging
import asyncio
from http.server import BaseHTTPRequestHandler
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from supabase import create_client, Client

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)

BOT_TOKEN = os.environ.get("BOT_TOKEN")
PRIVATE_CHANNEL_ID = int(os.environ.get("PRIVATE_CHANNEL_ID", "0"))
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")

CHANNEL_LINK = "https://t.me/+uz0FqdkLHLhhZjVl"
REQUIRED_REFERRALS = 5
ADMIN_IDS = {8040846447, 8296972506, 6905592655}

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY) if SUPABASE_URL and SUPABASE_KEY else None

app = Application.builder().token(BOT_TOKEN).build()

def add_user(user_id, username, referred_by=None):
    if not supabase: return
    try:
        res = supabase.table("users").select("user_id").eq("user_id", user_id).execute()
        if res.data:
            return

        valid_referrer = None
        if referred_by and referred_by != user_id:
            ref_res = supabase.table("users").select("user_id").eq("user_id", referred_by).execute()
            if ref_res.data:
                valid_referrer = referred_by

        supabase.table("users").insert({
            "user_id": user_id,
            "username": username,
            "referred_by": valid_referrer,
            "referrals": 0,
            "unlocked": 0
        }).execute()

        if valid_referrer:
            ref_user = supabase.table("users").select("referrals").eq("user_id", valid_referrer).execute()
            if ref_user.data:
                current_refs = ref_user.data[0]["referrals"] + 1
                unlocked = 1 if current_refs >= REQUIRED_REFERRALS else 0
                supabase.table("users").update({"referrals": current_refs, "unlocked": unlocked}).eq("user_id", valid_referrer).execute()
    except Exception as e:
        logging.error(f"Database add_user error: {e}")

def get_referrals(user_id):
    if not supabase: return 0
    try:
        res = supabase.table("users").select("referrals").eq("user_id", user_id).execute()
        return res.data[0]["referrals"] if res.data else 0
    except Exception as e:
        logging.error(f"Database get_referrals error: {e}")
        return 0

def save_apk(file_id):
    if not supabase: return
    try:
        supabase.table("settings").upsert({"key": "apk_file_id", "value": file_id}).execute()
    except Exception as e:
        logging.error(f"Database save_apk error: {e}")

def get_apk():
    if not supabase: return None
    try:
        res = supabase.table("settings").select("value").eq("key", "apk_file_id").execute()
        return res.data[0]["value"] if res.data else None
    except Exception as e:
        logging.error(f"Database get_apk error: {e}")
        return None

async def is_member(bot, user_id):
    try:
        member = await bot.get_chat_member(PRIVATE_CHANNEL_ID, user_id)
        return member.status in ("member", "administrator", "creator")
    except Exception as e:
        logging.error(f"Channel check error: {e}")
        return False

def main_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📥 Get Panel", callback_data="get_panel")],
        [InlineKeyboardButton("👥 My Referral", callback_data="referral"), InlineKeyboardButton("🔗 My Referral Link", callback_data="link")],
        [InlineKeyboardButton("🎮 Free Fire", callback_data="free_fire")],
        [InlineKeyboardButton("📊 My Stats", callback_data="stats")],
        [InlineKeyboardButton("📢 Channel", url=CHANNEL_LINK)],
        [InlineKeyboardButton("ℹ️ Help", callback_data="help")]
    ])

async def start(update: Update, context):
    user = update.effective_user
    referred_by = None

    if context.args:
        try:
            referred_by = int(context.args[0])
        except ValueError:
            referred_by = None

    add_user(user.id, user.username or "", referred_by)
    joined = await is_member(context.bot, user.id)

    if not joined:
        keyboard = [
            [InlineKeyboardButton("📢 Join Channel", url=CHANNEL_LINK)],
            [InlineKeyboardButton("✅ Verify Join", callback_data="verify")]
        ]
        await update.message.reply_text(
            "🔒 আগে আমাদের Channel-এ Join করুন।\n\nJoin করার পরে Verify চাপুন।",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return

    await update.message.reply_text("🏠 Welcome!\n\nনিচের Menu থেকে একটি অপশন নির্বাচন করুন।", reply_markup=main_menu())

async def callback(update: Update, context):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    if query.data == "verify":
        joined = await is_member(context.bot, user_id)
        if not joined:
            await query.edit_message_text(
                "❌ এখনো Channel Join করা হয়নি।\n\nআগে Channel-এ Join করুন।",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("📢 Join Channel", url=CHANNEL_LINK)],
                    [InlineKeyboardButton("🔄 Verify Again", callback_data="verify")]
                ])
            )
            return
        await query.edit_message_text("✅ Channel Join Verified!\n\n🏠 Main Menu", reply_markup=main_menu())
        return

    if query.data == "back":
        await query.edit_message_text("🏠 Main Menu", reply_markup=main_menu())
        return

    if query.data == "referral":
        count = get_referrals(user_id)
        await query.edit_message_text(
            f"👥 My Referral\n\nReferral: {count}/{REQUIRED_REFERRALS}\n\nআর {max(0, REQUIRED_REFERRALS-count)} জন লাগবে।",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]])
        )
        return

    if query.data == "link":
        bot = await context.bot.get_me()
        referral_link = f"https://t.me/{bot.username}?start={user_id}"
        count = get_referrals(user_id)
        await query.edit_message_text(
            f"🔗 My Referral Link\n\n{referral_link}\n\n👥 Referral: {count}/{REQUIRED_REFERRALS}",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]])
        )
        return

    if query.data == "get_panel":
        count = get_referrals(user_id)
        if count < REQUIRED_REFERRALS:
            await query.edit_message_text(
                f"🔒 Panel Locked\n\n👥 Referral: {count}/{REQUIRED_REFERRALS}\n\nআর {REQUIRED_REFERRALS-count} জন referral লাগবে।",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔗 Referral Link", callback_data="link")],
                    [InlineKeyboardButton("🔙 Back", callback_data="back")]
                ])
            )
            return

        apk = get_apk()
        if not apk:
            await query.edit_message_text("⚠️ Admin এখনো Panel APK সেট করেনি।", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]]))
            return

        await context.bot.send_document(chat_id=user_id, document=apk, caption="🎉 5 Referral Complete!\n\n📥 আপনার Panel APK")
        return

    if query.data == "free_fire":
        await query.edit_message_text("🎮 Free Fire\n\nFree Fire সম্পর্কিত তথ্য ও feature।", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]]))
        return

    if query.data == "stats":
        count = get_referrals(user_id)
        status = "✅ Unlocked" if count >= REQUIRED_REFERRALS else "🔒 Locked"
        await query.edit_message_text(
            f"📊 My Stats\n\n🆔 User ID: {user_id}\n👥 Referral: {count}/{REQUIRED_REFERRALS}\n📥 Panel: {status}",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]])
        )
        return

    if query.data == "help":
        await query.edit_message_text(
            "ℹ️ Help\n\n1️⃣ Channel Join করুন\n2️⃣ Verify করুন\n3️⃣ Referral Link নিন\n4️⃣ ৫ জন নতুন User-কে Start করান\n5️⃣ ৫ Referral হলে Panel Unlock হবে।",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="back")]])
        )
        return

async def apk_command(update: Update, context):
    user_id = update.effective_user.id
    if user_id not in ADMIN_IDS:
        await update.message.reply_text("❌ Admin only.")
        return
    context.user_data["waiting_for_apk"] = True
    await update.message.reply_text("📥 এখন APK file হিসেবে পাঠাও।\n\nAPK পাঠালেই Bot সেট করে রাখবে।")

async def receive_apk(update: Update, context):
    user_id = update.effective_user.id
    if user_id not in ADMIN_IDS or not context.user_data.get("waiting_for_apk", False):
        return
    if not update.message.document:
        return

    file_id = update.message.document.file_id
    save_apk(file_id)
    context.user_data["waiting_for_apk"] = False
    await update.message.reply_text("✅ Panel APK Successfully Saved!\n\nএখন ৫ referral পূর্ণ হলে user APK পাবে।")

app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("apk", apk_command))
app.add_handler(CallbackQueryHandler(callback))
app.add_handler(MessageHandler(filters.Document.ALL, receive_apk))

class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length)
        json_data = json.loads(post_data.decode('utf-8'))

        update = Update.de_json(json_data, app.bot)

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(app.initialize())
        loop.run_until_complete(app.process_update(update))

        self.send_response(200)
        self.send_header('Content-type', 'text/plain')
        self.end_headers()
        self.wfile.write(b'OK')

    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-type', 'text/plain')
        self.end_headers()
        self.wfile.write(b'Webhook is Active!')
