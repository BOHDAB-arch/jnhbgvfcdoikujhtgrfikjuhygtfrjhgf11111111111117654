import telebot
from telebot import types
import requests
import time
from datetime import datetime, timedelta
import logging

# Налаштування логування
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Токен бота
BOT_TOKEN = '8566528716:AAF5wUPkxzaqSTjAp7GQnS52w7NDP_qFUg4'

# ========== НАЛАШТУВАННЯ ДОСТУПУ ==========
ALLOWED_USERS = [
    1280247828,
    5254643087,
    8585989907,
    8459484659,
    8590894956,
    8357843038,
]

def is_user_allowed(user_id):
    return user_id in ALLOWED_USERS

def restricted_access(func):
    def wrapper(message, *args, **kwargs):
        user_id = message.from_user.id
        if not is_user_allowed(user_id):
            bot.send_message(
                message.chat.id,
                "❌ У вас немає доступу до цього бота!"
            )
            return
        return func(message, *args, **kwargs)
    return wrapper

bot = telebot.TeleBot(BOT_TOKEN)

# Дані в пам'яті
channels = {}
current_channel = None

def get_main_keyboard():
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    keyboard.add(
        types.KeyboardButton("🔗 СТВОРИТИ ПОСИЛАННЯ"),
        types.KeyboardButton("📋 КАНАЛИ")
    )
    return keyboard

@bot.message_handler(commands=['start'])
@restricted_access
def start(message):
    global current_channel
    
    welcome_text = "👋 Вітаю!\n\n"
    
    if not channels:
        welcome_text += "📭 У вас немає доданих каналів.\n"
        welcome_text += "Натисніть '📋 КАНАЛИ' щоб додати перший канал.\n\n"
    else:
        if current_channel and current_channel in channels:
            welcome_text += f"✅ Поточний канал: {channels[current_channel]['name']}\n"
        else:
            current_channel = list(channels.keys())[0]
            welcome_text += f"✅ Поточний канал: {channels[current_channel]['name']}\n"
    
    welcome_text += "\n🔹 СТВОРИТИ ПОСИЛАННЯ - створити нові запрошення\n"
    welcome_text += "🔹 КАНАЛИ - додати/змінити канал\n\n"
    welcome_text += "⏰ Термін дії: 8 днів\n"
    welcome_text += "📦 Всі посилання в одному повідомленні\n\n"
    welcome_text += "Оберіть дію нижче 👇"
    
    bot.send_message(message.chat.id, welcome_text, reply_markup=get_main_keyboard())

# ========== КЕРУВАННЯ КАНАЛАМИ ==========
@bot.message_handler(func=lambda message: message.text == "📋 КАНАЛИ")
@restricted_access
def manage_channels(message):
    global channels, current_channel
    
    if not channels:
        text = "📭 У вас немає доданих каналів.\n\nНатисніть '➕ Додати канал' щоб додати перший канал."
        keyboard = types.InlineKeyboardMarkup()
        keyboard.add(types.InlineKeyboardButton("➕ ДОДАТИ КАНАЛ", callback_data="add_channel"))
        bot.send_message(message.chat.id, text, reply_markup=keyboard)
        return
    
    text = "📋 МОЇ КАНАЛИ\n════════════\n\n"
    if current_channel and current_channel in channels:
        text += f"✅ ПОТОЧНИЙ: {channels[current_channel]['name']}\n\n"
    
    text += "📌 СПИСОК КАНАЛІВ:\n"
    for channel_id, channel_data in channels.items():
        mark = "✅ " if channel_id == current_channel else "• "
        text += f"{mark}{channel_data['name']}\n  └ Посилань: {len(channel_data['links'])}\n"
    
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    for channel_id, channel_data in channels.items():
        if channel_id != current_channel:
            keyboard.add(types.InlineKeyboardButton(
                text=f"📌 {channel_data['name']}",
                callback_data=f"select_{channel_id}"
            ))
    
    keyboard.add(
        types.InlineKeyboardButton("➕ ДОДАТИ КАНАЛ", callback_data="add_channel"),
        types.InlineKeyboardButton("❌ ВИДАЛИТИ КАНАЛ", callback_data="delete_channel")
    )
    
    bot.send_message(message.chat.id, text, reply_markup=keyboard)

