import os
# Устанавливаем прокси через переменные окружения (httpx подхватит их автоматически)
os.environ["HTTP_PROXY"] = "http://38.127.179.39:37234"
os.environ["HTTPS_PROXY"] = "http://38.127.179.39:37234"

import logging
import json
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters

# ===== ВАШИ ДАННЫЕ =====
TOKEN = "8849419018:AAEid9kHfuCF2kHFO4ST0vFAzmm806faofk"
ADMIN_IDS = [939327230]
CHAT_ID = -5381676821
DATA_FILE = "grams_data.json"
LOG_FILE = "bot.log"

# ===== ЛОГИРОВАНИЕ =====
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler(LOG_FILE, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class GramsBot:
    def __init__(self):
        self.data_file = DATA_FILE
        self.grams_data = self.load_data()
        self.admin_ids = ADMIN_IDS
        self.chat_id = CHAT_ID

    def load_data(self):
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Ошибка загрузки данных: {e}")
        return {"скумбрия": [], "стриплойн": []}

    def save_data(self):
        try:
            with open(self.data_file, "w", encoding="utf-8") as f:
                json.dump(self.grams_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Ошибка сохранения: {e}")

    def get_main_keyboard(self):
        keyboard = [
            [InlineKeyboardButton("📋 Посмотреть доступные веса", callback_data="view")],
            [InlineKeyboardButton("🛒 Заказать блюдо", callback_data="order")],
            [InlineKeyboardButton("🔍 Проверить наличие", callback_data="check")],
            [InlineKeyboardButton("➕ Добавить граммовки (админ)", callback_data="add")],
            [InlineKeyboardButton("🗑 Очистить всё (админ)", callback_data="clear")],
        ]
        return InlineKeyboardMarkup(keyboard)

    def get_dish_keyboard(self, action):
        keyboard = [
            [InlineKeyboardButton("Скумбрия", callback_data=f"{action}_скумбрия")],
            [InlineKeyboardButton("Стриплойн", callback_data=f"{action}_стриплойн")],
            [InlineKeyboardButton("🔙 Назад", callback_data="main")]
        ]
        return InlineKeyboardMarkup(keyboard)

    def get_weight_keyboard(self, dish):
        weights = self.grams_data.get(dish, [])
        if not weights:
            return None
        keyboard = []
        for w in weights:
            keyboard.append([InlineKeyboardButton(f"{w}г", callback_data=f"order_confirm_{dish}_{w}")])
        keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="main")])
        return InlineKeyboardMarkup(keyboard)

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        logger.info(f"Пользователь {update.effective_user.id} запустил бота")
        await update.message.reply_text(
            "👋 Добро пожаловать! Я бот для учёта граммовок.\n"
            "Используйте кнопки ниже для работы.",
            reply_markup=self.get_main_keyboard()
        )

    async def button_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        data = query.data
        user_id = update.effective_user.id
        logger.info(f"Callback: {data} от {user_id}")

        if data == "main":
            await query.edit_message_text("Главное меню:", reply_markup=self.get_main_keyboard())
            return

        if data == "add":
            if user_id not in self.admin_ids:
                await query.edit_message_text("⛔ У вас нет прав.", reply_markup=self.get_main_keyboard())
                return
            await query.edit_message_text(
                "Введите граммовки в формате:\n\n"
                "<блюдо> <вес1>, <вес2>, ...\n\n"
                "Пример: скумбрия 150, 200, 180\n"
                "Доступные блюда: скумбрия, стриплойн",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Отмена", callback_data="main")]])
            )
            context.user_data['waiting_for_add'] = True
            return

        if data == "clear":
            if user_id not in self.admin_ids:
                await query.edit_message_text("⛔ У вас нет прав.", reply_markup=self.get_main_keyboard())
                return
            self.grams_data = {"скумбрия": [], "стриплойн": []}
            self.save_data()
            await query.edit_message_text("🗑 Все граммовки очищены.", reply_markup=self.get_main_keyboard())
            return

        parts = data.split('_', 1)
        if len(parts) != 2:
            await query.edit_message_text("Ошибка.", reply_markup=self.get_main_keyboard())
            return
        action, dish = parts
        dish = dish.lower()
        if dish not in self.grams_data:
            await query.edit_message_text("❌ Неизвестное блюдо.", reply_markup=self.get_main_keyboard())
            return

        if action == "view":
            weights = self.grams_data[dish]
            text = f"🍽 Доступные веса для {dish}:\n" + (", ".join(f"{w}г" for w in weights) if weights else "нет")
            await query.edit_message_text(text, reply_markup=self.get_dish_keyboard("view"))
            return

        if action == "order":
            weights = self.grams_data[dish]
            if not weights:
                await query.edit_message_text(f"😕 Для {dish} нет доступных весов.", reply_markup=self.get_dish_keyboard("order"))
                return
            await query.edit_message_text(f"Выберите вес для заказа {dish}:", reply_markup=self.get_weight_keyboard(dish))
            return

        if action == "check":
            weights = self.grams_data[dish]
            if not weights:
                text = f"😕 Для {dish} нет доступных весов."
            else:
                lines = [f"{w}г – ✅ есть" for w in weights]
                text = f"🔍 Проверка наличия для {dish}:\n" + "\n".join(lines) + \
                       "\n\n(Если вес не отображается – он уже заказан)"
            await query.edit_message_text(text, reply_markup=self.get_dish_keyboard("check"))
            return

        if data.startswith("order_confirm_"):
            _, dish, weight_str = data.split('_', 2)
            try:
                weight = int(weight_str)
            except ValueError:
                await query.edit_message_text("❌ Неверный вес.", reply_markup=self.get_main_keyboard())
                return
            dish = dish.lower()
            if dish not in self.grams_data or weight not in self.grams_data[dish]:
                await query.edit_message_text(f"❌ Вес {weight}г для {dish} уже заказан или отсутствует.",
                                              reply_markup=self.get_main_keyboard())
                return

            self.grams_data[dish].remove(weight)
            self.save_data()

            user_name = update.effective_user.first_name or "Официант"
            remaining = ", ".join(f"{w}г" for w in self.grams_data[dish]) if self.grams_data[dish] else "нет"
            msg = f"🔔 {user_name} заказал(а) {dish} весом {weight}г. Осталось: {remaining}"
            await query.edit_message_text(f"✅ Заказ оформлен!\n{msg}", reply_markup=self.get_main_keyboard())

            if self.chat_id:
                try:
                    await context.bot.send_message(chat_id=self.chat_id, text=msg)
                except Exception as e:
                    logger.error(f"Не удалось отправить в чат: {e}")
            return

        await query.edit_message_text("Неизвестная команда.", reply_markup=self.get_main_keyboard())

    async def handle_text(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        if context.user_data.get('waiting_for_add'):
            if user_id not in self.admin_ids:
                await update.message.reply_text("⛔ У вас нет прав.")
                context.user_data['waiting_for_add'] = False
                return

            text = update.message.text.strip()
            try:
                parts = text.split(maxsplit=1)
                if len(parts) != 2:
                    raise ValueError
                dish = parts[0].lower()
                if dish not in self.grams_data:
                    await update.message.reply_text("❌ Блюдо должно быть 'скумбрия' или 'стриплойн'.")
                    return
                weights = [int(w) for w in parts[1].replace(',', ' ').split() if w.isdigit()]
                if not weights:
                    raise ValueError
                self.grams_data[dish] = weights
                self.save_data()
                await update.message.reply_text(
                    f"✅ Для {dish} установлены граммовки: {', '.join(map(str, weights))}",
                    reply_markup=self.get_main_keyboard()
                )
            except Exception:
                await update.message.reply_text(
                    "❌ Неверный формат. Пример: скумбрия 150, 200, 180",
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Отмена", callback_data="main")]])
                )
            context.user_data['waiting_for_add'] = False
        else:
            await update.message.reply_text("Используйте кнопки меню.", reply_markup=self.get_main_keyboard())

    async def error_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        logger.error(f"Ошибка: {context.error}")

    def run(self):
        self.app = Application.builder().token(TOKEN).build()
        self.app.add_handler(CommandHandler("start", self.start))
        self.app.add_handler(CallbackQueryHandler(self.button_callback))
        self.app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_text))
        self.app.add_error_handler(self.error_handler)

        logger.info("Бот запущен...")
        self.app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    bot = GramsBot()
    bot.run()