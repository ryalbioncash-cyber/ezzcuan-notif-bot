import json
import os
import threading
import time
import telebot

try:
    import redis
except ImportError:
    redis = None

BOT_TOKEN = os.getenv("BOT_TOKEN", "9066834075:AAG353wpbmVQ5hagXeTtwpKovKEgSJl1KvM")
ADMIN_ID = int(os.getenv("ADMIN_ID", "8968833326"))
TARGET_CHAT_ID = int(os.getenv("TARGET_CHAT_ID", str(ADMIN_ID)))
BOT_USERNAME = os.getenv("BOT_USERNAME", "infonotifwd_bot")
REDIS_URL = (os.getenv("REDIS_URL") or os.getenv("REDIS_PRIVATE_URL") or "").strip()
REDIS_JOINED_KEY = "ezzcuan:joined_users"

WD_STATE_FILE = "wd_pending.json"
JOINED_USERS_FILE = "joined_users.json"
WD_DELAY_SECONDS = 300

bot = telebot.TeleBot(BOT_TOKEN)
file_lock = threading.Lock()
redis_client = None

if redis is None:
    print("[NOTIF-BOT] WARNING: Library 'redis' belum terinstall! Tambahkan 'redis' ke requirements.txt.")
elif not REDIS_URL:
    print("[NOTIF-BOT] WARNING: REDIS_URL kosong / tidak ditemukan di environment variables.")
else:
    try:
        redis_client = redis.from_url(REDIS_URL, decode_responses=True, socket_connect_timeout=5)
        redis_client.ping()
        print("[NOTIF-BOT] OK: Terhubung ke Redis!")
    except Exception as e:
        print(f"[NOTIF-BOT] ERROR koneksi Redis: {e}")
        redis_client = None


def load_json_list(filepath):
    with file_lock:
        if not os.path.exists(filepath):
            return []
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []


def save_json_list(filepath, data):
    with file_lock:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)


