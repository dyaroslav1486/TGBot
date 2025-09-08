import telebot
from telebot import types
import psycopg2
import random

base_words = {
    'курица': 'chicken', 'семья': 'family', 'лошадь': 'horse', 'книга': 'book',
    'ручка': 'pen', 'телефон': 'phone', 'наука': 'science', 'рука': 'hand',
    'яблоко': 'apple', 'мечта': 'dream'
}

conn = psycopg2.connect(
    dbname="",
    user="",
    password="",
    host="",
    port=""
)
cursor = conn.cursor()

token = ""
bot = telebot.TeleBot(token)

current_words = {}

def return_user_id(message):
    username = message.from_user.username or message.from_user.first_name
    cursor.execute("SELECT user_id FROM users WHERE username = %s", (username,))
    user_id = cursor.fetchone()
    if user_id is None:
        cursor.execute("INSERT INTO users (username) VALUES (%s) RETURNING user_id", (username,))
        user_id = cursor.fetchone()
        conn.commit()
    return int(user_id[0])

def get_main_keyboard():
    markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    markup.add(
        types.KeyboardButton('/cards'),
        types.KeyboardButton('Добавить слово'),
        types.KeyboardButton('Удалить слово')
    )
    return markup

@bot.message_handler(commands=['start'])
def send_welcome(message):
    bot.reply_to(message, 'Привет! Я бот для тренировки слов, созданный Дедюхиным Ярославом в рамках курса Нетологии')
    user_id = return_user_id(message)
    for word, translation in base_words.items():
        cursor.execute("INSERT INTO words (word_text, translation) VALUES (%s, %s) ON CONFLICT (word_text) DO NOTHING",
                       (word, translation))
        cursor.execute("SELECT word_id FROM words WHERE word_text = %s", (word,))
        word_id = cursor.fetchone()[0]
        cursor.execute(
            "INSERT INTO user_words (user_id, word_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (user_id, word_id)
        )
    conn.commit()
    bot.send_message(message.chat.id, 'Нажми кнопку /cards чтобы начать', reply_markup=get_main_keyboard())

@bot.message_handler(commands=['help'])
def send_help(message):
    bot.send_message(message.chat.id, 'Используй кнопки для работы со словами.', reply_markup=get_main_keyboard())

def send_new_card(chat_id, user_id):
    cursor.execute("""
        SELECT w.word_text, w.translation
        FROM words w
        JOIN user_words uw ON w.word_id = uw.word_id
        WHERE uw.user_id = %s
    """, (user_id,))
    user_words = cursor.fetchall()
    if not user_words:
        bot.send_message(chat_id, 'У вас нет слов. Сначала добавьте слова.', reply_markup=get_main_keyboard())
        return
    random.shuffle(user_words)
    rus_word, correct_translation = user_words[0]
    other_words = [tr for _, tr in user_words[1:4]]
    options = [correct_translation] + other_words
    random.shuffle(options)
    markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    markup.add(*[types.KeyboardButton(option) for option in options])
    current_words[chat_id] = (rus_word, correct_translation)
    bot.send_message(chat_id, f'Как переводится слово "{rus_word}"?', reply_markup=markup)

@bot.message_handler(commands=['cards'])
def start_cards(message):
    user_id = return_user_id(message)
    send_new_card(message.chat.id, user_id)

@bot.message_handler(func=lambda message: True)
def handle_text(message):
    chat_id = message.chat.id
    user_id = return_user_id(message)
    text = message.text.strip()
    if text == 'Добавить слово':
        bot.send_message(chat_id, 'Отправьте слово и перевод через двоеточие, например: кошка:cat')
        bot.register_next_step_handler(message, add_word)
        return
    elif text == 'Удалить слово':
        bot.send_message(chat_id, 'Введите слово для удаления:')
        bot.register_next_step_handler(message, delete_word)
        return
    elif chat_id in current_words:
        rus_word, correct_translation = current_words[chat_id]
        if text.lower() == correct_translation.lower():
            bot.send_message(chat_id, 'Верно!', reply_markup=get_main_keyboard())
        else:
            bot.send_message(chat_id, f'Неверно. Правильный ответ: {correct_translation}', reply_markup=get_main_keyboard())
        send_new_card(chat_id, user_id)

def add_word(message):
    chat_id = message.chat.id
    user_id = return_user_id(message)
    try:
        word, translation = map(str.strip, message.text.split(':'))
    except:
        bot.send_message(chat_id, 'Неправильный формат. Попробуйте снова.', reply_markup=get_main_keyboard())
        return
    cursor.execute("INSERT INTO words (word_text, translation) VALUES (%s, %s) ON CONFLICT (word_text) DO NOTHING",
                   (word, translation))
    cursor.execute("SELECT word_id FROM words WHERE word_text = %s", (word,))
    word_id = cursor.fetchone()[0]
    cursor.execute("INSERT INTO user_words (user_id, word_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                   (user_id, word_id))
    conn.commit()
    bot.send_message(chat_id, f'Слово "{word}" добавлено.', reply_markup=get_main_keyboard())

def delete_word(message):
    chat_id = message.chat.id
    user_id = return_user_id(message)
    word = message.text.strip()
    cursor.execute("SELECT word_id FROM words WHERE word_text = %s", (word,))
    result = cursor.fetchone()
    if result:
        word_id = result[0]
        cursor.execute("DELETE FROM user_words WHERE user_id = %s AND word_id = %s", (user_id, word_id))
        conn.commit()
        bot.send_message(chat_id, f'Слово "{word}" удалено.', reply_markup=get_main_keyboard())
    else:
        bot.send_message(chat_id, f'Слово "{word}" не найдено.', reply_markup=get_main_keyboard())

if __name__ == '__main__':
    print("Bot is running...")
    bot.polling()
