import asyncio
import html
import logging
import math
import time
from datetime import datetime

import aiosqlite
from aiogram import BaseMiddleware, Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject, CommandStart, Filter, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    WebAppInfo,
)

# ============================== SOZLAMALAR ==============================
BOT_TOKEN = "BOT_TOKENNI_SHU_YERGA_YOZING"
ADMIN_IDS = [123456789]  # admin Telegram ID lari
POST_CHANNEL = -1001234567890  # kinolar avto yuboriladigan kanal ID si
SUPPORT = "@admin_username"  # yordam uchun admin
WEBAPP_URL = ""  # Web App havolasi (https bilan), bo'sh qolsa tugma chiqmaydi
DB_PATH = "kinobot_v3.db"
PER_PAGE = 8

DEFAULTS = {
    "card": "8600 0000 0000 0000",
    "owner": "Ism Familiya",
    "p30": "20000",
    "p90": "50000",
    "p365": "150000",
    "protect": "1",
}

BOT_USERNAME = ""
DB: aiosqlite.Connection = None
EXTRA_ADMINS: set = set()

logging.basicConfig(level=logging.INFO)
router_admin = Router()
router_user = Router()

# ============================== TILLAR ==============================
LANG_IDX = {"uz": 0, "ru": 1, "kk": 2, "kaa": 3}
LANG_PROMPT = "🌐 Tilni tanlang\nВыберите язык\nТілді таңдаңыз\nTildi saylań"

