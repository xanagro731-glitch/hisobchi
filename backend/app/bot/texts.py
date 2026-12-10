from __future__ import annotations

TEXTS: dict[str, dict[str, str]] = {
    "uz": {
        "start": "Assalomu alaykum, <b>{name}</b>! 👋\n\nMen <b>Hisobchi</b> — kirim-chiqimlaringizni hisoblab boraman.\n\n🎙 Menga ovozli xabar yuboring, masalan: <i>«Bugun tushlikka 45 ming so'm sarfladim»</i>\n✍️ Yoki matn yozing: <i>«Mijozdan 2 mln kirim»</i>\n📱 Yoki ilovani oching 👇",
        "open_app": "📱 Ilovani ochish",
        "menu_button": "Hisobchi",
        "no_webapp": "⚠️ Mini App manzili (WEBAPP_URL) sozlanmagan.",
        "processing": "⏳ Tahlil qilinmoqda...",
        "not_tx": "🤔 Bu xabarda kirim yoki chiqim topilmadi.",
        "heard": "🗣 <i>{text}</i>",
        "ai_off": "⚠️ AI xizmati sozlanmagan. Ilova orqali qo'lda kiriting.",
        "ai_error": "❌ Tahlil qilishda xatolik. Qaytadan urinib ko'ring.",
        "draft": "{icon} <b>{type}</b>: {amount}\n📂 {category}\n📝 {description}\n📅 {date}\n\nSaqlaymi?",
        "save": "✅ Saqlash",
        "edit": "✏️ Tahrirlash",
        "cancel": "❌ Bekor qilish",
        "saved": "✅ Saqlandi! (#{id})",
        "cancelled": "❌ Bekor qilindi.",
        "expired": "⌛ Bu qoralama eskirgan.",
        "balance": "💰 <b>Balans:</b> {balance}\n📈 Shu oy kirim: {income}\n📉 Shu oy chiqim: {expense}",
        "choose_lang": "🌐 Tilni tanlang:",
        "lang_set": "✅ Til o'zgartirildi.",
        "kirim": "Kirim",
        "chiqim": "Chiqim",
        "cmd_start": "Botni ishga tushirish",
        "cmd_balance": "Joriy balans",
        "cmd_lang": "Tilni o'zgartirish",
        "cat_food": "Oziq-ovqat", "cat_transport": "Transport", "cat_salary": "Maosh", "cat_sales": "Savdo", "cat_other": "Boshqa",
    },
    "ru": {
        "start": "Здравствуйте, <b>{name}</b>! 👋\n\nЯ <b>Hisobchi</b> — веду учёт ваших доходов и расходов.\n\n🎙 Отправьте голосовое, например: <i>«Потратил 45 тысяч сумов на обед»</i>\n✍️ Или напишите текст: <i>«Клиент оплатил 2 млн»</i>\n📱 Или откройте приложение 👇",
        "open_app": "📱 Открыть приложение",
        "menu_button": "Hisobchi",
        "no_webapp": "⚠️ Адрес Mini App (WEBAPP_URL) не настроен.",
        "processing": "⏳ Анализирую...",
        "not_tx": "🤔 В сообщении не найден доход или расход.",
        "heard": "🗣 <i>{text}</i>",
        "ai_off": "⚠️ AI-сервис не настроен. Введите вручную в приложении.",
        "ai_error": "❌ Ошибка анализа. Попробуйте ещё раз.",
        "draft": "{icon} <b>{type}</b>: {amount}\n📂 {category}\n📝 {description}\n📅 {date}\n\nСохранить?",
        "save": "✅ Сохранить",
        "edit": "✏️ Изменить",
        "cancel": "❌ Отмена",
        "saved": "✅ Сохранено! (#{id})",
        "cancelled": "❌ Отменено.",
        "expired": "⌛ Черновик устарел.",
        "balance": "💰 <b>Баланс:</b> {balance}\n📈 Доход за месяц: {income}\n📉 Расход за месяц: {expense}",
        "choose_lang": "🌐 Выберите язык:",
        "lang_set": "✅ Язык изменён.",
        "kirim": "Доход",
        "chiqim": "Расход",
        "cmd_start": "Запустить бота",
        "cmd_balance": "Текущий баланс",
        "cmd_lang": "Сменить язык",
        "cat_food": "Продукты", "cat_transport": "Транспорт", "cat_salary": "Зарплата", "cat_sales": "Продажи", "cat_other": "Другое",
    },
    "en": {
        "start": "Hello, <b>{name}</b>! 👋\n\nI'm <b>Hisobchi</b> — I keep track of your income and expenses.\n\n🎙 Send me a voice message, e.g. <i>“Spent 45 thousand sum on lunch today”</i>\n✍️ Or type: <i>“Client paid 2 million”</i>\n📱 Or open the app 👇",
        "open_app": "📱 Open app",
        "menu_button": "Hisobchi",
        "no_webapp": "⚠️ Mini App URL (WEBAPP_URL) is not configured.",
        "processing": "⏳ Analyzing...",
        "not_tx": "🤔 No income or expense found in this message.",
        "heard": "🗣 <i>{text}</i>",
        "ai_off": "⚠️ AI service is not configured. Please add it manually in the app.",
        "ai_error": "❌ Analysis failed. Please try again.",
        "draft": "{icon} <b>{type}</b>: {amount}\n📂 {category}\n📝 {description}\n📅 {date}\n\nSave it?",
        "save": "✅ Save",
        "edit": "✏️ Edit",
        "cancel": "❌ Cancel",
        "saved": "✅ Saved! (#{id})",
        "cancelled": "❌ Cancelled.",
        "expired": "⌛ This draft has expired.",
        "balance": "💰 <b>Balance:</b> {balance}\n📈 Income this month: {income}\n📉 Expenses this month: {expense}",
        "choose_lang": "🌐 Choose a language:",
        "lang_set": "✅ Language updated.",
        "kirim": "Income",
        "chiqim": "Expense",
        "cmd_start": "Start the bot",
        "cmd_balance": "Current balance",
        "cmd_lang": "Change language",
        "cat_food": "Food", "cat_transport": "Transport", "cat_salary": "Salary", "cat_sales": "Sales", "cat_other": "Other",
    },
}


def t(lang: str, key: str, **kwargs: object) -> str:
    table = TEXTS.get(lang) or TEXTS["uz"]
    text = table.get(key) or TEXTS["uz"].get(key, key)
    return text.format(**kwargs) if kwargs else text


def fmt_money(amount: float, currency: str, lang: str = "uz") -> str:
    if currency == "USD":
        return f"${amount:,.2f}".replace(".00", "")
    whole = f"{amount:,.0f}".replace(",", " ")
    unit = {"uz": "so'm", "ru": "сум", "en": "UZS"}.get(lang, "so'm")
    return f"{whole} {unit}"
