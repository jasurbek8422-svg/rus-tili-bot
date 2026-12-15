
import os, re, random, threading, telebot
from flask import Flask
from telebot import types

TOKEN = "9263999766:AAGrfk0fx-aSDw7f15gFCAS2i4La4b7aCOw"
VAQT_SONIYA = 30

bot = telebot.TeleBot(TOKEN)
app = Flask(__name__)

@app.route('/')
def home():
    return "Rus tili 341 Quiz Bot 24/7 ishlayapti!"

with open("rus_tili_341.txt", "r", encoding="utf-8") as f:
    raw_text = f.read()

# Har bir savol va 4 ta variantni o'qish (1-variant doim to'g'ri javob, lekin aralashtirib beriladi)
blocks = re.split(r'\n(?=\d+\.)', raw_text.strip())
all_tests = []
for b in blocks:
    lines = [x.strip() for x in b.replace('\t', '\n').split('\n') if x.strip()]
    if len(lines) >= 5:
        q_text = lines[0][:240]
        correct_opt = lines[1][:95]
        opts = [lines[1][:95], lines[2][:95], lines[3][:95], lines[4][:95]]
        random.shuffle(opts)
        ans_idx = opts.index(correct_opt)
        all_tests.append({
            "q": q_text,
            "opts": opts,
            "ans": ans_idx
        })

user_sessions = {}

def main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("🎲 Tasodifiy 25 ta test", "📚 Bo'limlar (50 tadan)")
    return markup

def pause_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("▶️ Davom ettirish", "🛑 Testni to'xtatish")
    return markup

def stop_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("🛑 Testni to'xtatish")
    return markup

def clear_session(chat_id):
    old = user_sessions.pop(chat_id, None)
    if old and old.get("timer"):
        old["timer"].cancel()

@bot.message_handler(commands=['start'])
def start(message):
    clear_session(message.chat.id)
    bot.send_message(
        message.chat.id,
        f"Assalomu alaykum! Rus tili bazasida jami {len(all_tests)} ta test bor.\n⏱ Har bir savolga {VAQT_SONIYA} soniya vaqt beriladi.",
        reply_markup=main_menu()
    )

@bot.message_handler(func=lambda m: m.text == "▶️ Davom ettirish")
def resume_quiz(message):
    chat_id = message.chat.id
    session = user_sessions.get(chat_id)
    if session and not session.get("active"):
        session["active"] = True
        session["missed"] = 0
        bot.send_message(chat_id, "▶️ Test to'xtagan joyidan davom etmoqda...", reply_markup=stop_menu())
        send_next_poll(chat_id)
    else:
        bot.send_message(chat_id, "Davom ettirish uchun to'xtab qolgan test yo'q.", reply_markup=main_menu())

@bot.message_handler(func=lambda m: m.text == "🛑 Testni to'xtatish")
def stop_quiz(message):
    chat_id = message.chat.id
    session = user_sessions.get(chat_id)
    if session:
        score = session["score"]
        answered = session["idx"]
        clear_session(chat_id)
        bot.send_message(
            chat_id,
            f"🛑 Test to'xtatildi!\n📊 Natija: {answered} ta savoldan {score} tasi to'g'ri.",
            reply_markup=main_menu()
        )
    else:
        bot.send_message(chat_id, "Hozir faol test yo'q.", reply_markup=main_menu())

@bot.message_handler(func=lambda m: m.text == "🎲 Tasodifiy 25 ta test")
def random_quiz(message):
    chat_id = message.chat.id
    clear_session(chat_id)
    selected = random.sample(all_tests, min(25, len(all_tests)))
    user_sessions[chat_id] = {"tests": selected, "idx": 0, "score": 0, "timer": None, "active": True, "missed": 0}
    bot.send_message(chat_id, f"🚀 Test boshlandi! Har bir savolga {VAQT_SONIYA} soniya vaqt.", reply_markup=stop_menu())
    send_next_poll(chat_id)

@bot.message_handler(func=lambda m: m.text == "📚 Bo'limlar (50 tadan)")
def sections(message):
    clear_session(message.chat.id)
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = []
    for i in range(0, len(all_tests), 50):
        end = min(i + 50, len(all_tests))
        buttons.append(types.InlineKeyboardButton(f"{i+1}-{end}", callback_data=f"sec_{i}_{end}"))
    markup.add(*buttons)
    bot.send_message(message.chat.id, "Qaysi bo'limni ishlaysiz?", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("sec_"))
def start_section(call):
    chat_id = call.message.chat.id
    clear_session(chat_id)
    _, s, e = call.data.split("_")
    s, e = int(s), int(e)
    selected = all_tests[s:e]
    user_sessions[chat_id] = {"tests": selected, "idx": 0, "score": 0, "timer": None, "active": True, "missed": 0}
    bot.answer_callback_query(call.id)
    bot.send_message(chat_id, f"🚀 {s+1}-{e} bo'lim boshlandi! ({VAQT_SONIYA} soniya)", reply_markup=stop_menu())
    send_next_poll(chat_id)

def on_timeout(chat_id, expected_idx):
    session = user_sessions.get(chat_id)
    if session and session.get("active") and session["idx"] == expected_idx:
        session["missed"] = session.get("missed", 0) + 1
        session["idx"] += 1

        if session["missed"] >= 2 or session["idx"] >= len(session["tests"]):
            session["active"] = False
            bot.send_message(
                chat_id,
                "⏸ Testdan chiqib ketganingiz sababli avtomatik to'xtatildi.\nQayta kirganingizda davom ettirish uchun pastdagi tugmani bosing:",
                reply_markup=pause_menu()
            )
            return

        bot.send_message(chat_id, "⏰ Vaqt tugadi! Keyingi savol:")
        send_next_poll(chat_id)

def send_next_poll(chat_id):
    session = user_sessions.get(chat_id)
    if not session or not session.get("active"):
        return
    if session.get("timer"):
        session["timer"].cancel()

    idx = session["idx"]
    if idx >= len(session["tests"]):
        total = len(session["tests"])
        score = session["score"]
        clear_session(chat_id)
        bot.send_message(chat_id, f"🏁 Test tugadi!\n✅ To'g'ri javoblar: {score} / {total}", reply_markup=main_menu())
        return

    item = session["tests"][idx]
    msg = bot.send_poll(
        chat_id=chat_id,
        question=f"[{idx+1}/{len(session['tests'])}] {item['q']}"[:255],
        options=item["opts"],
        type="quiz",
        correct_option_id=item["ans"],
        open_period=VAQT_SONIYA,
        is_anonymous=False
    )
    session["poll_id"] = msg.poll.id
    session["correct"] = item["ans"]

    t = threading.Timer(VAQT_SONIYA + 1, on_timeout, args=[chat_id, idx])
    t.start()
    session["timer"] = t

@bot.poll_answer_handler()
def handle_poll_answer(poll_answer):
    chat_id = poll_answer.user.id
    session = user_sessions.get(chat_id)
    if session and session.get("active") and poll_answer.poll_id == session.get("poll_id"):
        if session.get("timer"):
            session["timer"].cancel()
        session["missed"] = 0
        if poll_answer.option_ids and poll_answer.option_ids[0] == session["correct"]:
            session["score"] += 1
        session["idx"] += 1
        send_next_poll(chat_id)

def run_bot():
    while True:
        try:
            bot.infinity_polling(timeout=60, long_polling_timeout=60, skip_pending=True)
        except Exception:
            pass


if __name__ == "__main__":
    threading.Thread(target=run_bot).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