TR = {
    "welcome": (
        "👋 Salom, <b>{name}</b>\n\n🎬 Kino botiga xush kelibsiz\nKino kodini yuboring yoki menyudan tanlang",
        "👋 Привет, <b>{name}</b>\n\n🎬 Добро пожаловать в кино бот\nОтправьте код фильма или выберите в меню",
        "👋 Сәлем, <b>{name}</b>\n\n🎬 Кино ботына қош келдіңіз\nФильм кодын жіберіңіз немесе мәзірден таңдаңыз",
        "👋 Sálem, <b>{name}</b>\n\n🎬 Kino botına xosh keldińiz\nFilm kodın jiberiń yamasa menyudan saylań",
    ),
    "menu_title": (
        "🏠 <b>Asosiy menyu</b>\n\nKerakli bo'limni tanlang",
        "🏠 <b>Главное меню</b>\n\nВыберите нужный раздел",
        "🏠 <b>Басты мәзір</b>\n\nКеректі бөлімді таңдаңыз",
        "🏠 <b>Bas menyu</b>\n\nKerekli bólimdi saylań",
    ),
    "reg_ask": (
        "📱 Ro'yxatdan o'tish uchun pastdagi tugma orqali telefon raqamingizni yuboring",
        "📱 Для регистрации отправьте свой номер телефона кнопкой ниже",
        "📱 Тіркелу үшін төмендегі түйме арқылы телефон нөміріңізді жіберіңіз",
        "📱 Dizimnen ótiw ushın tómendegi túyme arqalı telefon nomerińizdi jiberiń",
    ),
    "reg_btn": ("📱 Raqamni yuborish", "📱 Отправить номер", "📱 Нөмірді жіберу", "📱 Nomerdi jiberiw"),
    "reg_done": (
        "✅ Ro'yxatdan muvaffaqiyatli o'tdingiz",
        "✅ Вы успешно зарегистрировались",
        "✅ Сіз сәтті тіркелдіңіз",
        "✅ Siz tabıslı dizimnen óttińiz",
    ),
    "reg_own": (
        "❌ Faqat o'zingizning raqamingizni yuboring",
        "❌ Отправьте только свой номер",
        "❌ Тек өз нөміріңізді жіберіңіз",
        "❌ Tek ózińizdiń nomerińizdi jiberiń",
    ),
    "b_movies": ("🎬 Kinolar", "🎬 Фильмы", "🎬 Фильмдер", "🎬 Filmler"),
    "b_premium": ("💎 Premium kinolar", "💎 Премиум фильмы", "💎 Премиум фильмдер", "💎 Premium filmler"),
    "b_code": ("🔑 Kodli kinolar", "🔑 Фильмы по коду", "🔑 Кодты фильмдер", "🔑 Kodlı filmler"),
    "b_top": ("🔥 Top kinolar", "🔥 Топ фильмы", "🔥 Үздік фильмдер", "🔥 Top filmler"),
    "b_sub": ("💳 Obuna", "💳 Подписка", "💳 Жазылу", "💳 Jazılıw"),
    "b_profile": ("👤 Profil", "👤 Профиль", "👤 Профиль", "👤 Profil"),
    "b_search": ("🔍 Qidirish", "🔍 Поиск", "🔍 Іздеу", "🔍 Izlew"),
    "b_help": ("🆘 Yordam", "🆘 Помощь", "🆘 Көмек", "🆘 Járdem"),
    "b_lang": ("🌐 Til", "🌐 Язык", "🌐 Тіл", "🌐 Til"),
    "b_back": ("🔙 Orqaga", "🔙 Назад", "🔙 Артқа", "🔙 Artqa"),
    "b_cancel": ("❌ Bekor qilish", "❌ Отмена", "❌ Бас тарту", "❌ Biykarlaw"),
    "prev": ("⬅️ Oldingi", "⬅️ Назад", "⬅️ Алдыңғы", "⬅️ Aldınǵı"),
    "next": ("Keyingi ➡️", "Далее ➡️", "Келесі ➡️", "Kelesi ➡️"),
    "list_movies": (
        "🎬 Kinolar ({n} ta)\n\nKerakli kinoni tanlang",
        "🎬 Фильмы ({n})\n\nВыберите фильм",
        "🎬 Фильмдер ({n})\n\nФильмді таңдаңыз",
        "🎬 Filmler ({n})\n\nFilmdi saylań",
    ),
    "list_premium": (
        "💎 Premium kinolar ({n} ta)\n\nKerakli kinoni tanlang",
        "💎 Премиум фильмы ({n})\n\nВыберите фильм",
        "💎 Премиум фильмдер ({n})\n\nФильмді таңдаңыз",
        "💎 Premium filmler ({n})\n\nFilmdi saylań",
    ),
    "list_empty": ("Hozircha kinolar yo'q", "Пока фильмов нет", "Әзірге фильмдер жоқ", "Házirshe filmler joq"),
    "code_ask": (
        "🔑 Kino kodini yuboring\n\nKodni kanalimizdagi kino postidan topasiz\nMasalan: <code>1001</code>",
        "🔑 Отправьте код фильма\n\nКод можно найти в посте фильма на нашем канале\nНапример: <code>1001</code>",
        "🔑 Фильм кодын жіберіңіз\n\nКодты арнамыздағы фильм постынан табасыз\nМысалы: <code>1001</code>",
        "🔑 Film kodın jiberiń\n\nKodtı kanalımızdaǵı film postınan tabasız\nMısalı: <code>1001</code>",
    ),
    "search_ask": (
        "🔍 Kino nomini yozing",
        "🔍 Напишите название фильма",
        "🔍 Фильм атауын жазыңыз",
        "🔍 Film atamasın jazıń",
    ),
    "help": (
        "🆘 <b>Yordam</b>\n\n🔑 Kodli kino: kodni yuboring\n💎 Premium: obuna sotib oling\n"
        "🎁 Do'stlarni taklif qiling va bepul premium oling\n\nAdmin: {support}",
        "🆘 <b>Помощь</b>\n\n🔑 Фильм по коду: отправьте код\n💎 Премиум: оформите подписку\n"
        "🎁 Приглашайте друзей и получайте бесплатный премиум\n\nАдмин: {support}",
        "🆘 <b>Көмек</b>\n\n🔑 Кодты фильм: кодты жіберіңіз\n💎 Премиум: жазылым алыңыз\n"
        "🎁 Достарыңызды шақырып, тегін премиум алыңыз\n\nӘкімші: {support}",
        "🆘 <b>Járdem</b>\n\n🔑 Kodlı film: kodtı jiberiń\n💎 Premium: jazılım satıp alıń\n"
        "🎁 Dostlarıńızdı shaqırıp, biypul premium alıń\n\nAdmin: {support}",
    ),
    "top_title": (
        "🔥 <b>Eng ko'p ko'rilgan kinolar</b>",
        "🔥 <b>Самые просматриваемые фильмы</b>",
        "🔥 <b>Ең көп қаралған фильмдер</b>",
        "🔥 <b>Eń kóp kórilgen filmler</b>",
    ),
    "profile": (
        "👤 <b>Profil</b>\n\n🆔 ID: <code>{id}</code>\n📱 Telefon: {phone}\n💎 Premium: {prem}\n"
        "👥 Taklif qilganlar: {refs} ta\n\n🎁 Taklif havolangiz (har bir do'st uchun 1 kun premium):\n{link}",
        "👤 <b>Профиль</b>\n\n🆔 ID: <code>{id}</code>\n📱 Телефон: {phone}\n💎 Премиум: {prem}\n"
        "👥 Приглашено: {refs}\n\n🎁 Ваша ссылка (1 день премиум за каждого друга):\n{link}",
        "👤 <b>Профиль</b>\n\n🆔 ID: <code>{id}</code>\n📱 Телефон: {phone}\n💎 Премиум: {prem}\n"
        "👥 Шақырылғандар: {refs}\n\n🎁 Шақыру сілтемесі (әр дос үшін 1 күн премиум):\n{link}",
        "👤 <b>Profil</b>\n\n🆔 ID: <code>{id}</code>\n📱 Telefon: {phone}\n💎 Premium: {prem}\n"
        "👥 Shaqırǵanlar: {refs}\n\n🎁 Shaqırıw siltemesi (hár bir dos ushın 1 kún premium):\n{link}",
    ),
    "prem_yes": (
        "💎 Faol, {date} gacha",
        "💎 Активен до {date}",
        "💎 {date} дейін белсенді",
        "💎 {date} shekem aktiv",
    ),
    "prem_no": ("❌ Yo'q", "❌ Нет", "❌ Жоқ", "❌ Joq"),
    "plans_title": (
        "💳 <b>Premium obuna</b>\n\nTarifni tanlang",
        "💳 <b>Премиум подписка</b>\n\nВыберите тариф",
        "💳 <b>Премиум жазылым</b>\n\nТарифті таңдаңыз",
        "💳 <b>Premium jazılım</b>\n\nTarifti saylań",
    ),
    "plan_btn": (
        "💎 {d} kun - {p} so'm",
        "💎 {d} дней - {p} сум",
        "💎 {d} күн - {p} сум",
        "💎 {d} kún - {p} som",
    ),
    "pay_text": (
        "💳 <b>To'lov</b>\n\n💎 Tarif: {d} kun\n💰 Summa: <b>{p}</b> so'm\n\n💳 Karta: <code>{card}</code>\n"
        "👤 Egasi: {owner}\n\nTo'lovni qilib, chek rasmini (skrinshot) yuboring",
        "💳 <b>Оплата</b>\n\n💎 Тариф: {d} дней\n💰 Сумма: <b>{p}</b> сум\n\n💳 Карта: <code>{card}</code>\n"
        "👤 Владелец: {owner}\n\nОплатите и отправьте фото чека (скриншот)",
        "💳 <b>Төлем</b>\n\n💎 Тариф: {d} күн\n💰 Сома: <b>{p}</b> сум\n\n💳 Карта: <code>{card}</code>\n"
        "👤 Иесі: {owner}\n\nТөлем жасап, чектің суретін (скриншот) жіберіңіз",
        "💳 <b>Tólem</b>\n\n💎 Tarif: {d} kún\n💰 Summa: <b>{p}</b> som\n\n💳 Karta: <code>{card}</code>\n"
        "👤 Iyesi: {owner}\n\nTólem islep, chek súwretin (skrinshot) jiberiń",
    ),
    "pay_got": (
        "✅ Chek qabul qilindi\nAdmin tasdiqlashini kuting",
        "✅ Чек принят\nОжидайте подтверждения администратора",
        "✅ Чек қабылданды\nӘкімші растауын күтіңіз",
        "✅ Chek qabıl etildi\nAdmin tastıyıqlawın kútiń",
    ),
    "pay_photo": (
        "📸 Iltimos, chek rasmini yuboring",
        "📸 Пожалуйста, отправьте фото чека",
        "📸 Чектің суретін жіберіңіз",
        "📸 Chek súwretin jiberiń",
    ),
    "pay_ok": (
        "🎉 To'lov tasdiqlandi\n💎 Premium {date} gacha faol",
        "🎉 Платёж подтверждён\n💎 Премиум активен до {date}",
        "🎉 Төлем расталды\n💎 Премиум {date} дейін белсенді",
        "🎉 Tólem tastıyıqlandı\n💎 Premium {date} shekem aktiv",
    ),
    "pay_no": (
        "❌ To'lov rad etildi\nMuammo bo'lsa admin bilan bog'laning: {support}",
        "❌ Платёж отклонён\nЕсли есть вопросы, свяжитесь с админом: {support}",
        "❌ Төлем қабылданбады\nСұрақ болса, әкімшіге жазыңыз: {support}",
        "❌ Tólem biykar etildi\nMashqala bolsa admin menen baylanısıń: {support}",
    ),
    "prem_offer": (
        "💎 <b>Bu premium kino</b>\n\nKo'rish uchun premium obuna sotib oling",
        "💎 <b>Это премиум фильм</b>\n\nДля просмотра оформите премиум подписку",
        "💎 <b>Бұл премиум фильм</b>\n\nКөру үшін премиум жазылым алыңыз",
        "💎 <b>Bul premium film</b>\n\nKóriw ushın premium jazılım satıp alıń",
    ),
    "prem_btn": ("💳 Obuna olish", "💳 Оформить подписку", "💳 Жазылу", "💳 Jazılıw"),
    "not_found": (
        "❌ Bunday kodli kino topilmadi",
        "❌ Фильм с таким кодом не найден",
        "❌ Мұндай кодты фильм табылмады",
        "❌ Bunday kodlı film tabılmadı",
    ),
    "nothing": ("❌ Hech narsa topilmadi", "❌ Ничего не найдено", "❌ Ештеңе табылмады", "❌ Hesh nárse tabılmadı"),
    "results": ("🔍 Natijalar: {n} ta", "🔍 Результаты: {n}", "🔍 Нәтижелер: {n}", "🔍 Nátiyjeler: {n}"),
    "sub_need": (
        "🔒 Botdan foydalanish uchun kanallarga obuna bo'ling",
        "🔒 Для использования бота подпишитесь на каналы",
        "🔒 Ботты пайдалану үшін арналарға жазылыңыз",
        "🔒 Bottan paydalanıw ushın kanallarǵa jazılıń",
    ),
    "sub_check": ("✅ Tekshirish", "✅ Проверить", "✅ Тексеру", "✅ Tekseriw"),
    "sub_fail": (
        "❌ Hali hamma kanalga obuna bo'lmadingiz",
        "❌ Вы ещё не подписались на все каналы",
        "❌ Сіз әлі барлық арнаға жазылмадыңыз",
        "❌ Sizele barlıq kanalǵa jazılmadıńız",
    ),
    "sub_ok": (
        "✅ Rahmat, endi foydalanishingiz mumkin",
        "✅ Спасибо, теперь вы можете пользоваться",
        "✅ Рахмет, енді пайдалана аласыз",
        "✅ Raxmet, endi paydalana alasız",
    ),
    "views": ("👁 {n} marta ko'rilgan", "👁 Просмотров: {n}", "👁 {n} рет қаралған", "👁 {n} ret kórilgen"),
    "code_lbl": ("Kod", "Код", "Код", "Kod"),
    "parts": (
        "📺 Qismlar soni: {n}",
        "📺 Количество серий: {n}",
        "📺 Бөлімдер саны: {n}",
        "📺 Bólimler sanı: {n}",
    ),
    "pick_part": ("👇 Qismni tanlang", "👇 Выберите серию", "👇 Бөлімді таңдаңыз", "👇 Bólimdi saylań"),
    "part_n": ("{n}-qism", "Серия {n}", "{n}-бөлім", "{n}-bólim"),
    "ref_bonus": (
        "🎁 Do'stingiz botga qo'shildi\nSizga 1 kunlik premium berildi",
        "🎁 Ваш друг присоединился к боту\nВам начислен 1 день премиум",
        "🎁 Досыңыз ботқа қосылды\nСізге 1 күн премиум берілді",
        "🎁 Dosıńız botqa qosıldı\nSizge 1 kúnlik premium berildi",
    ),
    "gift": (
        "🎁 Sizga {d} kunlik premium berildi",
        "🎁 Вам выдан премиум на {d} дней",
        "🎁 Сізге {d} күн премиум берілді",
        "🎁 Sizge {d} kúnlik premium berildi",
    ),
    "found": ("🎬 Kino topildi", "🎬 Фильм найден", "🎬 Фильм табылды", "🎬 Film tabıldı"),
}