# Додавання каналу
@bot.callback_query_handler(func=lambda call: call.data == "add_channel")
@restricted_access
def add_channel(call):
    msg = bot.send_message(
        call.from_user.id,
        "➕ ДОДАВАННЯ КАНАЛУ\n\nВведіть ID каналу:\nНаприклад: -1001234567890\n\n(або '0' для скасування)"
    )
    bot.register_next_step_handler(msg, process_channel_id)
    bot.answer_callback_query(call.id)

def process_channel_id(message):
    if message.text == '0':
        bot.send_message(message.chat.id, "❌ Операцію скасовано", reply_markup=get_main_keyboard())
        return
    
    channel_id = message.text.strip()
    
    if not channel_id.startswith('-100'):
        bot.send_message(
            message.chat.id,
            "❌ Невірний формат!\n\nID має починатися з -100\nНаприклад: -1001234567890"
        )
        return
    
    try:
        chat_info = bot.get_chat(channel_id)
        bot_member = bot.get_chat_member(channel_id, bot.get_me().id)
        
        if bot_member.status not in ['administrator', 'creator']:
            bot.send_message(
                message.chat.id,
                f"❌ Бот не є адміністратором каналу {chat_info.title}!"
            )
            return
        
        if not hasattr(bot_member, 'can_invite_users') or not bot_member.can_invite_users:
            bot.send_message(
                message.chat.id,
                f"❌ Бот не має права запрошувати!"
            )
            return
        
        msg = bot.send_message(
            message.chat.id,
            f"✅ Канал знайдено: {chat_info.title}\n\nВведіть назву для цього каналу:"
        )
        bot.register_next_step_handler(msg, process_channel_name, channel_id, chat_info.title)
        
    except Exception as e:
        bot.send_message(
            message.chat.id,
            f"❌ Помилка: {str(e)}"
        )

def process_channel_name(message, channel_id, original_name):
    global channels, current_channel
    
    channel_name = message.text.strip()
    if not channel_name or channel_name == '0':
        channel_name = original_name
    
    channels[channel_id] = {
        'name': channel_name,
        'links': []
    }
    
    if len(channels) == 1:
        current_channel = channel_id
    
    bot.send_message(
        message.chat.id,
        f"✅ Канал додано!\n\n📌 Назва: {channel_name}\n🆔 ID: {channel_id}",
        reply_markup=get_main_keyboard()
    )

@bot.callback_query_handler(func=lambda call: call.data.startswith("select_"))
@restricted_access
def select_channel(call):
    global current_channel
    channel_id = call.data.replace("select_", "")
    
    if channel_id in channels:
        current_channel = channel_id
        bot.answer_callback_query(call.id, f"✅ Поточний канал: {channels[channel_id]['name']}")
        bot.edit_message_text(f"✅ Поточний канал: {channels[channel_id]['name']}", call.from_user.id, call.message.message_id)

# ========== СТВОРЕННЯ ПОСИЛАНЬ ==========
@bot.message_handler(func=lambda message: message.text == "🔗 СТВОРИТИ ПОСИЛАННЯ")
@restricted_access
def create_link_start(message):
    global current_channel
    
    if not channels:
        bot.send_message(
            message.chat.id,
            "❌ Немає каналів!\n\nСпочатку додайте канал через '📋 КАНАЛИ'",
            reply_markup=get_main_keyboard()
        )
        return
    
    if not current_channel or current_channel not in channels:
        current_channel = list(channels.keys())[0]
    
    msg = bot.send_message(
        message.chat.id,
        f"📌 Канал: {channels[current_channel]['name']}\n\n"
        f"🔗 Скільки посилань створити?\n"
        f"Напишіть число (наприклад: 50)\n"
        f"Або '0' для скасування\n\n"
        f"⏰ Термін дії: 8 ДНІВ (налаштовано автоматично)"
    )
    bot.register_next_step_handler(msg, process_link_count)

