import os
import feedparser
import requests
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

# Настройки
BOT_TOKEN = ""

# Обновленные RSS-ленты с проверенными источниками
RSS_FEEDS = {
    "general": "https://ru.investing.com/rss/news.rss",
    "finance": "https://ru.investing.com/rss/forex.rss",
    "crypto": "https://forklog.com/feed/",  # Актуальные новости крипты
    "stocks": "https://ru.investing.com/rss/stock.rss",
    "commodities": "https://ru.investing.com/rss/commodities.rss",
    "indices": "https://ru.investing.com/rss/news_285.rss",
    "bonds": "https://ru.investing.com/rss/bonds.rss",
    "etf": "https://ru.investing.com/rss/etf.rss",  # Вернем investing.com для ETF
    "economic": "https://www.rbc.ru/rss/finances.rss",  # Экономика от РБК
    "analysis": "https://www.kommersant.ru/RSS/news/economics.xml"
}

# Дополнительные альтернативные источники
ALTERNATIVE_FEEDS = {
    "crypto": [
        "https://forklog.com/feed/",
        "https://cryptopotato.com/feed/",
        "https://coinspot.io/feed/"
    ],
    "etf": [
        "https://ru.investing.com/rss/etf.rss",
        "https://www.etf.com/rss/news",
        "https://www.etftrends.com/feed/"
    ],
    "analysis": [
        "https://www.kommersant.ru/RSS/news/economics.xml",
        "https://www.vedomosti.ru/rss/issue.xml",
        "https://www.rbc.ru/rss/finances.rss"
    ],
    "economic": [
        "https://www.rbc.ru/rss/finances.rss",
        "https://www.vedomosti.ru/rss/issue.xml",
        "https://www.kommersant.ru/RSS/news/economics.xml"
    ],
    "general": [
        "https://ru.investing.com/rss/news.rss",
        "https://www.rbc.ru/rss/finances.rss",
        "https://lenta.ru/rss"
    ]
}

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# Клавиатура с категориями новостей
def get_main_keyboard():
    keyboard = [
        [InlineKeyboardButton("Главные новости", callback_data="general")],
        [InlineKeyboardButton("Форекс и валюта", callback_data="finance")],
        [InlineKeyboardButton("Криптовалюты", callback_data="crypto")],
        [InlineKeyboardButton("Акции", callback_data="stocks")],
        [InlineKeyboardButton("Товары", callback_data="commodities")],
        [InlineKeyboardButton("Индексы", callback_data="indices")],
        [InlineKeyboardButton("Облигации", callback_data="bonds")],
        [InlineKeyboardButton("ETF", callback_data="etf")],
        [InlineKeyboardButton("Экономика", callback_data="economic")],
        [InlineKeyboardButton("Аналитика", callback_data="analysis")]
    ]
    return InlineKeyboardMarkup(keyboard)

# Функция для получения новостей с обработкой ошибок
async def get_news(category):
    try:
        # Пробуем основной источник
        feed_url = RSS_FEEDS.get(category)
        if not feed_url:
            return "Категория не найдена"
        
        response = requests.get(feed_url, headers=HEADERS, timeout=10)
        feed = feedparser.parse(response.content)
        
        # Если основной источник не работает, пробуем альтернативы
        if not feed.entries and category in ALTERNATIVE_FEEDS:
            for alt_feed in ALTERNATIVE_FEEDS[category]:
                try:
                    response = requests.get(alt_feed, headers=HEADERS, timeout=10)
                    feed = feedparser.parse(response.content)
                    if feed.entries:
                        print(f"Использован альтернативный источник для {category}: {alt_feed}")
                        break
                except Exception as e:
                    print(f"Ошибка альтернативного источника {alt_feed}: {e}")
                    continue
        
        if not feed.entries:
            return "❌ Новости временно недоступны для этой категории\n\nПопробуйте другую категорию или зайдите позже."
        
        news_text = ""
        max_news = 6
        
        for i, entry in enumerate(feed.entries[:max_news], 1):
            title = entry.title.strip()
            link = entry.link
            
            # Обрабатываем описание
            description = ""
            if hasattr(entry, 'summary'):
                import re
                description = re.sub('<[^<]+?>', '', entry.summary)
                description = description.replace('Читать далее', '').strip()
                if len(description) > 150:
                    description = description[:150] + "..."
            elif hasattr(entry, 'description'):
                import re
                description = re.sub('<[^<]+?>', '', entry.description)
                description = description.replace('Читать далее', '').strip()
                if len(description) > 150:
                    description = description[:150] + "..."
            
            # Форматируем дату
            date_str = "Сегодня"
            if hasattr(entry, 'published'):
                date_str = entry.published
            elif hasattr(entry, 'updated'):
                date_str = entry.updated
            elif hasattr(entry, 'published_parsed') and entry.published_parsed:
                date_str = datetime(*entry.published_parsed[:6]).strftime("%d.%m.%Y %H:%M")
            
            news_text += f"**{i}. {title}**\n"
            if description:
                news_text += f"_{description}_\n"
            news_text += f"🔗 [Читать полностью]({link})\n"
            news_text += f"🕒 {date_str}\n\n"
        
        return news_text
        
    except Exception as e:
        print(f"Ошибка в категории {category}: {str(e)}")
        return "❌ Произошла ошибка при загрузке новостей\n\nПопробуйте другую категорию."