def T(lang, key, **kw):
    s = TR[key][LANG_IDX.get(lang, 0)]
    return s.format(**kw) if kw else s


# ============================== YORDAMCHILAR ==============================
def esc(t):
    return html.escape(str(t or ""))


def is_admin(uid):
    return uid in ADMIN_IDS or uid in EXTRA_ADMINS


def money(v):
    return f"{int(v):,}".replace(",", " ")


def ib(text, cb=None, url=None, style=None, web_app=None):
    kw = {"text": text}
    if cb:
        kw["callback_data"] = cb
    if url:
        kw["url"] = url
    if web_app:
        kw["web_app"] = web_app
    if style:
        kw["style"] = style
    return InlineKeyboardButton(**kw)


def kb(rows):
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def one(sql, a=()):
    async with DB.execute(sql, a) as c:
        return await c.fetchone()


async def many(sql, a=()):
    async with DB.execute(sql, a) as c:
        return await c.fetchall()


async def run(sql, a=()):
    c = await DB.execute(sql, a)
    await DB.commit()
    return c.lastrowid


async def get_set(key):
    r = await one("SELECT value FROM settings WHERE key=?", (key,))
    return r["value"] if r else DEFAULTS.get(key, "")


async def put_set(key, value):
    await run("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (key, str(value)))


async def init_db():
    global DB, EXTRA_ADMINS
    DB = await aiosqlite.connect(DB_PATH)
    DB.row_factory = aiosqlite.Row
    await DB.executescript(
        """
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY, name TEXT, joined INTEGER,
            premium_until INTEGER DEFAULT 0, banned INTEGER DEFAULT 0, referred_by INTEGER,
            lang TEXT, phone TEXT);
        CREATE TABLE IF NOT EXISTS movies(
            id INTEGER PRIMARY KEY AUTOINCREMENT, code INTEGER UNIQUE, title TEXT, info TEXT,
            type TEXT, is_series INTEGER DEFAULT 0, poster TEXT, file_id TEXT, file_type TEXT,
            views INTEGER DEFAULT 0, created INTEGER);
        CREATE TABLE IF NOT EXISTS episodes(
            id INTEGER PRIMARY KEY AUTOINCREMENT, movie_id INTEGER, num INTEGER,
            file_id TEXT, file_type TEXT);
        CREATE TABLE IF NOT EXISTS payments(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, days INTEGER, amount INTEGER,
            file_id TEXT, status TEXT, created INTEGER);
        CREATE TABLE IF NOT EXISTS channels(
            id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id TEXT, title TEXT, link TEXT);
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE IF NOT EXISTS admins(id INTEGER PRIMARY KEY);
        """
    )
    await DB.commit()
    EXTRA_ADMINS = {r["id"] for r in await many("SELECT id FROM admins")}


async def get_lang(uid):
    r = await one("SELECT lang FROM users WHERE id=?", (uid,))
    return (r["lang"] if r and r["lang"] else "uz")


async def is_premium(uid):
    if is_admin(uid):
        return True
    r = await one("SELECT premium_until FROM users WHERE id=?", (uid,))
    return bool(r and r["premium_until"] > time.time())


async def give_premium(uid, days):
    r = await one("SELECT premium_until FROM users WHERE id=?", (uid,))
    cur = r["premium_until"] if r else 0
    until = int(max(cur, time.time()) + days * 86400)
    await run("UPDATE users SET premium_until=? WHERE id=?", (until, uid))
    return until


async def next_code():
    r = await one("SELECT MAX(code) m FROM movies")
    return (r["m"] or 1000) + 1


# ============================== MENYULAR ==============================
def lang_kb():
    return kb(
        [
            [ib("🇺🇿 O'zbekcha", "setlang:uz", style="success"), ib("🇷🇺 Русский", "setlang:ru", style="primary")],
            [ib("🇰🇿 Қазақша", "setlang:kk", style="danger"), ib("🏳️ Qaraqalpaqsha", "setlang:kaa", style="primary")],
        ]
    )


def phone_kb(l):
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=T(l, "reg_btn"), request_contact=True, style="success")]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def home_kb(uid, l):
    rows = [
        [ib(T(l, "b_movies"), "m:movies", style="primary"), ib(T(l, "b_premium"), "m:premium", style="success")],
        [ib(T(l, "b_code"), "m:code", style="primary"), ib(T(l, "b_top"), "m:top", style="danger")],
        [ib(T(l, "b_sub"), "m:sub", style="success"), ib(T(l, "b_profile"), "m:profile", style="primary")],
        [ib(T(l, "b_search"), "m:search", style="primary"), ib(T(l, "b_help"), "m:help", style="primary")],
        [ib(T(l, "b_lang"), "m:lang", style="danger")],
    ]
    if WEBAPP_URL:
        rows.insert(0, [ib("🌐 Web App", web_app=WebAppInfo(url=WEBAPP_URL), style="success")])
    if is_admin(uid):
        rows.append([ib("⚙️ Admin panel", "adm", style="danger")])
    return kb(rows)


def back_kb(l):
    return kb([[ib(T(l, "b_back"), "menu", style="primary")]])


def admin_menu():
    return kb(
        [
            [ib("➕ Kino qo'shish", "a:add", style="success"), ib("📺 Qism qo'shish", "a:ep", style="primary")],
            [ib("🗑 Kino o'chirish", "a:del", style="danger"), ib("📊 Statistika", "a:stat", style="primary")],
            [ib("📢 Xabar yuborish", "a:bc", style="primary"), ib("💳 To'lovlar", "a:pays", style="success")],
            [ib("💎 Premium berish", "a:give", style="success"), ib("❌ Premium olish", "a:take", style="danger")],
            [ib("🔒 Majburiy obuna", "a:ch", style="primary"), ib("💰 Narx va karta", "a:price", style="primary")],
            [ib("🚫 Ban", "a:ban", style="danger"), ib("✅ Unban", "a:unban", style="success")],
            [ib("🛡 Himoya (yuklab olish)", "a:prot", style="primary"), ib("👑 Admin qo'shish", "a:addadm", style="primary")],
            [ib("🏠 Bosh menyu", "menu", style="primary")],
        ]
    )


def back_admin():
    return kb([[ib("🔙 Admin panel", "adm", style="primary")]])


def movie_label(r):
    icon = "📺" if r["is_series"] else "🎬"
    if r["type"] == "premium":
        icon = "💎"
    return f"{icon} {r['title']}"


def mk_list(rows, item_cb, page, pages, nav_fmt, back=None, lang="uz"):
    k = [[ib(movie_label(r), f"{item_cb}:{r['id']}", style="primary")] for r in rows]
    nav = []
    if page > 0:
        nav.append(ib(T(lang, "prev"), nav_fmt.format(p=page - 1), style="danger"))
    nav.append(ib(f"{page + 1}/{pages}", "noop"))
    if page < pages - 1:
        nav.append(ib(T(lang, "next"), nav_fmt.format(p=page + 1), style="success"))
    k.append(nav)
    if back:
        k.append([ib(T(lang, "b_back"), back, style="primary")])
    return kb(k)


async def list_page(t, p, l):
    total = (await one("SELECT COUNT(*) n FROM movies WHERE type=?", (t,)))["n"]
    if total == 0:
        return T(l, "list_empty"), back_kb(l)
    pages = max(1, math.ceil(total / PER_PAGE))
    p = min(max(p, 0), pages - 1)
    rows = await many(
        "SELECT * FROM movies WHERE type=? ORDER BY id DESC LIMIT ? OFFSET ?", (t, PER_PAGE, p * PER_PAGE)
    )
    key = "list_premium" if t == "premium" else "list_movies"
    return T(l, key, n=total), mk_list(rows, "mv", p, pages, f"lst:{t}:" + "{p}", back="menu", lang=l)


