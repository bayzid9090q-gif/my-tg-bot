Vercel Telegram Bot

Files:
- bot.py          -> তোমার মূল bot code
- api/webhook.py  -> Vercel webhook endpoint
- vercel.json     -> Vercel configuration
- requirements.txt

IMPORTANT:
1. bot.py-তে app.run_polling() অংশ Vercel webhook deployment-এর জন্য প্রয়োজন নেই।
   Import করার সময় main() চলবে না, কারণ নিচের guard আছে:
       if __name__ == "__main__":
           main()

2. Vercel Environment Variables:
   BOT_TOKEN = তোমার আসল BotFather token
   PRIVATE_CHANNEL_ID = তোমার private channel-এর numeric ID

3. Deploy হওয়ার পরে webhook URL হবে:
   https://YOUR-PROJECT.vercel.app/api/webhook

4. Telegram webhook সেট করতে:
   https://api.telegram.org/bot<YOUR_TOKEN>/setWebhook?url=https://YOUR-PROJECT.vercel.app/api/webhook

NOTE:
এই bot-এর SQLite database Vercel-এর serverless environment-এ স্থায়ী storage হিসেবে নির্ভরযোগ্য নয়।
Referral/APK data স্থায়ী রাখতে পরে external database (যেমন Supabase/Postgres) ব্যবহার করা উচিত।