# Обработчики команд
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome_text = (
        "📈 Привет! Я финансовый новостной бот!\n"
        "Я предоставляю свежие финансовые новости на русском языке.\n"
        "Выберите интересующую вас категорию:"
    )
    await update.message.reply_text(welcome_text, reply_markup=get_main_keyboard())

async def handle_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    category_names = {
        "general": "Главные новости",
        "finance": "Форекс и валюта", 
        "crypto": "Криптовалюты",
        "stocks": "Акции",
        "commodities": "Товары",
        "indices": "Индексы",
        "bonds": "Облигации",
        "etf": "ETF",
        "economic": "Экономика",
        "analysis": "Аналитика рынков"
    }
    
    category = query.data
    category_name = category_names.get(category, "Новости")
    
    await query.edit_message_text(
        text=f"🕐 Загружаю {category_name}...",
        reply_markup=get_main_keyboard()
    )
    
    news = await get_news(category)
    
    current_date = datetime.now().strftime("%d.%m.%Y")
    message_text = f"📊 **{category_name}** ({current_date})\n\n{news}"
    
    if len(message_text) > 4096:
        message_text = message_text[:4090] + "..."
    
    await query.edit_message_text(
        text=message_text,
        reply_markup=get_main_keyboard(),
        disable_web_page_preview=False,
        parse_mode='Markdown'
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = (
        "🤖 **Финансовый новостной бот**\n\n"
        "Доступные команды:\n"
        "/start - начать работу с ботом\n"
        "/help - показать эту справку\n"
        "/check - проверить доступность RSS-лент\n\n"
        "Бот предоставляет актуальные финансовые новости из проверенных источников."
    )
    await update.message.reply_text(help_text, parse_mode='Markdown')

# Команда для проверки всех RSS-лент
async def check_feeds(update: Update, context: ContextTypes.DEFAULT_TYPE):
    check_text = "🔍 Проверяем доступность RSS-лент...\n\n"
    
    for category, feed_url in RSS_FEEDS.items():
        try:
            response = requests.get(feed_url, headers=HEADERS, timeout=5)
            feed = feedparser.parse(response.content)
            status = f"✅ Работает ({len(feed.entries)} новостей)" if feed.entries else "❌ Нет новостей"
            check_text += f"{category}: {status}\n"
        except Exception as e:
            check_text += f"{category}: ❌ Ошибка ({str(e)})\n"
    
    await update.message.reply_text(check_text)

# Обработчик ошибок
async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print(f"Ошибка при обработке обновления: {context.error}")

def main():
    if not BOT_TOKEN:
        print("Пожалуйста, установите ваш токен бота в переменной BOT_TOKEN")
        return
    
    app = Application.builder().token(BOT_TOKEN).build()
    
    # Добавляем обработчики
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("check", check_feeds))
    app.add_handler(CallbackQueryHandler(handle_button))
    
    # Добавляем обработчик ошибок
    app.add_error_handler(error_handler)
    
    print("Бот запущен...")
    app.run_polling()

if __name__ == "__main__":
    main()