async def edit_or_send(c: CallbackQuery, text, markup=None):
    try:
        await c.message.edit_text(text, reply_markup=markup)
    except TelegramBadRequest as e:
        if "not modified" in str(e):
            return
        await c.message.answer(text, reply_markup=markup)


# ============================== KINO YUBORISH ==============================
def caption(mv, l, extra=""):
    t = f"🎞 <b>{esc(mv['title'])}</b>"
    if mv["info"]:
        t += f"\n\n{esc(mv['info'])[:600]}"
    t += f"\n\n🔑 {T(l, 'code_lbl')}: <code>{mv['code']}</code>\n{T(l, 'views', n=mv['views'])}"
    if extra:
        t += f"\n{extra}"
    t += f"\n\n🤖 @{BOT_USERNAME}"
    return t


async def send_file(bot, uid, ftype, fid, cap, markup=None):
    prot = (await get_set("protect")) == "1" and not is_admin(uid)
    if ftype == "video":
        await bot.send_video(uid, fid, caption=cap, protect_content=prot, reply_markup=markup)
    else:
        await bot.send_document(uid, fid, caption=cap, protect_content=prot, reply_markup=markup)


async def premium_offer(bot, uid):
    l = await get_lang(uid)
    await bot.send_message(
        uid, T(l, "prem_offer"), reply_markup=kb([[ib(T(l, "prem_btn"), "m:sub", style="success")]])
    )


async def send_movie(bot, uid, mv):
    if mv["type"] == "premium" and not await is_premium(uid):
        return await premium_offer(bot, uid)
    l = await get_lang(uid)
    await run("UPDATE movies SET views=views+1 WHERE id=?", (mv["id"],))
    mv = await one("SELECT * FROM movies WHERE id=?", (mv["id"],))
    if not mv["is_series"]:
        return await send_file(bot, uid, mv["file_type"], mv["file_id"], caption(mv, l))
    eps = await many("SELECT * FROM episodes WHERE movie_id=? ORDER BY num", (mv["id"],))
    rows, line = [], []
    for e in eps:
        line.append(ib(T(l, "part_n", n=e["num"]), f"ep:{e['id']}", style="primary"))
        if len(line) == 4:
            rows.append(line)
            line = []
    if line:
        rows.append(line)
    cap = caption(mv, l, T(l, "parts", n=len(eps))) + "\n\n" + T(l, "pick_part")
    if mv["poster"]:
        await bot.send_photo(uid, mv["poster"], caption=cap, reply_markup=kb(rows))
    else:
        await bot.send_message(uid, cap, reply_markup=kb(rows))


async def find_by_code(code):
    return await one("SELECT * FROM movies WHERE code=?", (code,))


async def publish(bot, mid, note=None):
    mv = await one("SELECT * FROM movies WHERE id=?", (mid,))
    n = (await one("SELECT COUNT(*) n FROM episodes WHERE movie_id=?", (mid,)))["n"]
    head = note or ("💎 PREMIUM KINO" if mv["type"] == "premium" else "🎬 YANGI KINO")
    text = f"{head}\n\n🎞 <b>{esc(mv['title'])}</b>"
    if mv["info"]:
        text += f"\n\n{esc(mv['info'])[:600]}"
    if mv["is_series"]:
        text += f"\n\n📺 Qismlar soni: {n}"
    text += f"\n\n🔑 Kino kodi: <code>{mv['code']}</code>\n\n🤖 @{BOT_USERNAME}"
    markup = kb([[ib("▶️ Botda ko'rish", url=f"https://t.me/{BOT_USERNAME}?start=m_{mv['code']}", style="success")]])
    try:
        if mv["poster"]:
            await bot.send_photo(POST_CHANNEL, mv["poster"], caption=text, reply_markup=markup)
        else:
            await bot.send_message(POST_CHANNEL, text, reply_markup=markup)
        return True
    except Exception as e:
        logging.error("Kanalga yuborishda xato: %s", e)
        return False


# ============================== MAJBURIY OBUNA ==============================
async def missing_channels(bot, uid):
    miss = []
    for ch in await many("SELECT * FROM channels"):
        try:
            m = await bot.get_chat_member(ch["chat_id"], uid)
            if m.status in ("left", "kicked"):
                miss.append(ch)
        except Exception:
            continue
    return miss


def sub_kb(miss, l):
    rows = [[ib(f"📢 {c['title']}", url=c["link"], style="primary")] for c in miss]
    rows.append([ib(T(l, "sub_check"), "chk", style="success")])
    return kb(rows)


async def register(event, user, bot):
    if await one("SELECT id FROM users WHERE id=?", (user.id,)):
        return
    ref = None
    if isinstance(event, Message) and event.text and event.text.startswith("/start ref_"):
        try:
            ref = int(event.text.split("ref_")[1])
        except ValueError:
            ref = None
    if ref == user.id or not (ref and await one("SELECT id FROM users WHERE id=?", (ref,))):
        ref = None
    await run(
        "INSERT INTO users(id,name,joined,referred_by) VALUES(?,?,?,?)",
        (user.id, user.full_name, int(time.time()), ref),
    )
    if ref:
        await give_premium(ref, 1)
        try:
            await bot.send_message(ref, T(await get_lang(ref), "ref_bonus"))
        except Exception:
            pass