def process_link_count(message):
    global current_channel, link_count
    
    if message.text == '0':
        bot.send_message(message.chat.id, "❌ Операцію скасовано", reply_markup=get_main_keyboard())
        return
    
    try:
        link_count = int(message.text)
        if link_count <= 0 or link_count > 500:
            bot.send_message(message.chat.id, "❌ Введіть число від 1 до 500", reply_markup=get_main_keyboard())
            return
        
        msg = bot.send_message(
            message.chat.id,
            f"✅ Буде створено {link_count} посилань\n\n"
            f"📝 Введіть назву для посилань:\n"
            f"Наприклад: ччч\n\n"
            f"Тоді посилання будуть:\n"
            f"ччч 1\n"
            f"ччч 2\n"
            f"ччч 3\n"
            f"... і так далі\n\n"
            f"Або '0' для скасування"
        )
        bot.register_next_step_handler(msg, process_link_name)
        
    except ValueError:
        bot.send_message(message.chat.id, "❌ Введіть число!", reply_markup=get_main_keyboard())

def process_link_name(message):
    global current_channel, link_count, link_base_name
    
    if message.text == '0':
        bot.send_message(message.chat.id, "❌ Операцію скасовано", reply_markup=get_main_keyboard())
        return
    
    link_base_name = message.text.strip()
    
    if not link_base_name:
        bot.send_message(message.chat.id, "❌ Назва не може бути порожньою!", reply_markup=get_main_keyboard())
        return
    
    # Повідомлення про початок
    status_msg = bot.send_message(
        message.chat.id,
        f"⏳ Створюю {link_count} посилань...\n\n"
        f"📝 Назва: {link_base_name}\n"
        f"⏰ Термін дії: 8 днів\n"
        f"⏱ Орієнтовний час: {link_count * 3} секунд\n\n"
        f"⚠️ Telegram має ліміт 20 посилань на хвилину,\n"
        f"тому створення може зайняти більше часу.\n\n"
        f"📦 Всі посилання в одному повідомленні"
    )
    
    created_links = []
    channel_data = channels[current_channel]
    
    # Визначаємо початковий номер
    existing_numbers = []
    for link in channel_data['links']:
        try:
            # Спробуємо витягнути номер з назви
            name_parts = link['name'].split()
            if len(name_parts) > 1 and name_parts[-1].isdigit():
                existing_numbers.append(int(name_parts[-1]))
        except:
            pass
    
    start_number = max(existing_numbers) + 1 if existing_numbers else 1
    
    # Створюємо по 5 посилань з паузою
    batch_size = 5
    batches = (link_count + batch_size - 1) // batch_size
    
    for batch in range(batches):
        start_idx = batch * batch_size
        end_idx = min(start_idx + batch_size, link_count)
        
        # Оновлюємо статус
        bot.edit_message_text(
            f"⏳ Створюю посилання...\n"
            f"📊 Прогрес: {start_idx}/{link_count}\n"
            f"📦 Партія {batch + 1} з {batches}\n"
            f"⏱ Створюю {end_idx - start_idx} посилань...\n"
            f"⏰ Термін: 8 днів",
            message.chat.id,
            status_msg.message_id
        )
        
        for i in range(start_idx, end_idx):
            try:
                link_number = start_number + i
                
                # Формуємо назву: "ччч 1", "ччч 2", "ччч 3"...
                full_name = f"{link_base_name} {link_number}"
                
                # Розраховуємо дату закінчення через 8 днів
                expire_date = int((datetime.now() + timedelta(days=8)).timestamp())
                
                url = f"https://api.telegram.org/bot{BOT_TOKEN}/createChatInviteLink"
                data = {
                    "chat_id": int(current_channel),
                    "member_limit": 0,
                    "name": full_name,
                    "expire_date": expire_date  # ← ОТУТ! Ставимо термін 8 днів
                }
                
                response = requests.post(url, data=data).json()
                
                if response.get("ok"):
                    link = response["result"]["invite_link"]
                    
                    link_data = {
                        'link': link,
                        'name': full_name,
                        'number': link_number,
                        'created_at': datetime.now().strftime('%d.%m.%Y %H:%M')
                    }
                    
                    channel_data['links'].append(link_data)
                    created_links.append(link_data)
                    
                    logger.info(f"✅ Створено: {full_name} (термін 8 днів)")
                    
                else:
                    logger.error(f"❌ Помилка: {response}")
                    # Якщо помилка 429, чекаємо довше
                    if response.get('error_code') == 429:
                        retry_after = response.get('parameters', {}).get('retry_after', 30)
                        logger.info(f"⏱ Чекаю {retry_after} секунд...")
                        time.sleep(retry_after)
                    
            except Exception as e:
                logger.error(f"❌ Помилка: {e}")
            
            # Чекаємо між кожним запитом
            time.sleep(3)
        
        # Пауза між партіями
        if batch < batches - 1:
            wait_time = 20
            logger.info(f"⏱ Пауза {wait_time} секунд між партіями...")
            time.sleep(wait_time)
    
    if created_links:
        # Видаляємо статусне повідомлення
        bot.delete_message(message.chat.id, status_msg.message_id)
        
        # Розраховуємо дату видалення
        delete_date = (datetime.now() + timedelta(days=8)).strftime('%d.%m.%Y %H:%M')
        
        # Відправляємо ВСІ ПОСИЛАННЯ В ОДНОМУ ПОВІДОМЛЕННІ
        all_links_text = f"🔗 ВСІ ПОСИЛАННЯ ({len(created_links)} шт)\n"
        all_links_text += f"📝 Назва: {link_base_name}\n"
        all_links_text += f"📌 Канал: {channel_data['name']}\n"
        all_links_text += f"⏰ ТЕРМІН ДІЇ: 8 ДНІВ (до {delete_date})\n"
        all_links_text += "══════════════════════════\n\n"
        
        for link_data in created_links:
            all_links_text += f"📌 {link_data['name']}\n"
            all_links_text += f"🔗 {link_data['link']}\n\n"
        
        # Якщо повідомлення занадто довге
        if len(all_links_text) > 4000:
            parts = []
            current_part = f"🔗 ПОСИЛАННЯ (частина 1)\n{link_base_name}\n⏰ Термін: 8 днів\n══════════════════════════\n\n"
            
            for i, link_data in enumerate(created_links, 1):
                link_text = f"📌 {link_data['name']}\n{link_data['link']}\n\n"
                if len(current_part) + len(link_text) > 4000:
                    parts.append(current_part)
                    current_part = f"🔗 ПОСИЛАННЯ (частина {len(parts)+1})\n{link_base_name}\n⏰ Термін: 8 днів\n══════════════════════════\n\n"
                current_part += link_text
            
            if current_part:
                parts.append(current_part)
            
            for i, part in enumerate(parts, 1):
                bot.send_message(message.chat.id, part)
                time.sleep(1)
        else:
            bot.send_message(message.chat.id, all_links_text)
        
        # Статистика
        stats_text = f"📊 СТАТИСТИКА:\n\n"
        stats_text += f"📝 Назва: {link_base_name}\n"
        stats_text += f"🔗 Створено: {len(created_links)} посилань\n"
        stats_text += f"📌 Всього в каналі: {len(channel_data['links'])}\n"
        stats_text += f"⏰ Термін дії: 8 днів\n"
        stats_text += f"📅 Дійсні до: {delete_date}\n"
        stats_text += f"🕒 {datetime.now().strftime('%d.%m.%Y %H:%M')}"
        
        bot.send_message(message.chat.id, stats_text)
        
    else:
        bot.edit_message_text(
            "❌ Не вдалося створити жодного посилання!",
            message.chat.id,
            status_msg.message_id
        )

# Запуск бота
if __name__ == '__main__':
    print("=" * 60)
    print("🚀 БОТ ЗАПУЩЕНО!")
    print("=" * 60)
    print("📌 ДОЗВОЛЕНІ КОРИСТУВАЧІ:")
    for i, user_id in enumerate(ALLOWED_USERS, 1):
        print(f"{i}. ID: {user_id}")
    print("=" * 60)
    print("✅ ТЕРМІН ДІЇ: 8 ДНІВ")
    print("   Бот автоматично ставить expire_date = 8 днів")
    print("   Telegram покаже '8 days left'")
    print("=" * 60)
    
    bot.remove_webhook()
    print("🔄 Бот запускається...")
    bot.infinity_polling(timeout=60, long_polling_timeout=60)