def mark_user_joined(user_id):
    uid_str = str(user_id).strip()
    if not uid_str:
        return

    if redis_client is not None:
        try:
            added = redis_client.sadd(REDIS_JOINED_KEY, uid_str)
            total = redis_client.scard(REDIS_JOINED_KEY)
            print(f"[NOTIF-BOT] Redis SADD user_id={uid_str} (added={added}, total={total})")
        except Exception as e:
            print(f"[NOTIF-BOT] ERROR SADD Redis untuk {uid_str}: {e}")
    else:
        print(f"[NOTIF-BOT] Redis tidak aktif saat user_id={uid_str} /start")

    with file_lock:
        users = set()
        if os.path.exists(JOINED_USERS_FILE):
            try:
                with open(JOINED_USERS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        users = set(str(x).strip() for x in data)
            except Exception:
                users = set()

        if uid_str not in users:
            users.add(uid_str)
            with open(JOINED_USERS_FILE, "w", encoding="utf-8") as f:
                json.dump(sorted(users), f, ensure_ascii=False, indent=2)


def format_rupiah(nominal_raw):
    digits = "".join(ch for ch in str(nominal_raw) if ch.isdigit())
    if not digits:
        return str(nominal_raw)
    return "Rp " + f"{int(digits):,}".replace(",", ".")


def build_referral_text(user_name, user_id, referrer_id, bonus_raw):
    return (
        "🎉 *REFERRAL BARU MASUK!*\n\n"
        f"👤 *User Baru:* {user_name} (`{user_id}`)\n"
        f"👥 *Diundang Oleh:* `{referrer_id}`\n"
        f"💰 *Bonus Diberikan:* {format_rupiah(bonus_raw)}"
    )


def build_wd_text(status, wd_id, user_id, nominal_raw, method, account):
    badge = "⏳ *PENDING*" if status == "PENDING" else "✅ *SUCCESSFUL*"
    return (
        f"💸 *NOTIFIKASI WITHDRAWAL ({badge})*\n\n"
        f"🔖 *ID WD:* `{wd_id}`\n"
        f"👤 *User ID:* `{user_id}`\n"
        f"💰 *Nominal:* {format_rupiah(nominal_raw)}\n"
        f"🏦 *Metode:* {method}\n"
        f"📱 *Tujuan:* `{account}`"
    )


def wd_worker_loop():
    while True:
        try:
            now = time.time()
            queue = load_json_list(WD_STATE_FILE)
            changed = False
            remaining = []

            for item in queue:
                if now >= item.get("complete_at", 0):
                    chat_id = item.get("chat_id", TARGET_CHAT_ID)
                    msg_id = item.get("message_id")
                    updated_text = build_wd_text(
                        status="SUCCESSFUL",
                        wd_id=item["wd_id"],
                        user_id=item["user_id"],
                        nominal_raw=item["nominal"],
                        method=item["method"],
                        account=item["account"],
                    )
                    try:
                        if msg_id:
                            bot.edit_message_text(
                                updated_text,
                                chat_id=chat_id,
                                message_id=msg_id,
                                parse_mode="Markdown",
                            )
                        else:
                            bot.send_message(chat_id, updated_text, parse_mode="Markdown")
                    except Exception as e:
                        print(f"Gagal update status WD {item.get('wd_id')}: {e}")
                    changed = True
                else:
                    remaining.append(item)

            if changed:
                save_json_list(WD_STATE_FILE, remaining)
        except Exception as e:
            print(f"Error di wd_worker_loop: {e}")

        time.sleep(5)


@bot.message_handler(commands=["start"])
def handle_start(message):
    mark_user_joined(message.from_user.id)
    bot.reply_to(
        message,
        "Selamat datang di *Info Notif EZZ CUAN*.\n\n"
        "Status akun Anda sudah tercatat di bot info notif. "
        "Bot ini menyajikan notifikasi referral masuk dan pembaruan status withdrawal (PENDING ke SUCCESSFUL) secara otomatis.",
        parse_mode="Markdown",
    )


@bot.message_handler(commands=["testreff"])
def handle_test_reff(message):
    if message.from_user.id != ADMIN_ID:
        return

    parts = message.text.split()
    if len(parts) < 5:
        bot.reply_to(
            message,
            "Format: `/testreff ca 8858808270 8968833326 5000`",
            parse_mode="Markdown",
        )
        return

    _, user_name, user_id, referrer_id, bonus_raw = parts[:5]
    text = build_referral_text(user_name, user_id, referrer_id, bonus_raw)
    bot.send_message(TARGET_CHAT_ID, text, parse_mode="Markdown")
    if message.chat.id != TARGET_CHAT_ID:
        bot.reply_to(message, "Notifikasi referral uji coba terkirim.")


@bot.message_handler(commands=["testwd"])
def handle_test_wd(message):
    if message.from_user.id != ADMIN_ID:
        return

    parts = message.text.split()
    if len(parts) < 6:
        bot.reply_to(
            message,
            "Format: `/testwd #9621 8776876228 50000 DANA 081355555816`",
            parse_mode="Markdown",
        )
        return

    _, wd_id, user_id, nominal_raw, method, account = parts[:6]
    pending_text = build_wd_text("PENDING", wd_id, user_id, nominal_raw, method, account)
    sent = bot.send_message(TARGET_CHAT_ID, pending_text, parse_mode="Markdown")

    queue = load_json_list(WD_STATE_FILE)
    queue.append(
        {
            "wd_id": wd_id,
            "user_id": user_id,
            "nominal": nominal_raw,
            "method": method,
            "account": account,
            "chat_id": sent.chat.id,
            "message_id": sent.message_id,
            "complete_at": time.time() + WD_DELAY_SECONDS,
        }
    )
    save_json_list(WD_STATE_FILE, queue)

    if message.chat.id != TARGET_CHAT_ID:
        bot.reply_to(
            message,
            f"WD `{wd_id}` masuk antrean PENDING dan akan berubah menjadi SUCCESSFUL dalam 5 menit.",
            parse_mode="Markdown",
        )


if __name__ == "__main__":
    worker = threading.Thread(target=wd_worker_loop, daemon=True)
    worker.start()
    print("Bot notifikasi EZZ CUAN berjalan...")
    bot.infinity_polling(skip_pending=True, timeout=30, long_polling_timeout=30)