class Guard(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = data.get("event_from_user")
        if not user or user.is_bot:
            return await handler(event, data)
        bot = data["bot"]
        await register(event, user, bot)
        if is_admin(user.id):
            return await handler(event, data)
        u = await one("SELECT lang, phone, banned FROM users WHERE id=?", (user.id,))
        if u["banned"]:
            return
        is_msg = isinstance(event, Message)
        target = event if is_msg else event.message
        l = u["lang"] or "uz"

        if not (u["lang"] and u["phone"]):
            onboarding = (
                (is_msg and ((event.text or "").startswith("/start") or bool(event.contact)))
                or (not is_msg and (event.data or "").startswith("setlang:"))
            )
            if onboarding:
                return await handler(event, data)
            if not u["lang"]:
                await target.answer(LANG_PROMPT, reply_markup=lang_kb())
            else:
                await target.answer(T(l, "reg_ask"), reply_markup=phone_kb(l))
            if not is_msg:
                await event.answer()
            return

        if not is_msg and event.data == "chk":
            return await handler(event, data)
        miss = await missing_channels(bot, user.id)
        if miss:
            await target.answer(T(l, "sub_need"), reply_markup=sub_kb(miss, l))
            if not is_msg:
                await event.answer()
            return
        return await handler(event, data)


# ============================== FOYDALANUVCHI ==============================
async def greet(bot, user, pending=None):
    l = await get_lang(user.id)
    await bot.send_message(user.id, T(l, "welcome", name=esc(user.full_name)), reply_markup=home_kb(user.id, l))
    if pending and pending[2:].isdigit():
        mv = await find_by_code(int(pending[2:]))
        if mv:
            await send_movie(bot, user.id, mv)


@router_user.message(CommandStart())
async def start(m: Message, command: CommandObject, state: FSMContext):
    await state.clear()
    arg = command.args or ""
    pending = arg if arg.startswith("m_") else None
    await state.update_data(pending=pending)
    u = await one("SELECT lang, phone FROM users WHERE id=?", (m.from_user.id,))
    if not u["lang"]:
        return await m.answer(LANG_PROMPT, reply_markup=lang_kb())
    if not u["phone"]:
        return await m.answer(T(u["lang"], "reg_ask"), reply_markup=phone_kb(u["lang"]))
    await greet(m.bot, m.from_user, pending)


@router_user.callback_query(F.data.startswith("setlang:"))
async def setlang(c: CallbackQuery):
    l = c.data.split(":")[1]
    if l not in LANG_IDX:
        return await c.answer()
    uid = c.from_user.id
    await run("UPDATE users SET lang=? WHERE id=?", (l, uid))
    u = await one("SELECT phone FROM users WHERE id=?", (uid,))
    if not u["phone"]:
        try:
            await c.message.delete()
        except Exception:
            pass
        await c.message.answer(T(l, "reg_ask"), reply_markup=phone_kb(l))
    else:
        await edit_or_send(c, T(l, "menu_title"), home_kb(uid, l))
    await c.answer()


@router_user.message(F.contact)
async def got_contact(m: Message, state: FSMContext):
    uid = m.from_user.id
    l = await get_lang(uid)
    if m.contact.user_id != uid:
        return await m.answer(T(l, "reg_own"))
    await run("UPDATE users SET phone=? WHERE id=?", (m.contact.phone_number, uid))
    await m.answer(T(l, "reg_done"), reply_markup=ReplyKeyboardRemove())
    d = await state.get_data()
    await state.update_data(pending=None)
    await greet(m.bot, m.from_user, d.get("pending"))


@router_user.callback_query(F.data == "chk")
async def chk(c: CallbackQuery):
    l = await get_lang(c.from_user.id)
    miss = await missing_channels(c.bot, c.from_user.id)
    if miss:
        return await c.answer(T(l, "sub_fail"), show_alert=True)
    try:
        await c.message.delete()
    except Exception:
        pass
    await c.answer(T(l, "sub_ok"))
    await greet(c.bot, c.from_user)


@router_user.callback_query(F.data == "noop")
async def noop(c: CallbackQuery):
    await c.answer()


@router_user.callback_query(F.data == "menu")
async def menu_cb(c: CallbackQuery, state: FSMContext):
    await state.clear()
    l = await get_lang(c.from_user.id)
    await edit_or_send(c, T(l, "menu_title"), home_kb(c.from_user.id, l))
    await c.answer()


@router_user.callback_query(F.data == "m:lang")
async def menu_lang(c: CallbackQuery):
    await edit_or_send(c, LANG_PROMPT, lang_kb())
    await c.answer()


@router_user.callback_query(F.data == "m:movies")
async def menu_movies(c: CallbackQuery):
    l = await get_lang(c.from_user.id)
    text, markup = await list_page("normal", 0, l)
    await edit_or_send(c, text, markup)
    await c.answer()


@router_user.callback_query(F.data == "m:premium")
async def menu_premium(c: CallbackQuery):
    l = await get_lang(c.from_user.id)
    text, markup = await list_page("premium", 0, l)
    await edit_or_send(c, text, markup)
    await c.answer()


@router_user.callback_query(F.data == "m:code")
async def menu_code(c: CallbackQuery):
    l = await get_lang(c.from_user.id)
    await edit_or_send(c, T(l, "code_ask"), back_kb(l))
    await c.answer()


@router_user.callback_query(F.data == "m:search")
async def menu_search(c: CallbackQuery):
    l = await get_lang(c.from_user.id)
    await edit_or_send(c, T(l, "search_ask"), back_kb(l))
    await c.answer()


@router_user.callback_query(F.data == "m:help")
async def menu_help(c: CallbackQuery):
    l = await get_lang(c.from_user.id)
    await edit_or_send(c, T(l, "help", support=SUPPORT), back_kb(l))
    await c.answer()


@router_user.callback_query(F.data == "m:top")
async def menu_top(c: CallbackQuery):
    l = await get_lang(c.from_user.id)
    rows = await many("SELECT * FROM movies ORDER BY views DESC LIMIT 10")
    if not rows:
        await edit_or_send(c, T(l, "list_empty"), back_kb(l))
    else:
        await edit_or_send(c, T(l, "top_title"), mk_list(rows, "mv", 0, 1, "noop{p}", back="menu", lang=l))
    await c.answer()


@router_user.callback_query(F.data.startswith("lst:"))
async def lst_cb(c: CallbackQuery):
    _, t, p = c.data.split(":")
    l = await get_lang(c.from_user.id)
    text, markup = await list_page(t, int(p), l)
    await edit_or_send(c, text, markup)
    await c.answer()


@router_user.callback_query(F.data.startswith("mv:"))
async def mv_cb(c: CallbackQuery):
    mv = await one("SELECT * FROM movies WHERE id=?", (int(c.data.split(":")[1]),))
    if not mv:
        l = await get_lang(c.from_user.id)
        return await c.answer(T(l, "not_found"), show_alert=True)
    await c.answer()
    await send_movie(c.bot, c.from_user.id, mv)


@router_user.callback_query(F.data.startswith("ep:"))
async def ep_cb(c: CallbackQuery):
    l = await get_lang(c.from_user.id)
    ep = await one("SELECT * FROM episodes WHERE id=?", (int(c.data.split(":")[1]),))
    if not ep:
        return await c.answer(T(l, "not_found"), show_alert=True)
    mv = await one("SELECT * FROM movies WHERE id=?", (ep["movie_id"],))
    if mv["type"] == "premium" and not await is_premium(c.from_user.id):
        await c.answer()
        return await premium_offer(c.bot, c.from_user.id)
    await c.answer("📥")
    cap = (
        f"🎞 <b>{esc(mv['title'])}</b>\n📺 {T(l, 'part_n', n=ep['num'])}\n"
        f"🔑 {T(l, 'code_lbl')}: <code>{mv['code']}</code>\n\n🤖 @{BOT_USERNAME}"
    )
    await send_file(c.bot, c.from_user.id, ep["file_type"], ep["file_id"], cap)


# ---------- Profil va obuna ----------
@router_user.callback_query(F.data == "m:profile")
async def profile(c: CallbackQuery):
    uid = c.from_user.id
    l = await get_lang(uid)
    u = await one("SELECT * FROM users WHERE id=?", (uid,))
    if u["premium_until"] > time.time():
        prem = T(l, "prem_yes", date=datetime.fromtimestamp(u["premium_until"]).strftime("%d.%m.%Y"))
    else:
        prem = T(l, "prem_no")
    refs = (await one("SELECT COUNT(*) n FROM users WHERE referred_by=?", (uid,)))["n"]
    text = T(
        l, "profile", id=uid, phone=esc(u["phone"]), prem=prem, refs=refs,
        link=f"https://t.me/{BOT_USERNAME}?start=ref_{uid}",
    )
    await edit_or_send(c, text, back_kb(l))
    await c.answer()


@router_user.callback_query(F.data == "m:sub")
async def menu_sub(c: CallbackQuery):
    l = await get_lang(c.from_user.id)
    rows = []
    for days, key in ((30, "p30"), (90, "p90"), (365, "p365")):
        price = await get_set(key)
        rows.append([ib(T(l, "plan_btn", d=days, p=money(price)), f"plan:{days}", style="success")])
    rows.append([ib(T(l, "b_back"), "menu", style="primary")])
    await edit_or_send(c, T(l, "plans_title"), kb(rows))
    await c.answer()


class PaySt(StatesGroup):
    check = State()


@router_user.callback_query(F.data.startswith("plan:"))
async def plan_cb(c: CallbackQuery, state: FSMContext):
    l = await get_lang(c.from_user.id)
    days = int(c.data.split(":")[1])
    price = await get_set(f"p{days}")
    await state.set_state(PaySt.check)
    await state.update_data(days=days, price=int(price))
    await edit_or_send(
        c,
        T(l, "pay_text", d=days, p=money(price), card=await get_set("card"), owner=esc(await get_set("owner"))),
        kb([[ib(T(l, "b_cancel"), "menu", style="danger")]]),
    )
    await c.answer()


@router_user.message(PaySt.check, F.photo)
async def pay_photo(m: Message, state: FSMContext):
    l = await get_lang(m.from_user.id)
    d = await state.get_data()
    fid = m.photo[-1].file_id
    pid = await run(
        "INSERT INTO payments(user_id,days,amount,file_id,status,created) VALUES(?,?,?,?,?,?)",
        (m.from_user.id, d["days"], d["price"], fid, "pending", int(time.time())),
    )
    await state.clear()
    await m.answer(T(l, "pay_got"), reply_markup=home_kb(m.from_user.id, l))
    await notify_admins_payment(m.bot, pid)


@router_user.message(PaySt.check)
async def pay_other(m: Message):
    await m.answer(T(await get_lang(m.from_user.id), "pay_photo"))


async def notify_admins_payment(bot, pid):
    p = await one("SELECT * FROM payments WHERE id=?", (pid,))
    u = await one("SELECT * FROM users WHERE id=?", (p["user_id"],))
    cap = (
        f"💳 <b>Yangi to'lov #{pid}</b>\n\n"
        f"👤 {esc(u['name'])} (<code>{u['id']}</code>)\n"
        f"📱 {esc(u['phone'])}\n"
        f"💎 {p['days']} kun\n💰 {money(p['amount'])} so'm"
    )
    markup = kb(
        [[ib("✅ Tasdiqlash", f"pok:{pid}", style="success"), ib("❌ Rad etish", f"pno:{pid}", style="danger")]]
    )
    for a in set(ADMIN_IDS) | EXTRA_ADMINS:
        try:
            await bot.send_photo(a, p["file_id"], caption=cap, reply_markup=markup)
        except Exception:
            pass


# ---------- Kod va qidiruv ----------
@router_user.message(StateFilter(None), F.text, ~F.text.startswith("/"))
async def fallback(m: Message):
    l = await get_lang(m.from_user.id)
    t = m.text.strip()
    if t.isdigit():
        mv = await find_by_code(int(t))
        if not mv:
            return await m.answer(T(l, "not_found"))
        return await send_movie(m.bot, m.from_user.id, mv)
    rows = await many("SELECT * FROM movies WHERE title LIKE ? ORDER BY views DESC LIMIT 10", (f"%{t}%",))
    if not rows:
        return await m.answer(T(l, "nothing"))
    await m.answer(T(l, "results", n=len(rows)), reply_markup=mk_list(rows, "mv", 0, 1, "noop{p}", lang=l))


# ============================== ADMIN PANEL ==============================
class IsAdmin(Filter):
    async def __call__(self, event) -> bool:
        return bool(event.from_user) and is_admin(event.from_user.id)


router_admin.message.filter(IsAdmin())
router_admin.callback_query.filter(IsAdmin())


class AddSt(StatesGroup):
    title = State()
    info = State()
    poster = State()
    file = State()
    eps = State()


class Misc(StatesGroup):
    broadcast = State()
    give = State()
    take = State()
    ban = State()
    unban = State()
    channel = State()
    price = State()
    admin = State()


@router_admin.message(Command("admin"))
@router_admin.message(F.text == "⚙️ Admin panel")
async def admin_panel(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("⚙️ <b>Admin panel</b>", reply_markup=admin_menu())


@router_admin.callback_query(F.data == "adm")
async def adm_cb(c: CallbackQuery, state: FSMContext):
    await state.clear()
    await c.message.edit_text("⚙️ <b>Admin panel</b>", reply_markup=admin_menu())
    await c.answer()


# ---------- Kino qo'shish ----------
@router_admin.callback_query(F.data == "a:add")
async def add_start(c: CallbackQuery, state: FSMContext):
    await state.clear()
    await c.message.edit_text(
        "🎬 Kino turini tanlang",
        reply_markup=kb(
            [
                [ib("🎬 Oddiy kino", "k:normal", style="primary"), ib("💎 Premium kino", "k:premium", style="success")],
                [ib("🔙 Orqaga", "adm", style="danger")],
            ]
        ),
    )
    await c.answer()


@router_admin.callback_query(F.data.startswith("k:"))
async def add_kind(c: CallbackQuery, state: FSMContext):
    await state.update_data(kind=c.data.split(":")[1])
    await c.message.edit_text(
        "📦 Kino formatini tanlang",
        reply_markup=kb(
            [
                [ib("🎞 Bitta kino", "f:single", style="primary"), ib("📺 Qismli kino", "f:series", style="success")],
                [ib("🔙 Orqaga", "adm", style="danger")],
            ]
        ),
    )
    await c.answer()


@router_admin.callback_query(F.data.startswith("f:"))
async def add_fmt(c: CallbackQuery, state: FSMContext):
    await state.update_data(series=c.data.split(":")[1] == "series")
    await state.set_state(AddSt.title)
    await c.message.edit_text("✏️ Kino nomini yuboring")
    await c.answer()


@router_admin.message(AddSt.title, F.text)
async def add_title(m: Message, state: FSMContext):
    await state.update_data(title=m.text.strip())
    await state.set_state(AddSt.info)
    await m.answer("📝 Kino haqida ma'lumot yuboring (janr, yil, til, sifat)\nO'tkazish uchun - yuboring")


@router_admin.message(AddSt.info, F.text)
async def add_info(m: Message, state: FSMContext):
    info = "" if m.text.strip() == "-" else m.text.strip()
    await state.update_data(info=info)
    await state.set_state(AddSt.poster)
    await m.answer("🖼 Poster rasmini yuboring\nO'tkazish uchun - yuboring")


async def create_movie(state, poster, fid=None, ftype=None):
    d = await state.get_data()
    code = await next_code()
    mid = await run(
        "INSERT INTO movies(code,title,info,type,is_series,poster,file_id,file_type,created) VALUES(?,?,?,?,?,?,?,?,?)",
        (code, d["title"], d.get("info", ""), d["kind"], 1 if d["series"] else 0, poster, fid, ftype, int(time.time())),
    )
    return mid


@router_admin.message(AddSt.poster, F.photo | (F.text == "-"))
async def add_poster(m: Message, state: FSMContext):
    poster = m.photo[-1].file_id if m.photo else None
    await state.update_data(poster=poster)
    d = await state.get_data()
    if d["series"]:
        mid = await create_movie(state, poster)
        await state.update_data(mid=mid, count=0, existing=False)
        await state.set_state(AddSt.eps)
        await m.answer("📺 1-qism videosini yuboring\nKeyingi qismlarni ketma-ket yuboring")
    else:
        await state.set_state(AddSt.file)
        await m.answer("🎞 Kino videosini yuboring")


@router_admin.message(AddSt.poster)
async def add_poster_bad(m: Message):
    await m.answer("🖼 Rasm yuboring yoki - yuboring")


@router_admin.message(AddSt.file, F.content_type.in_({"video", "document"}))
async def add_file(m: Message, state: FSMContext):
    fid, ftype = (m.video.file_id, "video") if m.video else (m.document.file_id, "document")
    d = await state.get_data()
    mid = await create_movie(state, d.get("poster"), fid, ftype)
    await state.clear()
    ok = await publish(m.bot, mid)
    mv = await one("SELECT * FROM movies WHERE id=?", (mid,))
    await m.answer(
        f"✅ Kino qo'shildi\n\n🔑 Kod: <code>{mv['code']}</code>\n"
        + ("📢 Kanalga yuborildi" if ok else "⚠️ Kanalga yuborib bo'lmadi, bot kanalda admin ekanini tekshiring"),
        reply_markup=back_admin(),
    )


@router_admin.message(AddSt.eps, F.content_type.in_({"video", "document"}))
async def add_ep(m: Message, state: FSMContext):
    fid, ftype = (m.video.file_id, "video") if m.video else (m.document.file_id, "document")
    d = await state.get_data()
    last = await one("SELECT MAX(num) n FROM episodes WHERE movie_id=?", (d["mid"],))
    num = (last["n"] or 0) + 1
    await run("INSERT INTO episodes(movie_id,num,file_id,file_type) VALUES(?,?,?,?)", (d["mid"], num, fid, ftype))
    await state.update_data(count=d.get("count", 0) + 1)
    await m.answer(
        f"✅ {num}-qism saqlandi\nYana video yuboring yoki tugating",
        reply_markup=kb([[ib("🏁 Tugatish", "ep_done", style="success")]]),
    )


@router_admin.callback_query(F.data == "ep_done")
async def ep_done(c: CallbackQuery, state: FSMContext):
    d = await state.get_data()
    if not d.get("mid"):
        return await c.answer()
    if d.get("count", 0) == 0:
        if not d.get("existing"):
            await run("DELETE FROM movies WHERE id=?", (d["mid"],))
        await state.clear()
        await c.message.answer("⚠️ Hech qanday qism yuborilmadi", reply_markup=back_admin())
        return await c.answer()
    note = "🆕 YANGI QISMLAR QO'SHILDI" if d.get("existing") else None
    ok = await publish(c.bot, d["mid"], note)
    mv = await one("SELECT * FROM movies WHERE id=?", (d["mid"],))
    await state.clear()
    await c.message.answer(
        f"✅ Saqlandi\n\n🔑 Kod: <code>{mv['code']}</code>\n"
        + ("📢 Kanalga yuborildi" if ok else "⚠️ Kanalga yuborib bo'lmadi"),
        reply_markup=back_admin(),
    )
    await c.answer()


# ---------- Mavjud qismli kinoga qism qo'shish ----------
async def admin_list(where, item_cb, nav_fmt, p):
    total = (await one(f"SELECT COUNT(*) n FROM movies WHERE {where}"))["n"]
    if total == 0:
        return "Kinolar yo'q", back_admin()
    pages = max(1, math.ceil(total / PER_PAGE))
    p = min(max(p, 0), pages - 1)
    rows = await many(f"SELECT * FROM movies WHERE {where} ORDER BY id DESC LIMIT ? OFFSET ?", (PER_PAGE, p * PER_PAGE))
    return "Kinoni tanlang", mk_list(rows, item_cb, p, pages, nav_fmt, back="adm")


@router_admin.callback_query(F.data == "a:ep")
async def a_ep(c: CallbackQuery):
    text, markup = await admin_list("is_series=1", "ae", "aep:{p}", 0)
    await c.message.edit_text("📺 Qism qo'shiladigan " + text.lower(), reply_markup=markup)
    await c.answer()


@router_admin.callback_query(F.data.startswith("aep:"))
async def a_ep_page(c: CallbackQuery):
    text, markup = await admin_list("is_series=1", "ae", "aep:{p}", int(c.data.split(":")[1]))
    await c.message.edit_reply_markup(reply_markup=markup)
    await c.answer()


@router_admin.callback_query(F.data.startswith("ae:"))
async def a_ep_pick(c: CallbackQuery, state: FSMContext):
    mid = int(c.data.split(":")[1])
    await state.set_state(AddSt.eps)
    await state.update_data(mid=mid, count=0, existing=True)
    await c.message.answer("📺 Yangi qism videolarini ketma-ket yuboring")
    await c.answer()


# ---------- Kino o'chirish ----------
@router_admin.callback_query(F.data == "a:del")
async def a_del(c: CallbackQuery):
    text, markup = await admin_list("1=1", "dx", "dlp:{p}", 0)
    await c.message.edit_text("🗑 O'chiriladigan " + text.lower(), reply_markup=markup)
    await c.answer()


@router_admin.callback_query(F.data.startswith("dlp:"))
async def a_del_page(c: CallbackQuery):
    text, markup = await admin_list("1=1", "dx", "dlp:{p}", int(c.data.split(":")[1]))
    await c.message.edit_reply_markup(reply_markup=markup)
    await c.answer()


@router_admin.callback_query(F.data.startswith("dx:"))
async def a_del_ask(c: CallbackQuery):
    mid = int(c.data.split(":")[1])
    mv = await one("SELECT * FROM movies WHERE id=?", (mid,))
    if not mv:
        return await c.answer("Topilmadi", show_alert=True)
    await c.message.edit_text(
        f"🗑 <b>{esc(mv['title'])}</b> o'chirilsinmi?",
        reply_markup=kb([[ib("✅ Ha", f"dy:{mid}", style="danger"), ib("❌ Yo'q", "adm", style="success")]]),
    )
    await c.answer()


@router_admin.callback_query(F.data.startswith("dy:"))
async def a_del_ok(c: CallbackQuery):
    mid = int(c.data.split(":")[1])
    await run("DELETE FROM episodes WHERE movie_id=?", (mid,))
    await run("DELETE FROM movies WHERE id=?", (mid,))
    await c.message.edit_text("✅ Kino o'chirildi", reply_markup=back_admin())
    await c.answer()


# ---------- Statistika ----------
@router_admin.callback_query(F.data == "a:stat")
async def a_stat(c: CallbackQuery):
    now = int(time.time())
    today = int(datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp())
    users = (await one("SELECT COUNT(*) n FROM users"))["n"]
    new = (await one("SELECT COUNT(*) n FROM users WHERE joined>=?", (today,)))["n"]
    prem = (await one("SELECT COUNT(*) n FROM users WHERE premium_until>?", (now,)))["n"]
    banned = (await one("SELECT COUNT(*) n FROM users WHERE banned=1"))["n"]
    mv = (await one("SELECT COUNT(*) n FROM movies"))["n"]
    ser = (await one("SELECT COUNT(*) n FROM movies WHERE is_series=1"))["n"]
    prm = (await one("SELECT COUNT(*) n FROM movies WHERE type='premium'"))["n"]
    views = (await one("SELECT COALESCE(SUM(views),0) n FROM movies"))["n"]
    income = (await one("SELECT COALESCE(SUM(amount),0) n FROM payments WHERE status='approved'"))["n"]
    pend = (await one("SELECT COUNT(*) n FROM payments WHERE status='pending'"))["n"]
    await c.message.edit_text(
        "📊 <b>Statistika</b>\n\n"
        f"👥 Foydalanuvchilar: {users}\n"
        f"🆕 Bugun qo'shilgan: {new}\n"
        f"💎 Premium foydalanuvchilar: {prem}\n"
        f"🚫 Banlanganlar: {banned}\n\n"
        f"🎬 Kinolar: {mv}\n"
        f"📺 Qismli: {ser}\n"
        f"💎 Premium kinolar: {prm}\n"
        f"👁 Jami ko'rishlar: {views}\n\n"
        f"💰 Daromad: {money(income)} so'm\n"
        f"⏳ Kutilayotgan to'lovlar: {pend}",
        reply_markup=back_admin(),
    )
    await c.answer()


# ---------- To'lovlar ----------
@router_admin.callback_query(F.data == "a:pays")
async def a_pays(c: CallbackQuery):
    rows = await many("SELECT id FROM payments WHERE status='pending'")
    if not rows:
        await c.answer("Kutilayotgan to'lov yo'q", show_alert=True)
        return
    await c.answer()
    for r in rows:
        await notify_admins_payment(c.bot, r["id"])


@router_admin.callback_query(F.data.startswith("pok:"))
async def pay_ok(c: CallbackQuery):
    pid = int(c.data.split(":")[1])
    p = await one("SELECT * FROM payments WHERE id=?", (pid,))
    if not p or p["status"] != "pending":
        return await c.answer("Bu to'lov ko'rib chiqilgan", show_alert=True)
    await run("UPDATE payments SET status='approved' WHERE id=?", (pid,))
    until = await give_premium(p["user_id"], p["days"])
    await c.message.edit_caption(caption=(c.message.caption or "") + "\n\n✅ Tasdiqlandi", reply_markup=None)
    try:
        await c.bot.send_message(
            p["user_id"],
            T(await get_lang(p["user_id"]), "pay_ok", date=datetime.fromtimestamp(until).strftime("%d.%m.%Y")),
        )
    except Exception:
        pass
    await c.answer("Tasdiqlandi")


@router_admin.callback_query(F.data.startswith("pno:"))
async def pay_no(c: CallbackQuery):
    pid = int(c.data.split(":")[1])
    p = await one("SELECT * FROM payments WHERE id=?", (pid,))
    if not p or p["status"] != "pending":
        return await c.answer("Bu to'lov ko'rib chiqilgan", show_alert=True)
    await run("UPDATE payments SET status='rejected' WHERE id=?", (pid,))
    await c.message.edit_caption(caption=(c.message.caption or "") + "\n\n❌ Rad etildi", reply_markup=None)
    try:
        await c.bot.send_message(p["user_id"], T(await get_lang(p["user_id"]), "pay_no", support=SUPPORT))
    except Exception:
        pass
    await c.answer("Rad etildi")


# ---------- Xabar yuborish ----------
@router_admin.callback_query(F.data == "a:bc")
async def a_bc(c: CallbackQuery, state: FSMContext):
    await state.set_state(Misc.broadcast)
    await c.message.edit_text(
        "📢 Hammaga yuboriladigan xabarni yuboring (matn, rasm, video)",
        reply_markup=kb([[ib("❌ Bekor qilish", "adm", style="danger")]]),
    )
    await c.answer()


@router_admin.message(Misc.broadcast)
async def do_bc(m: Message, state: FSMContext):
    await state.clear()
    users = await many("SELECT id FROM users WHERE banned=0")
    status = await m.answer(f"⏳ Yuborilmoqda: 0/{len(users)}")
    ok = fail = 0
    for i, u in enumerate(users, 1):
        try:
            await m.bot.copy_message(u["id"], m.chat.id, m.message_id)
            ok += 1
        except Exception:
            fail += 1
        if i % 50 == 0:
            try:
                await status.edit_text(f"⏳ Yuborilmoqda: {i}/{len(users)}")
            except Exception:
                pass
        await asyncio.sleep(0.05)
    await status.edit_text(f"✅ Xabar yuborildi\n\n📬 Yetkazildi: {ok}\n🚫 Yetmadi: {fail}", reply_markup=back_admin())


# ---------- Premium berish / olish ----------
@router_admin.callback_query(F.data == "a:give")
async def a_give(c: CallbackQuery, state: FSMContext):
    await state.set_state(Misc.give)
    await c.message.edit_text("💎 ID va kunni yuboring\nMasalan: <code>123456789 30</code>", reply_markup=back_admin())
    await c.answer()


@router_admin.message(Misc.give, F.text)
async def do_give(m: Message, state: FSMContext):
    try:
        uid, days = map(int, m.text.split())
    except ValueError:
        return await m.answer("❌ Format xato\nMasalan: <code>123456789 30</code>")
    if not await one("SELECT id FROM users WHERE id=?", (uid,)):
        return await m.answer("❌ Foydalanuvchi topilmadi")
    until = await give_premium(uid, days)
    await state.clear()
    await m.answer(f"✅ Premium berildi\n📅 {datetime.fromtimestamp(until).strftime('%d.%m.%Y')} gacha", reply_markup=back_admin())
    try:
        await m.bot.send_message(uid, T(await get_lang(uid), "gift", d=days))
    except Exception:
        pass


@router_admin.callback_query(F.data == "a:take")
async def a_take(c: CallbackQuery, state: FSMContext):
    await state.set_state(Misc.take)
    await c.message.edit_text("❌ Premium olinadigan foydalanuvchi ID sini yuboring", reply_markup=back_admin())
    await c.answer()


@router_admin.message(Misc.take, F.text)
async def do_take(m: Message, state: FSMContext):
    if not m.text.strip().isdigit():
        return await m.answer("❌ Faqat raqam yuboring")
    await run("UPDATE users SET premium_until=0 WHERE id=?", (int(m.text),))
    await state.clear()
    await m.answer("✅ Premium olib tashlandi", reply_markup=back_admin())


# ---------- Ban / Unban ----------
@router_admin.callback_query(F.data.in_({"a:ban", "a:unban"}))
async def a_ban(c: CallbackQuery, state: FSMContext):
    await state.set_state(Misc.ban if c.data == "a:ban" else Misc.unban)
    await c.message.edit_text("🆔 Foydalanuvchi ID sini yuboring", reply_markup=back_admin())
    await c.answer()


@router_admin.message(Misc.ban, F.text)
@router_admin.message(Misc.unban, F.text)
async def do_ban(m: Message, state: FSMContext):
    cur = await state.get_state()
    if not m.text.strip().isdigit():
        return await m.answer("❌ Faqat raqam yuboring")
    val = 1 if cur == Misc.ban.state else 0
    await run("UPDATE users SET banned=? WHERE id=?", (val, int(m.text)))
    await state.clear()
    await m.answer("🚫 Foydalanuvchi banlandi" if val else "✅ Foydalanuvchi blokdan chiqarildi", reply_markup=back_admin())


# ---------- Majburiy obuna ----------
async def channels_view():
    rows = await many("SELECT * FROM channels")
    k = [[ib(f"🗑 {r['title']}", f"chdel:{r['id']}", style="danger")] for r in rows]
    k.append([ib("➕ Kanal qo'shish", "ch_add", style="success")])
    k.append([ib("🔙 Orqaga", "adm", style="primary")])
    return "🔒 <b>Majburiy obuna kanallari</b>\n\nO'chirish uchun kanalni bosing", kb(k)


@router_admin.callback_query(F.data == "a:ch")
async def a_ch(c: CallbackQuery):
    text, markup = await channels_view()
    await c.message.edit_text(text, reply_markup=markup)
    await c.answer()


@router_admin.callback_query(F.data.startswith("chdel:"))
async def ch_del(c: CallbackQuery):
    await run("DELETE FROM channels WHERE id=?", (int(c.data.split(":")[1]),))
    text, markup = await channels_view()
    await c.message.edit_text(text, reply_markup=markup)
    await c.answer("O'chirildi")


@router_admin.callback_query(F.data == "ch_add")
async def ch_add(c: CallbackQuery, state: FSMContext):
    await state.set_state(Misc.channel)
    await c.message.edit_text(
        "📢 Kanal @username yoki ID sini yuboring\nBot kanalda admin bo'lishi shart", reply_markup=back_admin()
    )
    await c.answer()


@router_admin.message(Misc.channel, F.text)
async def do_ch(m: Message, state: FSMContext):
    x = m.text.strip()
    try:
        chat = await m.bot.get_chat(int(x) if x.lstrip("-").isdigit() else x)
        link = f"https://t.me/{chat.username}" if chat.username else (chat.invite_link or await m.bot.export_chat_invite_link(chat.id))
    except Exception as e:
        return await m.answer(f"❌ Kanal topilmadi yoki bot admin emas\n<code>{esc(e)}</code>")
    await run("INSERT INTO channels(chat_id,title,link) VALUES(?,?,?)", (str(chat.id), chat.title, link))
    await state.clear()
    await m.answer(f"✅ Qo'shildi: {esc(chat.title)}", reply_markup=back_admin())


# ---------- Narx va karta ----------
@router_admin.callback_query(F.data == "a:price")
async def a_price(c: CallbackQuery, state: FSMContext):
    await state.set_state(Misc.price)
    await c.message.edit_text(
        "💰 <b>Hozirgi sozlama</b>\n\n"
        f"💳 {await get_set('card')} | {esc(await get_set('owner'))}\n"
        f"30 kun: {money(await get_set('p30'))}\n"
        f"90 kun: {money(await get_set('p90'))}\n"
        f"365 kun: {money(await get_set('p365'))}\n\n"
        "Yangilash uchun shu formatda yuboring:\n"
        "<code>Karta | Ega | 30 kun narxi | 90 kun narxi | 365 kun narxi</code>",
        reply_markup=back_admin(),
    )
    await c.answer()


@router_admin.message(Misc.price, F.text)
async def do_price(m: Message, state: FSMContext):
    parts = [p.strip() for p in m.text.split("|")]
    if len(parts) != 5 or not all(p.isdigit() for p in parts[2:]):
        return await m.answer("❌ Format xato, 5 ta qiymat kerak")
    for k, v in zip(("card", "owner", "p30", "p90", "p365"), parts):
        await put_set(k, v)
    await state.clear()
    await m.answer("✅ Saqlandi", reply_markup=back_admin())


# ---------- Himoya va admin qo'shish ----------
@router_admin.callback_query(F.data == "a:prot")
async def a_prot(c: CallbackQuery):
    cur = await get_set("protect")
    new = "0" if cur == "1" else "1"
    await put_set("protect", new)
    await c.answer("🛡 Himoya yoqildi" if new == "1" else "🔓 Himoya o'chirildi", show_alert=True)


@router_admin.callback_query(F.data == "a:addadm")
async def a_addadm(c: CallbackQuery, state: FSMContext):
    await state.set_state(Misc.admin)
    await c.message.edit_text("👑 Yangi admin ID sini yuboring", reply_markup=back_admin())
    await c.answer()


@router_admin.message(Misc.admin, F.text)
async def do_addadm(m: Message, state: FSMContext):
    if not m.text.strip().isdigit():
        return await m.answer("❌ Faqat raqam yuboring")
    uid = int(m.text)
    await run("INSERT OR IGNORE INTO admins(id) VALUES(?)", (uid,))
    EXTRA_ADMINS.add(uid)
    await state.clear()
    await m.answer("✅ Admin qo'shildi", reply_markup=back_admin())


# ============================== ISHGA TUSHIRISH ==============================
async def main():
    global BOT_USERNAME
    bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    BOT_USERNAME = (await bot.get_me()).username
    await init_db()
    dp = Dispatcher(storage=MemoryStorage())
    dp.message.outer_middleware(Guard())
    dp.callback_query.outer_middleware(Guard())
    dp.include_router(router_admin)
    dp.include_router(router_user)
    await bot.delete_webhook(drop_pending_updates=True)
    logging.info("Bot ishga tushdi: @%s", BOT_USERNAME)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
