import os
import time
import telebot

NOTIF_BOT_TOKEN = os.getenv(
    "NOTIF_BOT_TOKEN", "9180477328:AAFMbhnojqkzs-rH41HVm4VuvUp5zvjD67c"
)
ADMIN_CHAT_ID = int(os.getenv("ADMIN_CHAT_ID", "8968833326"))

bot = telebot.TeleBot(NOTIF_BOT_TOKEN, threaded=False)


@bot.message_handler(commands=["start", "menu", "status"])
def on_start(message):
    try:
        if not message.from_user:
            return
        if message.from_user.id != ADMIN_CHAT_ID:
            bot.send_message(
                message.chat.id,
                "🔔 <b>Notif WD &amp; Referral EZZ CUAN</b>\n\n"
                "Bot ini khusus digunakan untuk menerima notifikasi sistem.",
                parse_mode="HTML",
            )
            return

        bot.send_message(
            message.chat.id,
            "🔔 <b>Notif WD &amp; Referral EZZ CUAN Aktif</b>\n\n"
            "Notifikasi referral baru dan permintaan withdraw dari bot utama "
            "akan dikirim otomatis ke chat ini selama bot utama berjalan.",
            parse_mode="HTML",
        )
    except Exception as e:
        print(f"[ERROR] on_start notif bot: {e}")


if __name__ == "__main__":
    print("Bot notifikasi berjalan...")
    while True:
        try:
            bot.infinity_polling(skip_pending=True, timeout=25, long_polling_timeout=25)
        except Exception as e:
            print(f"[POLLING ERROR] Notif bot restart dalam 5 detik: {e}")
            time.sleep(5)
