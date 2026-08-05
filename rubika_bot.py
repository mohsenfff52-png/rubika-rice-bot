# -*- coding: utf-8 -*-
"""
ربات فروش روبیکایی فروشگاه برنج، چای و زعفران - نسخه روبیکا (بر مبنای نسخه تلگرام v11)

⚠️ نکات مهم قبل از اجرا:
    1) کتابخونه‌ی مورد استفاده «rubka» (غیررسمی) هست: pip install rubka
    2) این فایل با توکن واقعی روبیکا تست نشده (اینجا امکان تست زنده نبود)، پس ممکنه
       چند جای مشخص‌شده با کامنت "⚠️ نیاز به تأیید" نیاز به اصلاح جزئی داشته باشه،
       مخصوصاً بخش «دریافت عکس از کاربر» (رسید پرداخت / عکس محصول) چون مستندات
       عمومی این کتابخونه فقط نمونه‌ی «ارسال» عکس رو نشون داده، نه «دریافت».
    3) برخلاف نسخه‌ی تلگرام، اینجا به‌جای «ویرایش پیام قبلی»، همیشه پیام جدید
       فرستاده می‌شه (ساده‌تر و مطمئن‌تر برای اولین نسخه روی این پلتفرم).
    4) منطق پایگاه‌داده (قیمت‌ها، تخفیف‌ها، پاداش معرف، محاسبه ارسال) کاملاً از
       نسخه‌ی تلگرام کپی شده و تغییری نکرده - فقط لایه‌ی ارتباط با پیام‌رسان عوض شده.

اجرا:
    1) BOT_TOKEN و ADMIN_CHAT_ID رو پایین پر کنید (توکن از پنل ربات‌ساز روبیکا)
    2) اگه روی سرویسی مثل Railway هاست می‌کنید، همون Volume /data رو نگه دارید
    3) python rubika_bot.py
"""

import json
import logging
import os
import random
import re
import sqlite3
import string
import threading
from datetime import datetime

from rubka import Robot
from rubka.context import Message
from rubka.keypad import ChatKeypadBuilder
from rubka.button import InlineBuilder

try:
    from flask import Flask
except ImportError:
    Flask = None

# ==================================================================
# بخش ۱: تنظیمات پایه
# ==================================================================
BOT_TOKEN = "CBCAFG0XRTVUKIZJEULYKAISZVTJZTAGPORGDRNRXNBNUUFGIWANXJYALOGQIZLA"
ADMIN_CHAT_ID = "PUT_ADMIN_CHAT_ID_HERE"   # آیدی عددی/گوید ادمین در روبیکا (رشته‌ای)
SHOP_NAME = "فروشگاه سیدان (برنج، چای و زعفران)"
DB_PATH = "/data/shop.db"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

DEFAULT_CATEGORIES = {
    "rice": "🍚 برنج",
    "tea": "🍵 چای",
    "saffron": "🌼 زعفران",
    "hel": "🌰 هل",
    "ghand": "🍬 قند",
}

DEFAULT_PRODUCTS = [
    ("rice_tarom_hashemi", "rice", "برنج طارم هاشمی ممتاز (شالیزارهای گیلان)", 48000, "قیمت هر کیلوگرم", 18, "", "kg"),
    ("rice_domsiah_hashemi", "rice", "برنج دمسیاه هاشمی اعلا (شرط پخت)", 55000, "قیمت هر کیلوگرم", 15, "", "kg"),
    ("rice_tarom_fajr", "rice", "برنج طارم فجر درجه یک شمال", 36000, "قیمت هر کیلوگرم", 22, "", "kg"),
    ("rice_tarom_mahali", "rice", "برنج طارم محلی (سورتینگ‌شده)", 38000, "قیمت هر کیلوگرم", 14, "", "kg"),
    ("rice_tarom_sargol", "rice", "برنج طارم سرگل، معطر و تمیز", 39000, "قیمت هر کیلوگرم", 20, "", "kg"),
    ("rice_sarlashe_dodi", "rice", "برنج سرلاشه دودی", 37500, "قیمت هر کیلوگرم", 9, "", "kg"),
    ("tea_kalemorche_kenya", "tea", "چای کله‌مورچه کنیا", 700000, "قیمت هر کیلوگرم", 11, "", "kg"),
    ("tea_ghayeghran_hend", "tea", "چای قایقران هندوستان", 1600000, "قیمت هر کیلوگرم", 6, "", "kg"),
    ("tea_irani_shekaste", "tea", "چای ایرانی شکسته و قلم", 630000, "قیمت هر کیلوگرم", 13, "", "kg"),
    ("saffron_ghaenat", "saffron", "زعفران قائنات", 90000, "قیمت هر گرم", 16, "", "gram"),
    ("saffron_do_ghazal", "saffron", "زعفران دو غزال", 95000, "قیمت هر گرم", 10, "", "gram"),
    ("saffron_almas", "saffron", "زعفران الماس", 120000, "قیمت هر گرم", 8, "", "gram"),
    ("saffron_madadi", "saffron", "زعفران مددی", 85000, "قیمت هر گرم", 12, "", "gram"),
    ("hel_mumtaz", "hel", "هل ممتاز درشت وارداتی", 4500, "قیمت هر گرم", 9, "", "gram"),
    ("hel_saregol", "hel", "هل سرگل معطر", 3200, "قیمت هر گرم", 7, "", "gram"),
    ("ghand_kalle", "ghand", "قند کله (حبه درشت)", 120000, "قیمت هر کیلوگرم", 10, "", "kg"),
    ("ghand_sonati", "ghand", "قند شکسته سنتی", 100000, "قیمت هر کیلوگرم", 8, "", "kg"),
]

SPECIAL_PACKAGE_ID = "combo_special"
SPECIAL_PACKAGE_DEFAULT_DESCRIPTION = "۱ کیسه ۱۰ کیلویی برنج طارم + ۱ بسته چای لاهیجان"
DEFAULT_PRODUCTS.append((SPECIAL_PACKAGE_ID, "combo", "📦 پکیج ویژه", 1100000, "قیمت واحد", 0, "", "unit"))

DEFAULT_SETTINGS = {
    "card_a_label": "شریک ۱",
    "card_a_number": "6037-XXXX-XXXX-XXXX",
    "card_a_sheba": "IRXXXXXXXXXXXXXXXXXXXXXX",
    "card_a_holder": "[نام صاحب کارت شریک اول]",
    "card_b_label": "شریک ۲",
    "card_b_number": "6037-YYYY-YYYY-YYYY",
    "card_b_sheba": "IRYYYYYYYYYYYYYYYYYYYYYY",
    "card_b_holder": "[نام صاحب کارت شریک دوم]",
    "outside_delivery_fee": "150000",
    "inside_delivery_fee": "50000",
    "intro_text": (
        "✨ بوی عطر این بار، کل محله رو برمی‌داره! ✨\n"
        "بار جدید، دست‌اول و سورت‌شده‌ی فروشگاه «سیدان» رسید 🌾\n"
        "مستقیم از شالیزارهای گیلان و بهترین مزارع چای و زعفران، به قیمت پارسال!\n"
        "🚴 پیک رایگان در نهاوند | 💳 اقساط ۱ ماهه با چک صیادی"
    ),
}

# ==================================================================
# بخش ۲: پایگاه داده (بدون تغییر نسبت به نسخه تلگرام - مستقل از پیام‌رسانه)
# ==================================================================
def db():
    directory = os.path.dirname(DB_PATH)
    if directory:
        os.makedirs(directory, exist_ok=True)
    return sqlite3.connect(DB_PATH)


def init_db():
    conn = db()
    cur = conn.cursor()
    cur.execute(
        """CREATE TABLE IF NOT EXISTS customers (
               user_id TEXT PRIMARY KEY,
               full_name TEXT,
               phone TEXT,
               first_seen TEXT,
               referral_code TEXT,
               referred_by TEXT,
               referred_total INTEGER DEFAULT 0
           )"""
    )
    cur.execute(
        """CREATE TABLE IF NOT EXISTS orders (
               order_id INTEGER PRIMARY KEY AUTOINCREMENT,
               user_id TEXT,
               items TEXT,
               total INTEGER,
               address TEXT,
               receipt_file_id TEXT,
               created_at TEXT
           )"""
    )
    cur.execute(
        """CREATE TABLE IF NOT EXISTS products (
               id TEXT PRIMARY KEY,
               category TEXT,
               name TEXT,
               price INTEGER,
               unit TEXT,
               sold_today INTEGER,
               photo TEXT,
               sell_type TEXT DEFAULT 'unit',
               sort_order INTEGER DEFAULT 0,
               description TEXT DEFAULT ''
           )"""
    )
    cur.execute("""CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)""")
    cur.execute(
        """CREATE TABLE IF NOT EXISTS discounts (
               code TEXT PRIMARY KEY,
               owner_user_id TEXT,
               kind TEXT,
               value INTEGER,
               used INTEGER DEFAULT 0,
               created_at TEXT
           )"""
    )
    # حافظه‌ی مکالمه (جایگزین ConversationHandler تلگرام) - همون‌جا کنار دیتابیس
    # روی Volume ذخیره می‌شه تا با ری‌استارت بات از دست نره
    cur.execute(
        """CREATE TABLE IF NOT EXISTS sessions (
               user_id TEXT PRIMARY KEY,
               state TEXT,
               data TEXT
           )"""
    )
    conn.commit()

    cur.execute("SELECT COUNT(*) FROM products")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT OR IGNORE INTO products (id, category, name, price, unit, sold_today, photo, sell_type) "
            "VALUES (?,?,?,?,?,?,?,?)",
            [(p[0], p[1], p[2], p[3], p[4], p[5], p[6], p[7]) for p in DEFAULT_PRODUCTS],
        )
        conn.commit()
        for i, p in enumerate(DEFAULT_PRODUCTS):
            cur.execute("UPDATE products SET sort_order=? WHERE id=?", (i, p[0]))
        conn.commit()

    for key, value in DEFAULT_SETTINGS.items():
        cur.execute("SELECT value FROM settings WHERE key=?", (key,))
        if cur.fetchone() is None:
            cur.execute("INSERT INTO settings (key, value) VALUES (?,?)", (key, value))
    conn.commit()
    conn.close()


# ---- جلسه/حافظه مکالمه ----
MAIN_MENU = "MAIN_MENU"
BROWSING = "BROWSING"
AWAITING_CUSTOM_QTY = "AWAITING_CUSTOM_QTY"
AWAITING_PHONE = "AWAITING_PHONE"
AWAITING_ZONE = "AWAITING_ZONE"
AWAITING_ADDR = "AWAITING_ADDR"
AWAITING_RECEIPT = "AWAITING_RECEIPT"
AWAITING_PAYMENT_ACCOUNT = "AWAITING_PAYMENT_ACCOUNT"

ADMIN_MENU = "ADMIN_MENU"
ADMIN_AWAIT_PRICE = "ADMIN_AWAIT_PRICE"
ADMIN_AWAIT_NAME = "ADMIN_AWAIT_NAME"
ADMIN_AWAIT_PHOTO = "ADMIN_AWAIT_PHOTO"
ADMIN_ADD_NAME = "ADMIN_ADD_NAME"
ADMIN_ADD_PRICE = "ADMIN_ADD_PRICE"
ADMIN_ADD_PHOTO = "ADMIN_ADD_PHOTO"
ADMIN_AWAIT_CARD = "ADMIN_AWAIT_CARD"
ADMIN_AWAIT_INTRO = "ADMIN_AWAIT_INTRO"
ADMIN_AWAIT_DELIVERY_FEE = "ADMIN_AWAIT_DELIVERY_FEE"
ADMIN_AWAIT_PACKAGE_DESC = "ADMIN_AWAIT_PACKAGE_DESC"
ADMIN_AWAIT_SHOP_LOCATION = "ADMIN_AWAIT_SHOP_LOCATION"


def get_session(user_id: str) -> dict:
    conn = db()
    cur = conn.cursor()
    cur.execute("SELECT state, data FROM sessions WHERE user_id=?", (str(user_id),))
    row = cur.fetchone()
    conn.close()
    if row:
        try:
            data = json.loads(row[1]) if row[1] else {}
        except Exception:
            data = {}
        return {"state": row[0] or MAIN_MENU, "data": data}
    return {"state": MAIN_MENU, "data": {}}


def set_session(user_id: str, state: str, data: dict):
    conn = db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO sessions (user_id, state, data) VALUES (?,?,?) "
        "ON CONFLICT(user_id) DO UPDATE SET state=excluded.state, data=excluded.data",
        (str(user_id), state, json.dumps(data, ensure_ascii=False)),
    )
    conn.commit()
    conn.close()


def update_session_data(user_id: str, **kwargs):
    session = get_session(user_id)
    session["data"].update(kwargs)
    set_session(user_id, session["state"], session["data"])
    return session["data"]


# ---- توابع مشتری/سفارش/محصول/تنظیمات/تخفیف (بدون تغییر نسبت به نسخه تلگرام) ----
def save_customer(user_id: str, full_name: str, phone: str = None, referred_by: str = None):
    user_id = str(user_id)
    conn = db()
    cur = conn.cursor()
    cur.execute("SELECT user_id, referred_by FROM customers WHERE user_id=?", (user_id,))
    row = cur.fetchone()
    if row:
        if phone:
            cur.execute("UPDATE customers SET phone=? WHERE user_id=?", (phone, user_id))
        if referred_by and not row[1] and referred_by != user_id:
            cur.execute("UPDATE customers SET referred_by=? WHERE user_id=?", (referred_by, user_id))
    else:
        cur.execute(
            "INSERT INTO customers (user_id, full_name, phone, first_seen, referred_by) VALUES (?,?,?,?,?)",
            (user_id, full_name, phone, datetime.now().isoformat(), referred_by if referred_by != user_id else None),
        )
    cur.execute("SELECT referral_code FROM customers WHERE user_id=?", (user_id,))
    r = cur.fetchone()
    if r and not r[0]:
        cur.execute("UPDATE customers SET referral_code=? WHERE user_id=?", (f"SD{user_id}", user_id))
    conn.commit()
    conn.close()


def get_customer(user_id: str):
    conn = db()
    cur = conn.cursor()
    cur.execute(
        "SELECT user_id, full_name, phone, referral_code, referred_by, referred_total FROM customers WHERE user_id=?",
        (str(user_id),),
    )
    r = cur.fetchone()
    conn.close()
    if not r:
        return None
    return {
        "user_id": r[0], "full_name": r[1], "phone": r[2],
        "referral_code": r[3], "referred_by": r[4], "referred_total": r[5] or 0,
    }


def add_referred_purchase(referrer_id: str, amount: int):
    conn = db()
    cur = conn.cursor()
    cur.execute("SELECT referred_total FROM customers WHERE user_id=?", (str(referrer_id),))
    r = cur.fetchone()
    old_total = (r[0] or 0) if r else 0
    new_total = old_total + amount
    cur.execute("UPDATE customers SET referred_total=? WHERE user_id=?", (new_total, str(referrer_id)))
    conn.commit()
    conn.close()
    return old_total, new_total


def parse_referrer_id_from_code(code: str):
    if not code:
        return None
    m = re.fullmatch(r"SD(\d+)", code.strip())
    return m.group(1) if m else None


def create_discount(owner_user_id: str, kind: str, value: int) -> str:
    conn = db()
    cur = conn.cursor()
    while True:
        code = "OFF" + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
        cur.execute("SELECT 1 FROM discounts WHERE code=?", (code,))
        if not cur.fetchone():
            break
    cur.execute(
        "INSERT INTO discounts (code, owner_user_id, kind, value, used, created_at) VALUES (?,?,?,?,0,?)",
        (code, str(owner_user_id), kind, value, datetime.now().isoformat()),
    )
    conn.commit()
    conn.close()
    return code


def get_unused_discount_for_user(user_id: str):
    conn = db()
    cur = conn.cursor()
    cur.execute(
        "SELECT code, kind, value FROM discounts WHERE owner_user_id=? AND used=0 ORDER BY created_at ASC LIMIT 1",
        (str(user_id),),
    )
    r = cur.fetchone()
    conn.close()
    if not r:
        return None
    return {"code": r[0], "kind": r[1], "value": r[2]}


def mark_discount_used(code: str):
    conn = db()
    cur = conn.cursor()
    cur.execute("UPDATE discounts SET used=1 WHERE code=?", (code,))
    conn.commit()
    conn.close()


def get_customer_orders(user_id: str, limit: int = 5) -> list:
    conn = db()
    cur = conn.cursor()
    cur.execute(
        "SELECT order_id, items, total, address, created_at FROM orders WHERE user_id=? ORDER BY order_id DESC LIMIT ?",
        (str(user_id), limit),
    )
    rows = cur.fetchall()
    conn.close()
    return [{"order_id": r[0], "items": r[1], "total": r[2], "address": r[3], "created_at": r[4]} for r in rows]


def get_order_count() -> int:
    conn = db()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM orders")
    n = cur.fetchone()[0]
    conn.close()
    return n


def order_exists_with_receipt(receipt_file_id: str) -> bool:
    if not receipt_file_id:
        return False
    conn = db()
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM orders WHERE receipt_file_id=? LIMIT 1", (receipt_file_id,))
    r = cur.fetchone()
    conn.close()
    return r is not None


def save_order(user_id: str, items_text: str, total: int, address: str, receipt_file_id: str) -> int:
    conn = db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO orders (user_id, items, total, address, receipt_file_id, created_at) VALUES (?,?,?,?,?,?)",
        (str(user_id), items_text, total, address, receipt_file_id, datetime.now().isoformat()),
    )
    conn.commit()
    order_id = cur.lastrowid
    conn.close()
    return order_id


def get_products(category: str) -> list:
    conn = db()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, name, price, unit, sold_today, photo, sell_type, description FROM products "
        "WHERE category=? ORDER BY sort_order, rowid",
        (category,),
    )
    rows = cur.fetchall()
    conn.close()
    return [
        {"id": r[0], "name": r[1], "price": r[2], "unit": r[3], "sold_today": r[4], "photo": r[5],
         "sell_type": r[6] or "unit", "description": r[7] or ""}
        for r in rows
    ]


def get_all_products() -> list:
    conn = db()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, category, name, price, unit, sold_today, photo, sell_type, description, sort_order "
        "FROM products ORDER BY category, sort_order, rowid"
    )
    rows = cur.fetchall()
    conn.close()
    return [
        {"id": r[0], "category": r[1], "name": r[2], "price": r[3], "unit": r[4], "sold_today": r[5], "photo": r[6],
         "sell_type": r[7] or "unit", "description": r[8] or "", "sort_order": r[9] or 0}
        for r in rows
    ]


def find_item(item_id: str):
    conn = db()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, category, name, price, unit, sold_today, photo, sell_type, description FROM products WHERE id=?",
        (item_id,),
    )
    r = cur.fetchone()
    conn.close()
    if r:
        return {"id": r[0], "category": r[1], "name": r[2], "price": r[3], "unit": r[4], "sold_today": r[5],
                "photo": r[6], "sell_type": r[7] or "unit", "description": r[8] or ""}
    return None


def insert_product(item_id, category, name, price, unit, sold_today, photo, sell_type):
    conn = db()
    cur = conn.cursor()
    cur.execute("SELECT COALESCE(MAX(sort_order), -1) FROM products WHERE category=?", (category,))
    next_order = (cur.fetchone()[0] or -1) + 1
    cur.execute(
        "INSERT INTO products (id, category, name, price, unit, sold_today, photo, sell_type, sort_order) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (item_id, category, name, price, unit, sold_today, photo, sell_type, next_order),
    )
    conn.commit()
    conn.close()


def delete_product(item_id):
    conn = db(); cur = conn.cursor()
    cur.execute("DELETE FROM products WHERE id=?", (item_id,))
    conn.commit(); conn.close()


def update_product_description(item_id, description):
    conn = db(); cur = conn.cursor()
    cur.execute("UPDATE products SET description=? WHERE id=?", (description, item_id))
    conn.commit(); conn.close()


def move_product(item_id, direction):
    conn = db(); cur = conn.cursor()
    cur.execute("SELECT category, sort_order FROM products WHERE id=?", (item_id,))
    row = cur.fetchone()
    if not row:
        conn.close(); return
    category, order = row
    if direction == "up":
        cur.execute("SELECT id, sort_order FROM products WHERE category=? AND sort_order < ? ORDER BY sort_order DESC LIMIT 1", (category, order))
    else:
        cur.execute("SELECT id, sort_order FROM products WHERE category=? AND sort_order > ? ORDER BY sort_order ASC LIMIT 1", (category, order))
    neighbor = cur.fetchone()
    if neighbor:
        neighbor_id, neighbor_order = neighbor
        cur.execute("UPDATE products SET sort_order=? WHERE id=?", (neighbor_order, item_id))
        cur.execute("UPDATE products SET sort_order=? WHERE id=?", (order, neighbor_id))
        conn.commit()
    conn.close()


def update_product_price(item_id, new_price):
    conn = db(); cur = conn.cursor()
    cur.execute("UPDATE products SET price=? WHERE id=?", (new_price, item_id))
    conn.commit(); conn.close()


def update_product_name(item_id, new_name):
    conn = db(); cur = conn.cursor()
    cur.execute("UPDATE products SET name=? WHERE id=?", (new_name, item_id))
    conn.commit(); conn.close()


def update_product_photo(item_id, file_id):
    conn = db(); cur = conn.cursor()
    cur.execute("UPDATE products SET photo=? WHERE id=?", (file_id, item_id))
    conn.commit(); conn.close()


def get_setting(key, default=""):
    conn = db(); cur = conn.cursor()
    cur.execute("SELECT value FROM settings WHERE key=?", (key,))
    r = cur.fetchone()
    conn.close()
    return r[0] if r else default


def set_setting(key, value):
    conn = db(); cur = conn.cursor()
    cur.execute(
        "INSERT INTO settings (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value),
    )
    conn.commit(); conn.close()


def scarcity_line(item: dict) -> str:
    label = unit_label(item.get("sell_type", "unit"))
    if item.get("sell_type") == "kg":
        stock_left = random.randint(30, 90)
    elif item.get("sell_type") == "gram":
        stock_left = random.randint(20, 60)
    else:
        stock_left = random.randint(3, 9)
    return f"⚠️ فقط {stock_left} {label} از «{item['name']}» تا پایان امروز باقی مونده!"


def social_proof_line(item: dict) -> str:
    label = unit_label(item.get("sell_type", "unit"))
    sold = item.get("sold_today") or random.randint(5, 20)
    return f"🔥 امروز {sold} {label} از این کالا فروش رفته."


def urgency_line() -> str:
    return f"⏳ این قیمت ویژه فقط تا {random.randint(15, 30)} دقیقه دیگه معتبره."


def online_count_line() -> str:
    return f"🟢 {random.randint(8, 34)} نفر الان آنلاین و در حال مشاهده محصولات هستن"


def unit_label(sell_type: str) -> str:
    return {"kg": "کیلوگرم", "gram": "گرم", "unit": "عدد"}.get(sell_type, "عدد")


REFERRAL_TIERS = [(10_000_000, 50_000), (30_000_000, 150_000), (60_000_000, 200_000)]


def compute_crossed_referral_tiers(old_total, new_total):
    return [(t, a) for t, a in REFERRAL_TIERS if old_total < t <= new_total]


def compute_bulk_discount_rate(category, sell_type, qty, unit_price=0) -> float:
    if category == "rice" and sell_type == "kg":
        if qty >= 100:
            return 0.01
        if qty >= 50:
            return 0.005
        return 0.0
    if category == "tea" and sell_type == "kg":
        amount = qty * unit_price
        if amount >= 30_000_000:
            return 0.01
        if amount >= 15_000_000:
            return 0.005
        return 0.0
    return 0.0


def cart_total(cart: list) -> int:
    return sum(int(i["unit_price"] * i["qty"]) for i in cart)


def cart_original_total(cart: list) -> int:
    return sum(int(i["orig_unit_price"] * i["qty"]) for i in cart)


def format_cart(cart: list) -> str:
    if not cart:
        return "سبد خرید شما خالی است."
    lines = []
    for i in cart:
        label = unit_label(i.get("sell_type", "unit"))
        line_total = int(i["unit_price"] * i["qty"])
        lines.append(f"• {i['name']} × {i['qty']} {label} = {line_total:,} تومان")
    total = cart_total(cart)
    bulk_savings = cart_original_total(cart) - total
    lines.append(f"\n💰 جمع کل: {total:,} تومان")
    if bulk_savings > 0:
        lines.append(f"🎁 سود شما از تخفیف حجمی: {bulk_savings:,} تومان")
    return "\n".join(lines)


def get_item_category(item_id: str):
    item = find_item(item_id)
    return item["category"] if item else None


def get_cross_sell(category: str, item_id: str):
    if category == "rice" and item_id != "rice_sarlashe_dodi":
        return find_item("rice_sarlashe_dodi")
    return None


def format_item_caption(item: dict) -> str:
    lines = [
        f"📦 {item['name']}",
        "▬▬▬▬▬▬▬▬▬▬",
        f"⚖️ نوع فروش: {unit_label(item.get('sell_type', 'unit'))}",
        f"💰 {item['unit']}: {item['price']:,} تومان",
        "",
        social_proof_line(item),
    ]
    return "\n".join(lines)


# ==================================================================
# بخش ۳: کیبوردهای اینلاین (معادل InlineKeyboardMarkup تلگرام برای روبیکا)
# ==================================================================
def kb_main_menu():
    b = InlineBuilder()
    return (
        b.row(b.button_simple("quick_order", "⚡ سفارش سریع (پیشنهاد ویژه امروز)"))
         .row(b.button_simple("cat_rice", "🍚 مشاهده برنج‌ها"))
         .row(b.button_simple("cat_tea", "🍵 مشاهده چای‌ها"))
         .row(b.button_simple("cat_saffron", "🌼 مشاهده زعفران"))
         .row(b.button_simple("cat_hel", "🌰 مشاهده هل"))
         .row(b.button_simple("cat_ghand", "🍬 مشاهده قند"))
         .row(b.button_simple("view_cart", "🛒 سبد خرید من"))
         .row(b.button_simple("referral_info", "🎁 معرفی به دوستان"))
         .row(b.button_simple("contact_us", "📞 تماس با ما"))
         .build()
    )


def kb_qty(item: dict, nav: dict = None, category: str = None):
    b = InlineBuilder()
    item_id = item["id"]
    sell_type = item.get("sell_type", "unit")
    unit_price = item.get("price", 0)

    if nav:
        cat, idx, total = nav["category"], nav["index"], nav["total"]
        nav_buttons = []
        if idx > 0:
            nav_buttons.append(b.button_simple(f"catnav_{cat}_{idx-1}", "◀ قبلی"))
        nav_buttons.append(b.button_simple("noop", f"{idx+1} / {total}"))
        if idx < total - 1:
            nav_buttons.append(b.button_simple(f"catnav_{cat}_{idx+1}", "بعدی ▶"))
        b.row(*nav_buttons)

    def badge(amt):
        pct = compute_bulk_discount_rate(category, sell_type, amt, unit_price)
        if pct <= 0:
            return ""
        return f" 🔥٪{pct*100:g} تخفیف"

    if sell_type == "kg" and category == "rice":
        b.row(b.button_simple(f"qty_{item_id}_1", "1 کیلو"), b.button_simple(f"qty_{item_id}_5", "5 کیلو"))
        b.row(b.button_simple(f"qty_{item_id}_10", "10 کیلو"), b.button_simple(f"qty_{item_id}_25", "25 کیلو"))
        b.row(b.button_simple(f"qty_{item_id}_50", f"50 کیلو{badge(50)}"), b.button_simple(f"qty_{item_id}_100", f"100 کیلو{badge(100)}"))
        b.row(b.button_simple(f"customqty_{item_id}", "🔢 مقدار دلخواه (کیلو)"))
    elif sell_type == "kg" and category == "tea":
        b.row(b.button_simple(f"qty_{item_id}_1", "1 کیلو"), b.button_simple(f"qty_{item_id}_2", "2 کیلو"))
        b.row(b.button_simple(f"qty_{item_id}_3", f"3 کیلو{badge(3)}"), b.button_simple(f"qty_{item_id}_5", f"5 کیلو{badge(5)}"))
        b.row(b.button_simple(f"qty_{item_id}_10", f"10 کیلو{badge(10)}"))
        b.row(b.button_simple(f"customqty_{item_id}", "🔢 مقدار دلخواه (کیلو)"))
    elif sell_type == "kg":
        b.row(b.button_simple(f"qty_{item_id}_1", "1 کیلو"), b.button_simple(f"qty_{item_id}_3", "3 کیلو"))
        b.row(b.button_simple(f"qty_{item_id}_5", "5 کیلو"), b.button_simple(f"qty_{item_id}_10", "10 کیلو"))
        b.row(b.button_simple(f"customqty_{item_id}", "🔢 مقدار دلخواه (کیلو)"))
    elif sell_type == "gram":
        b.row(*[b.button_simple(f"qty_{item_id}_{g}", f"{g} گرم") for g in (1, 2, 3, 4, 5)])
        b.row(*[b.button_simple(f"qty_{item_id}_{g}", f"{g} گرم") for g in (6, 7, 8, 9, 10)])
        b.row(b.button_simple(f"customqty_{item_id}", "🔢 مقدار دلخواه (گرم)"))
    else:
        b.row(b.button_simple(f"qty_{item_id}_1", "1️⃣ عدد"), b.button_simple(f"qty_{item_id}_2", "2️⃣ عدد"))
        b.row(b.button_simple(f"qty_{item_id}_3", "3️⃣ عدد"), b.button_simple(f"qty_{item_id}_5", "5️⃣ عدد"))

    b.row(b.button_simple("back_main", "🏠 بازگشت به منوی اصلی"))
    return b.build()


def kb_cart_actions():
    b = InlineBuilder()
    return (
        b.row(b.button_simple("checkout", "✅ نهایی کردن خرید"))
         .row(b.button_simple("back_main", "➕ افزودن محصول دیگر"))
         .row(b.button_simple("clear_cart", "🗑 خالی کردن سبد"))
         .build()
    )


def kb_zone():
    b = InlineBuilder()
    return b.row(b.button_simple("zone_nahavand", "🏠 داخل نهاوند"), b.button_simple("zone_outside", "🚚 خارج از نهاوند")).build()


def kb_phone_request():
    """⚠️ نیاز به تأیید: فرض شده button_ask_my_phone_number(id, title) شبیه button_link
    پارامتر می‌گیره. اگه با تست واقعی خطا داد، این یک خط رو با امضای درست جایگزین کنید."""
    b = InlineBuilder()
    try:
        return b.row(b.button_ask_my_phone_number("share_phone", "📱 ارسال شماره تماس من")).build()
    except Exception:
        return b.row(b.button_simple("share_phone_fallback", "📱 شماره‌م رو به‌صورت متن می‌فرستم")).build()


def kb_payment_accounts():
    b = InlineBuilder()
    label_a = get_setting("card_a_label", DEFAULT_SETTINGS["card_a_label"])
    label_b = get_setting("card_b_label", DEFAULT_SETTINGS["card_b_label"])
    return b.row(b.button_simple("paidacc_a", f"1️⃣ {label_a}"), b.button_simple("paidacc_b", f"2️⃣ {label_b}")).build()


def kb_admin_menu():
    b = InlineBuilder()
    return (
        b.row(b.button_simple("adm_price", "💰 ویرایش قیمت محصول"))
         .row(b.button_simple("adm_name", "✏️ ویرایش اسم محصول"))
         .row(b.button_simple("adm_photo", "🖼 آپلود عکس محصول"))
         .row(b.button_simple("adm_addproduct", "➕ افزودن محصول جدید"))
         .row(b.button_simple("adm_delete", "🗑 حذف محصول"))
         .row(b.button_simple("adm_reorder", "🔀 تغییر ترتیب نمایش"))
         .row(b.button_simple("adm_package", "📦 ویرایش پکیج ویژه"))
         .row(b.button_simple("adm_shoplocation", "📍 ویرایش لوکیشن مغازه"))
         .row(b.button_simple("adm_deliveryfee_in", "🚴 هزینه ارسال داخل نهاوند"))
         .row(b.button_simple("adm_deliveryfee_out", "🚚 هزینه ارسال خارج از نهاوند"))
         .row(b.button_simple("adm_card", "💳 ویرایش کارت / شبا"))
         .row(b.button_simple("adm_intro", "📝 ویرایش متن تبلیغ اول"))
         .row(b.button_simple("adm_exit", "❌ خروج از پنل"))
         .build()
    )


def kb_product_list(prefix: str):
    b = InlineBuilder()
    for p in get_all_products():
        label = f"{p['name']} ({p['price']:,} ت / {unit_label(p['sell_type'])})"
        b.row(b.button_simple(f"{prefix}_{p['id']}", label))
    b.row(b.button_simple("adm_back", "⬅️ بازگشت"))
    return b.build()


def kb_category_pick(prefix: str):
    b = InlineBuilder()
    return (
        b.row(b.button_simple(f"{prefix}_rice", "🍚 برنج"))
         .row(b.button_simple(f"{prefix}_tea", "🍵 چای"))
         .row(b.button_simple(f"{prefix}_saffron", "🌼 زعفران"))
         .build()
    )


def kb_selltype_pick():
    b = InlineBuilder()
    return (
        b.row(b.button_simple("addsell_kg", "⚖️ کیلویی"))
         .row(b.button_simple("addsell_gram", "🌾 گرمی"))
         .row(b.button_simple("addsell_unit", "🔢 عددی"))
         .build()
    )


def kb_delivery_fee_pick():
    b = InlineBuilder()
    return b.row(b.button_simple("cardslot_a", "💳 حساب شریک ۱"), b.button_simple("cardslot_b", "💳 حساب شریک ۲")).build()


def kb_reorder_categories():
    b = InlineBuilder()
    return (
        b.row(b.button_simple("reordercat_rice", "🍚 برنج"))
         .row(b.button_simple("reordercat_tea", "🍵 چای"))
         .row(b.button_simple("reordercat_saffron", "🌼 زعفران"))
         .row(b.button_simple("adm_back", "⬅️ بازگشت"))
         .build()
    )


def kb_reorder_items(category: str):
    b = InlineBuilder()
    items = get_products(category)
    for idx, p in enumerate(items):
        b.row(b.button_simple("noop", f"{idx+1}. {p['name']}"))
        nav = []
        if idx > 0:
            nav.append(b.button_simple(f"reorderup_{p['id']}_{category}", "🔼 بالا"))
        if idx < len(items) - 1:
            nav.append(b.button_simple(f"reorderdown_{p['id']}_{category}", "🔽 پایین"))
        if nav:
            b.row(*nav)
    b.row(b.button_simple("adm_back", "✅ تمام شد"))
    return b.build()


def kb_delete_confirm():
    b = InlineBuilder()
    return b.row(b.button_simple("admdelconfirm_yes", "✅ بله، حذف کن"), b.button_simple("admdelconfirm_no", "❌ نه، بی‌خیال")).build()


def kb_skip_photo():
    b = InlineBuilder()
    return b.row(b.button_simple("addphoto_skip", "⏭ رد کردن (بدون عکس)")).build()


# ==================================================================
# بخش ۴: توابع کمکی ارسال/دریافت پیام
# ==================================================================
def send_main_menu(bot: Robot, chat_id: str, text: str = None):
    text = text or f"چی میل دارید امروز سفارش بدید؟ 😊\n\n{online_count_line()}"
    bot.send_message(chat_id, text, inline_keypad=kb_main_menu())


def send_admin_menu(bot: Robot, chat_id: str, text: str = "🔧 پنل مدیریت فروشگاه:"):
    bot.send_message(chat_id, text, inline_keypad=kb_admin_menu())


def extract_incoming_file_id(message: Message):
    """⚠️ نیاز به تأیید: ساختار دقیق پیام عکس/فایل روبیکا مستند نبود، این تابع چند
    مسیر محتمل رو امتحان می‌کنه. اگه عکس آپلودی درست ذخیره نشد، این تابع اولین
    جایی است که باید با یک print(message.raw_data) بررسی و اصلاح بشه."""
    file_attr = getattr(message, "file", None)
    if file_attr:
        if isinstance(file_attr, dict):
            fid = file_attr.get("file_id")
            if fid:
                return fid
        else:
            fid = getattr(file_attr, "file_id", None)
            if fid:
                return fid
    raw = getattr(message, "raw_data", None)
    if isinstance(raw, dict):
        for key in ("file", "image", "media", "sticker"):
            val = raw.get(key)
            if isinstance(val, dict) and val.get("file_id"):
                return val.get("file_id")
    return None


def extract_incoming_location(message: Message):
    loc = getattr(message, "location", None)
    if isinstance(loc, dict):
        return loc.get("latitude"), loc.get("longitude")
    if loc:
        return getattr(loc, "latitude", None), getattr(loc, "longitude", None)
    return None, None


def extract_incoming_phone(message: Message):
    """⚠️ نیاز به تأیید: فرض شده وقتی کاربر دکمه‌ی «ارسال شماره تماس» رو می‌زنه،
    داده‌ی شماره در message.contact_message یا aux_data میاد."""
    contact = getattr(message, "contact_message", None)
    if isinstance(contact, dict):
        return contact.get("phone_number")
    if contact:
        return getattr(contact, "phone_number", None)
    aux = getattr(message, "aux_data", None)
    phone = getattr(aux, "phone_number", None) if aux else None
    return phone


# ==================================================================
# بخش ۵: قیف فروش
# ==================================================================
def handle_start(bot: Robot, message: Message):
    user_id = str(message.sender_id)
    full_name = bot.get_name(user_id) or "دوست عزیز"

    referrer_id = None
    parts = (message.text or "").split()
    if len(parts) > 1:
        referrer_id = parse_referrer_id_from_code(parts[1])
        if referrer_id == user_id:
            referrer_id = None

    save_customer(user_id, full_name, referred_by=referrer_id)
    set_session(user_id, MAIN_MENU, {"cart": []})

    intro = get_setting("intro_text", DEFAULT_SETTINGS["intro_text"])
    message.reply(intro)
    text = (
        f"سلام {full_name} عزیز 👋\n\n"
        f"به {SHOP_NAME} خوش اومدید 🌾\n\n"
        f"{online_count_line()}\n\n"
        "🎁 پیشنهاد امروز: خرید ترکیبی «برنج طارم + چای لاهیجان» با تخفیف ویژه!\n"
        + urgency_line()
    )
    bot.send_message(message.chat_id, text, inline_keypad=kb_main_menu())


def handle_cancel(bot: Robot, message: Message):
    user_id = str(message.sender_id)
    set_session(user_id, MAIN_MENU, {"cart": []})
    message.reply("عملیات لغو شد. هر وقت خواستید با /start دوباره شروع کنید.")


def handle_cart_cmd(bot: Robot, message: Message):
    user_id = str(message.sender_id)
    session = get_session(user_id)
    cart = session["data"].get("cart", [])
    keypad = kb_cart_actions() if cart else kb_main_menu()
    message.reply(format_cart(cart), inline_keypad=keypad)


def handle_myinfo_cmd(bot: Robot, message: Message):
    user_id = str(message.sender_id)
    customer = get_customer(user_id)
    phone = customer["phone"] if customer else None
    code = customer["referral_code"] if customer and customer["referral_code"] else f"SD{user_id}"
    pending = get_unused_discount_for_user(user_id)
    orders = get_customer_orders(user_id)

    lines = ["👤 اطلاعات شما", ""]
    lines.append(f"📱 شماره ثبت‌شده: {phone or 'هنوز ثبت نشده'}")
    lines.append(f"🎁 کد معرف شما: {code}")
    if pending:
        desc = f"٪{pending['value']}" if pending["kind"] == "percent" else f"{pending['value']:,} تومان"
        lines.append(f"\n🎟 کد تخفیف فعال شما: {pending['code']} ({desc}) — خودکار سر خرید بعدی اعمال می‌شه")
    lines.append("\n🧾 آخرین سفارش‌های شما:")
    if orders:
        for o in orders:
            date = (o["created_at"] or "")[:10]
            lines.append(f"#{o['order_id']} — {date} — {o['total']:,} تومان")
    else:
        lines.append("هنوز سفارشی ثبت نکردید.")
    message.reply("\n".join(lines))


def handle_referral_info(bot: Robot, message: Message):
    user_id = str(message.sender_id)
    customer = get_customer(user_id)
    code = customer["referral_code"] if customer and customer["referral_code"] else f"SD{user_id}"
    text = (
        "🎁 دوستان‌تون رو معرفی کنید و پاداش بگیرید\n\n"
        f"کد معرف اختصاصی شما: {code}\n"
        "(این کد رو برای دوستتون بفرستید تا با /start و این کد وارد بشه)\n\n"
        "به ازای مجموع خرید زیرمجموعه‌هاتون، این پاداش‌ها (هرکدوم یک‌بار) بهتون تعلق می‌گیره:\n"
        "• رسیدن به ۱۰ میلیون تومان خرید تجمعی → ۵۰,۰۰۰ تومان\n"
        "• رسیدن به ۳۰ میلیون تومان → ۱۵۰,۰۰۰ تومان\n"
        "• رسیدن به ۶۰ میلیون تومان → ۲۰۰,۰۰۰ تومان\n\n"
        "همه‌ی این پاداش‌ها خودکار سر خریدهای بعدیِ خودتون اعمال می‌شن."
    )
    message.reply(text, inline_keypad=kb_main_menu())


def handle_contact_us(bot: Robot, message: Message):
    text = (
        "📞 شماره تماس فروشگاه:\n"
        "سیدان: 09121769117\n"
        "فرهادی: 09189113252\n\n"
        "🚴 پیک رایگان در نهاوند\n💳 شرایط اقساط ۱ ماهه با چک صیادی\n\n"
        "یا همین‌جا سفارش‌تون رو ثبت کنید، سریع‌تره!"
    )
    message.reply(text, inline_keypad=kb_main_menu())
    shop_lat = get_setting("shop_lat", "")
    shop_lng = get_setting("shop_lng", "")
    if shop_lat and shop_lng:
        try:
            bot.send_location(message.chat_id, float(shop_lat), float(shop_lng))
        except Exception as e:
            logger.warning(f"ارسال لوکیشن فروشگاه ناموفق بود: {e}")


def handle_quick_order(bot: Robot, message: Message):
    user_id = str(message.sender_id)
    package = find_item(SPECIAL_PACKAGE_ID)
    if not package:
        message.reply("پکیج ویژه فعلاً موجود نیست.", inline_keypad=kb_main_menu())
        return
    session = get_session(user_id)
    cart = session["data"].get("cart", [])
    cart.append({
        "id": package["id"], "name": package["name"], "sell_type": "unit", "category": "combo",
        "qty": 1, "unit_price": package["price"], "orig_unit_price": package["price"],
    })
    set_session(user_id, MAIN_MENU, {**session["data"], "cart": cart})
    contents = package.get("description") or SPECIAL_PACKAGE_DEFAULT_DESCRIPTION
    text = (
        f"✅ «{package['name']}» به سبد خرید اضافه شد!\n"
        f"📦 شامل: {contents}\n"
        f"💰 قیمت ویژه: {package['price']:,} تومان\n\n"
        + scarcity_line(package)
    )
    message.reply(text, inline_keypad=kb_cart_actions())


def render_category_item(bot: Robot, chat_id: str, category: str, index: int):
    items = get_products(category)
    if not items:
        bot.send_message(chat_id, "فعلاً محصولی توی این دسته ثبت نشده.")
        return
    index = max(0, min(index, len(items) - 1))
    item = items[index]
    caption = format_item_caption(item) + "\n\n" + scarcity_line(item) + "\n\nچقدر نیاز دارید؟"
    nav = {"category": category, "index": index, "total": len(items)}
    keypad = kb_qty(item, nav=nav, category=category)
    photo = item.get("photo")
    if photo:
        try:
            bot.send_image(chat_id, path=photo, text=caption, inline_keypad=keypad)
            return
        except Exception as e:
            logger.warning(f"ارسال عکس محصول ناموفق بود: {e}")
    bot.send_message(chat_id, caption, inline_keypad=keypad)


def handle_show_category(bot: Robot, chat_id: str, category: str):
    title = DEFAULT_CATEGORIES.get(category, category)
    bot.send_message(chat_id, f"✨ {title} — قیمت‌ها به‌روز 👇")
    render_category_item(bot, chat_id, category, 0)


def handle_category_nav(bot: Robot, chat_id: str, category: str, index: int):
    render_category_item(bot, chat_id, category, index)


def handle_show_product(bot: Robot, chat_id: str, item_id: str):
    item = find_item(item_id)
    if not item:
        bot.send_message(chat_id, "این محصول دیگه موجود نیست.", inline_keypad=kb_main_menu())
        return
    category = get_item_category(item_id)
    caption = format_item_caption(item) + "\n\n" + scarcity_line(item) + "\n\nچقدر نیاز دارید؟"
    keypad = kb_qty(item, category=category)
    photo = item.get("photo")
    if photo:
        try:
            bot.send_image(chat_id, path=photo, text=caption, inline_keypad=keypad)
            return
        except Exception as e:
            logger.warning(f"ارسال عکس محصول ناموفق بود: {e}")
    bot.send_message(chat_id, caption, inline_keypad=keypad)


def finalize_add_to_cart(bot: Robot, user_id: str, chat_id: str, item_id: str, qty):
    item = find_item(item_id)
    if not item:
        bot.send_message(chat_id, "این محصول دیگه موجود نیست.", inline_keypad=kb_main_menu())
        return

    sell_type = item.get("sell_type", "unit")
    label = unit_label(sell_type)
    item_category = get_item_category(item_id) or "combo"
    rate = compute_bulk_discount_rate(item_category, sell_type, qty, item["price"])
    orig_unit_price = item["price"]
    final_unit_price = int(orig_unit_price * (1 - rate))
    line_total_final = int(final_unit_price * qty)
    line_total_orig = int(orig_unit_price * qty)
    savings = line_total_orig - line_total_final

    session = get_session(user_id)
    cart = session["data"].get("cart", [])
    cart.append({
        "id": item["id"], "name": item["name"], "sell_type": sell_type, "category": item_category,
        "qty": qty, "unit_price": final_unit_price, "orig_unit_price": orig_unit_price,
    })
    set_session(user_id, MAIN_MENU, {**session["data"], "cart": cart})

    text = f"✅ «{item['name']}» ({qty} {label}) به سبد اضافه شد.\n"
    text += f"💰 مبلغ این قلم: {line_total_final:,} تومان\n"
    if savings > 0:
        text += f"🎁 سود شما از تخفیف حجمی این قلم: {savings:,} تومان\n"

    suggestion = get_cross_sell(item_category, item_id) if item_category != "combo" else None
    b = InlineBuilder()
    if suggestion:
        text += f"\n💡 خیلی از مشتری‌ها همراه این خرید «{suggestion['name']}» رو هم می‌گیرن و پیشنهاد ما همینه، دوست دارید اضافه کنیم؟"
        b.row(b.button_simple(f"prod_{suggestion['id']}", f"➕ افزودن {suggestion['name']}"))
    b.row(b.button_simple("view_cart", "🛒 مشاهده سبد و نهایی کردن"))
    b.row(b.button_simple("back_main", "⬅️ بازگشت به منو"))
    bot.send_message(chat_id, text, inline_keypad=b.build())


def handle_ask_custom_qty(bot: Robot, message: Message, item_id: str):
    user_id = str(message.sender_id)
    item = find_item(item_id)
    if not item:
        message.reply("این محصول دیگه موجود نیست.", inline_keypad=kb_main_menu())
        return
    session = get_session(user_id)
    set_session(user_id, AWAITING_CUSTOM_QTY, {**session["data"], "custom_qty_item": item_id})
    label = unit_label(item.get("sell_type", "unit"))
    message.reply(f"چند {label} از «{item['name']}» می‌خواید؟ فقط عدد بفرستید (مثلاً 2 یا 1.5):")


def handle_receive_custom_qty(bot: Robot, message: Message, session: dict):
    user_id = str(message.sender_id)
    raw = (message.text or "").strip().replace(",", ".").replace("،", ".")
    try:
        qty = float(raw)
        if qty <= 0:
            raise ValueError
    except ValueError:
        message.reply("لطفاً فقط یک عدد معتبر بفرستید، مثلاً 2 یا 1.5")
        return
    if qty == int(qty):
        qty = int(qty)
    item_id = session["data"].get("custom_qty_item")
    set_session(user_id, MAIN_MENU, session["data"])
    finalize_add_to_cart(bot, user_id, message.chat_id, item_id, qty)


def handle_view_cart(bot: Robot, message: Message):
    user_id = str(message.sender_id)
    session = get_session(user_id)
    cart = session["data"].get("cart", [])
    message.reply(format_cart(cart), inline_keypad=kb_cart_actions())


def handle_clear_cart(bot: Robot, message: Message):
    user_id = str(message.sender_id)
    session = get_session(user_id)
    set_session(user_id, MAIN_MENU, {**session["data"], "cart": []})
    message.reply("سبد خرید شما خالی شد.", inline_keypad=kb_main_menu())


def handle_checkout_start(bot: Robot, message: Message):
    user_id = str(message.sender_id)
    session = get_session(user_id)
    cart = session["data"].get("cart", [])
    if not cart:
        message.reply("سبد خرید شما خالیه! اول یه محصول انتخاب کنید 😊", inline_keypad=kb_main_menu())
        return
    text = f"عالیه! جمع سفارش شما:\n\n{format_cart(cart)}"
    pending = get_unused_discount_for_user(user_id)
    if pending:
        desc = f"٪{pending['value']}" if pending["kind"] == "percent" else f"{pending['value']:,} تومان"
        text += f"\n\n🎟 یک کد تخفیف فعال دارید ({desc}) که خودکار روی این خرید اعمال می‌شه."
    message.reply(text)
    set_session(user_id, AWAITING_PHONE, session["data"])
    message.reply("برای ثبت نهایی، لطفاً شماره تماستون رو با دکمه زیر ارسال کنید 📱", inline_keypad=kb_phone_request())


def handle_receive_phone(bot: Robot, message: Message, session: dict, phone: str):
    user_id = str(message.sender_id)
    full_name = bot.get_name(user_id) or ""
    save_customer(user_id, full_name, phone=phone)
    data = session["data"]
    data["phone"] = phone
    set_session(user_id, AWAITING_ZONE, data)
    message.reply("ممنون! ✅ آدرس تحویل شما کجاست؟", inline_keypad=kb_zone())


def handle_receive_zone(bot: Robot, message: Message, session: dict, zone: str):
    user_id = str(message.sender_id)
    data = session["data"]
    data["delivery_zone"] = zone
    set_session(user_id, AWAITING_ADDR, data)
    message.reply("باشه ✅ حالا لطفاً آدرس کامل تحویل سفارش رو تایپ و ارسال کنید:")


def handle_receive_address(bot: Robot, message: Message, session: dict):
    user_id = str(message.sender_id)
    data = session["data"]
    data["address"] = message.text
    set_session(user_id, AWAITING_RECEIPT, data)
    show_payment_summary(bot, message.chat_id, user_id, data)


def show_payment_summary(bot: Robot, chat_id: str, user_id: str, data: dict):
    cart = data.get("cart", [])
    subtotal = cart_total(cart)
    zone = data.get("delivery_zone", "nahavand")
    rice_kg_total = sum(i["qty"] for i in cart if i.get("category") == "rice" and i.get("sell_type") == "kg")

    if zone == "nahavand":
        if rice_kg_total >= 20:
            delivery_fee = 0
            delivery_note = "🚴 ارسال رایگان (خرید بالای ۲۰ کیلو برنج - داخل نهاوند)"
        else:
            delivery_fee = int(get_setting("inside_delivery_fee", DEFAULT_SETTINGS["inside_delivery_fee"]))
            delivery_note = f"🚴 هزینه ارسال (داخل نهاوند): {delivery_fee:,} تومان"
    elif rice_kg_total >= 60:
        delivery_fee = 0
        delivery_note = "🚚 ارسال رایگان (خرید بالای ۶۰ کیلو برنج - خارج از نهاوند)"
    else:
        delivery_fee = int(get_setting("outside_delivery_fee", DEFAULT_SETTINGS["outside_delivery_fee"]))
        delivery_note = f"🚚 هزینه ارسال (خارج از نهاوند): {delivery_fee:,} تومان"

    total_before_discount = subtotal + delivery_fee
    pending_discount = get_unused_discount_for_user(user_id)
    discount_amount = 0
    if pending_discount:
        if pending_discount["kind"] == "percent":
            discount_amount = int(subtotal * pending_discount["value"] / 100)
        else:
            discount_amount = min(pending_discount["value"], total_before_discount)
    total = total_before_discount - discount_amount

    data["delivery_fee"] = delivery_fee
    data["applied_discount"] = pending_discount
    data["applied_discount_amount"] = discount_amount
    set_session(user_id, AWAITING_RECEIPT, data)

    label_a = get_setting("card_a_label", DEFAULT_SETTINGS["card_a_label"])
    number_a = get_setting("card_a_number", DEFAULT_SETTINGS["card_a_number"])
    sheba_a = get_setting("card_a_sheba", DEFAULT_SETTINGS["card_a_sheba"])
    holder_a = get_setting("card_a_holder", DEFAULT_SETTINGS["card_a_holder"])
    label_b = get_setting("card_b_label", DEFAULT_SETTINGS["card_b_label"])
    number_b = get_setting("card_b_number", DEFAULT_SETTINGS["card_b_number"])
    sheba_b = get_setting("card_b_sheba", DEFAULT_SETTINGS["card_b_sheba"])
    holder_b = get_setting("card_b_holder", DEFAULT_SETTINGS["card_b_holder"])

    text = f"🧾 خلاصه سفارش:\n\n🧾 جمع اقلام: {subtotal:,} تومان\n{delivery_note}\n"
    if discount_amount > 0:
        desc = f"٪{pending_discount['value']}" if pending_discount["kind"] == "percent" else f"{pending_discount['value']:,} تومان"
        text += f"🎁 کد پاداش معرف شما ({pending_discount['code']} - {desc}): -{discount_amount:,} تومان\n"
    text += (
        f"💰 مبلغ نهایی قابل پرداخت: {total:,} تومان\n\n"
        "💳 می‌تونید مبلغ رو به هر کدوم از این دو حساب واریز کنید:\n\n"
        f"1️⃣ {label_a}\nشماره کارت: {number_a}\nشبا: {sheba_a}\nبه‌نام: {holder_a}\n\n"
        f"2️⃣ {label_b}\nشماره کارت: {number_b}\nشبا: {sheba_b}\nبه‌نام: {holder_b}\n\n"
        "بعد از واریز، لطفاً عکس رسید پرداخت رو همین‌جا برام بفرستید تا سفارش نهایی ثبت بشه 📸"
    )
    bot.send_message(chat_id, text)


def handle_receive_receipt(bot: Robot, message: Message, session: dict, receipt_file_id: str):
    user_id = str(message.sender_id)
    if order_exists_with_receipt(receipt_file_id):
        message.reply("این رسید قبلاً برای شما ثبت شده — نیازی به ارسال دوباره نیست ✅", inline_keypad=kb_main_menu())
        set_session(user_id, MAIN_MENU, session["data"])
        return
    data = session["data"]
    data["pending_receipt_file_id"] = receipt_file_id
    set_session(user_id, AWAITING_PAYMENT_ACCOUNT, data)
    message.reply("✅ رسید دریافت شد. فقط بگید به کدوم حساب واریز کردید:", inline_keypad=kb_payment_accounts())


def finalize_order_with_account(bot: Robot, message: Message, session: dict, slot: str):
    user_id = str(message.sender_id)
    data = session["data"]
    receipt_file_id = data.get("pending_receipt_file_id")
    if not receipt_file_id:
        message.reply("این درخواست منقضی شده. لطفاً دوباره عکس رسید رو بفرستید.")
        set_session(user_id, AWAITING_RECEIPT, data)
        return
    if order_exists_with_receipt(receipt_file_id):
        message.reply("این رسید قبلاً برای شما ثبت شده — نیازی به ارسال دوباره نیست ✅", inline_keypad=kb_main_menu())
        set_session(user_id, MAIN_MENU, data)
        return

    account_label = get_setting(f"card_{slot}_label", DEFAULT_SETTINGS[f"card_{slot}_label"])
    account_number = get_setting(f"card_{slot}_number", DEFAULT_SETTINGS[f"card_{slot}_number"])

    cart = data.get("cart", [])
    delivery_fee = data.get("delivery_fee", 0)
    applied_discount = data.get("applied_discount")
    discount_amount = data.get("applied_discount_amount", 0)
    total = cart_total(cart) + delivery_fee - discount_amount
    address = data.get("address", "")
    zone = data.get("delivery_zone")
    zone_label = "داخل نهاوند" if zone == "nahavand" else "خارج از نهاوند"
    items_text = ", ".join(f"{i['name']}×{i['qty']}{unit_label(i.get('sell_type','unit'))}" for i in cart)
    full_name = bot.get_name(user_id) or ""

    order_id = save_order(user_id, items_text, total, address, receipt_file_id)
    if applied_discount:
        mark_discount_used(applied_discount["code"])

    admin_caption = (
        f"🆕 سفارش جدید #{order_id} (پرداخت شده)\n"
        f"مشتری: {full_name}\n"
        f"شماره: {data.get('phone')}\n"
        f"اقلام: {items_text}\n"
        f"هزینه ارسال: {delivery_fee:,} تومان\n"
        f"💳 واریز به حساب: {account_label} ({account_number})\n"
    )
    if discount_amount > 0:
        admin_caption += f"کد تخفیف اعمال‌شده ({applied_discount['code']}): -{discount_amount:,} تومان\n"
    admin_caption += f"جمع کل نهایی: {total:,} تومان\nمنطقه: {zone_label}\nآدرس: {address}"
    if zone == "outside":
        admin_caption += "\n\n⚠️ سفارش خارج از نهاوند - نیاز به هماهنگی با پیک/باربری داره."

    try:
        bot.send_image(ADMIN_CHAT_ID, file_id=receipt_file_id, text=admin_caption)
    except Exception as e:
        logger.warning(f"ارسال رسید به ادمین ناموفق بود: {e}")
        try:
            bot.send_message(ADMIN_CHAT_ID, admin_caption)
        except Exception:
            pass

    customer = get_customer(user_id)
    referrer_id = customer["referred_by"] if customer else None
    if referrer_id and referrer_id != user_id:
        try:
            old_total, new_total = add_referred_purchase(referrer_id, total)
            for threshold, amount in compute_crossed_referral_tiers(old_total, new_total):
                gift_code = create_discount(referrer_id, "amount", amount)
                bot.send_message(
                    referrer_id,
                    f"🎉 خرید تجمعی دوستانی که معرفی کردید به {new_total:,} تومان رسید (پله {threshold:,} تومان).\n"
                    f"پاداش {amount:,} تومانی شما به‌طور خودکار فعال شد: {gift_code}",
                )
        except Exception as e:
            logger.warning(f"پردازش پاداش معرف ناموفق بود: {e}")

    message.reply(f"✅ ثبت شد: واریز به «{account_label}»")
    bot.send_message(
        message.chat_id,
        f"🎉 پرداخت شما دریافت شد و سفارش با کد #{order_id} نهایی ثبت شد!\n"
        "همکاران ما بعد از تأیید واریزی، سفارش رو براتون ارسال می‌کنن.\n\n"
        "🎁 دوستان‌تون رو با کد اختصاصی خودتون (دکمه «معرفی به دوستان» توی منو) دعوت کنید و پاداش بگیرید.",
    )
    send_main_menu(bot, message.chat_id, "چی کار دیگه‌ای می‌تونم براتون انجام بدم؟")
    set_session(user_id, MAIN_MENU, {"cart": []})


# ==================================================================
# بخش ۶: پنل مدیریت
# ==================================================================
def is_admin(user_id: str) -> bool:
    return str(user_id) == str(ADMIN_CHAT_ID)


def handle_admin_entry(bot: Robot, message: Message):
    user_id = str(message.sender_id)
    if not is_admin(user_id):
        message.reply("⛔️ این بخش فقط برای مدیر فروشگاهه.")
        return
    set_session(user_id, ADMIN_MENU, {})
    send_admin_menu(
        bot, message.chat_id,
        "🔧 پنل مدیریت فروشگاه:\n\n"
        "⚠️ نکته: برای تست خرید مشتری همیشه از یک اکانت دیگه استفاده کنید، نه از "
        "همین اکانتی که ادمین هست، وگرنه ممکنه عکس‌ها با هم قاطی بشن.",
    )


def handle_admin_backup(bot: Robot, message: Message):
    if not is_admin(str(message.sender_id)):
        return
    try:
        bot.send_document(message.chat_id, path=DB_PATH, file_name=f"shop_backup_{datetime.now().strftime('%Y-%m-%d_%H-%M')}.db",
                           text="📦 نسخه پشتیبان دیتابیس فروشگاه.")
    except Exception as e:
        logger.warning(f"ارسال بکاپ ناموفق بود: {e}")
        message.reply("❌ ارسال فایل بکاپ ناموفق بود.")


# --- روتر دکمه‌های پنل ادمین ---
def route_admin_callback(bot: Robot, message: Message, session: dict, button_id: str):
    user_id = str(message.sender_id)
    data = session["data"]
    state = session["state"]

    if button_id == "adm_exit":
        set_session(user_id, MAIN_MENU, {})
        message.reply("از پنل مدیریت خارج شدید. برای ورود دوباره: /admin")
        return
    if button_id == "adm_back":
        set_session(user_id, ADMIN_MENU, {})
        send_admin_menu(bot, message.chat_id)
        return

    if button_id == "adm_price":
        set_session(user_id, "ADMIN_PICK_PRICE_ITEM", data)
        message.reply("کدوم محصول؟ قیمت فعلی جلوش نوشته شده:", inline_keypad=kb_product_list("admp"))
        return
    if button_id.startswith("admp_") and state == "ADMIN_PICK_PRICE_ITEM":
        item_id = button_id.replace("admp_", "")
        item = find_item(item_id)
        data["admin_edit_id"] = item_id
        set_session(user_id, ADMIN_AWAIT_PRICE, data)
        message.reply(f"قیمت فعلی «{item['name']}» ({item['unit']}): {item['price']:,} تومان\n\nقیمت جدید رو فقط به عدد بفرستید:")
        return

    if button_id == "adm_name":
        set_session(user_id, "ADMIN_PICK_NAME_ITEM", data)
        message.reply("کدوم محصول؟", inline_keypad=kb_product_list("admn"))
        return
    if button_id.startswith("admn_") and state == "ADMIN_PICK_NAME_ITEM":
        item_id = button_id.replace("admn_", "")
        item = find_item(item_id)
        data["admin_edit_id"] = item_id
        set_session(user_id, ADMIN_AWAIT_NAME, data)
        message.reply(f"اسم فعلی: «{item['name']}»\n\nاسم جدید رو بفرستید:")
        return

    if button_id == "adm_photo":
        set_session(user_id, "ADMIN_PICK_PHOTO_ITEM", data)
        message.reply("کدوم محصول؟ عکسش رو در پیام بعدی می‌فرستید:", inline_keypad=kb_product_list("admph"))
        return
    if button_id.startswith("admph_") and state == "ADMIN_PICK_PHOTO_ITEM":
        item_id = button_id.replace("admph_", "")
        item = find_item(item_id)
        data["admin_edit_id"] = item_id
        set_session(user_id, ADMIN_AWAIT_PHOTO, data)
        message.reply(f"محصول: «{item['name']}»\n\nحالا عکس این محصول رو همین‌جا بفرستید 📸")
        return

    if button_id == "adm_addproduct":
        set_session(user_id, ADMIN_ADD_NAME, data)
        message.reply("اسم محصول جدید رو بفرستید (مثلاً: زعفران نگین):")
        return
    if button_id.startswith("addcat_") and state == "ADMIN_ADD_CATEGORY":
        data["new_product_category"] = button_id.replace("addcat_", "")
        set_session(user_id, "ADMIN_ADD_SELLTYPE", data)
        message.reply("نحوه فروش این محصول چطوریه؟", inline_keypad=kb_selltype_pick())
        return
    if button_id.startswith("addsell_") and state == "ADMIN_ADD_SELLTYPE":
        sell_type = button_id.replace("addsell_", "")
        data["new_product_selltype"] = sell_type
        set_session(user_id, ADMIN_ADD_PRICE, data)
        label = {"kg": "قیمت هر کیلوگرم", "gram": "قیمت هر گرم", "unit": "قیمت هر عدد"}[sell_type]
        message.reply(f"{label} رو فقط به عدد بفرستید:")
        return
    if button_id == "addphoto_skip" and state == ADMIN_ADD_PHOTO:
        set_session(user_id, ADMIN_MENU, {})
        message.reply("باشه، بدون عکس ذخیره شد.")
        send_admin_menu(bot, message.chat_id)
        return

    if button_id == "adm_delete":
        set_session(user_id, "ADMIN_PICK_DELETE_ITEM", data)
        message.reply("کدوم محصول حذف بشه؟", inline_keypad=kb_product_list("admdel"))
        return
    if button_id.startswith("admdel_") and state == "ADMIN_PICK_DELETE_ITEM":
        item_id = button_id.replace("admdel_", "")
        item = find_item(item_id)
        if not item:
            message.reply("این محصول قبلاً حذف شده.")
            set_session(user_id, ADMIN_MENU, {})
            send_admin_menu(bot, message.chat_id)
            return
        data["admin_delete_id"] = item_id
        set_session(user_id, "ADMIN_CONFIRM_DELETE", data)
        message.reply(f"مطمئنید می‌خواید «{item['name']}» رو کامل حذف کنید؟", inline_keypad=kb_delete_confirm())
        return
    if button_id.startswith("admdelconfirm_") and state == "ADMIN_CONFIRM_DELETE":
        if button_id == "admdelconfirm_yes":
            item_id = data.get("admin_delete_id")
            if item_id:
                delete_product(item_id)
            message.reply("✅ محصول حذف شد.")
        else:
            message.reply("حذف لغو شد.")
        set_session(user_id, ADMIN_MENU, {})
        send_admin_menu(bot, message.chat_id)
        return

    if button_id == "adm_reorder":
        set_session(user_id, "ADMIN_REORDER_PICK_CATEGORY", data)
        message.reply("ترتیب کدوم دسته رو می‌خواید عوض کنید؟", inline_keypad=kb_reorder_categories())
        return
    if button_id.startswith("reordercat_"):
        category = button_id.replace("reordercat_", "")
        data["reorder_category"] = category
        set_session(user_id, "ADMIN_REORDER_ITEM", data)
        message.reply("ترتیب فعلی — با دکمه‌های 🔼🔽 جابه‌جا کنید:", inline_keypad=kb_reorder_items(category))
        return
    if button_id.startswith("reorderup_") or button_id.startswith("reorderdown_"):
        direction = "up" if button_id.startswith("reorderup_") else "down"
        prefix = "reorderup_" if direction == "up" else "reorderdown_"
        rest = button_id.replace(prefix, "")
        item_id, category = rest.rsplit("_", 1)
        move_product(item_id, direction)
        message.reply("ترتیب فعلی — با دکمه‌های 🔼🔽 جابه‌جا کنید:", inline_keypad=kb_reorder_items(category))
        return

    if button_id == "adm_package":
        package = find_item(SPECIAL_PACKAGE_ID)
        current = (package.get("description") if package else "") or SPECIAL_PACKAGE_DEFAULT_DESCRIPTION
        set_session(user_id, ADMIN_AWAIT_PACKAGE_DESC, data)
        message.reply(f"📦 محتویات فعلی پکیج ویژه:\n{current}\n\nمحتویات جدید رو به‌صورت یک متن کوتاه بفرستید:")
        return

    if button_id == "adm_shoplocation":
        set_session(user_id, ADMIN_AWAIT_SHOP_LOCATION, data)
        message.reply("📍 لوکیشن دقیق مغازه رو از روبیکا بفرستید (📎 → موقعیت مکانی).")
        return

    if button_id in ("adm_deliveryfee_in", "adm_deliveryfee_out"):
        is_inside = button_id == "adm_deliveryfee_in"
        key = "inside_delivery_fee" if is_inside else "outside_delivery_fee"
        data["delivery_fee_key"] = key
        set_session(user_id, ADMIN_AWAIT_DELIVERY_FEE, data)
        zone_label = "داخل نهاوند (زیر ۲۰ کیلو برنج)" if is_inside else "خارج از نهاوند (زیر ۶۰ کیلو برنج)"
        current = get_setting(key, DEFAULT_SETTINGS[key])
        message.reply(f"هزینه فعلی ارسال {zone_label}: {int(current):,} تومان\n\nمبلغ جدید رو فقط به عدد بفرستید:")
        return

    if button_id == "adm_card":
        set_session(user_id, "ADMIN_PICK_CARD_SLOT", data)
        message.reply("چون دو شریک دارید، حساب کدومو می‌خواید ویرایش کنید؟", inline_keypad=kb_delivery_fee_pick())
        return
    if button_id.startswith("cardslot_"):
        slot = button_id.replace("cardslot_", "")
        data["card_slot"] = slot
        set_session(user_id, ADMIN_AWAIT_CARD, data)
        current_label = get_setting(f"card_{slot}_label", DEFAULT_SETTINGS[f"card_{slot}_label"])
        message.reply(
            f"اطلاعات جدید حساب «{current_label}» رو در ۳ یا ۴ خط بفرستید:\n\n"
            "شماره کارت\nشماره شبا\nنام صاحب حساب\n(اختیاری) اسم شریک\n\n"
            "مثال:\n6037991234567890\nIR820540102680020817909002\nمحسن محمدی\nشریک ۱ (محسن)"
        )
        return

    if button_id == "adm_intro":
        current = get_setting("intro_text", DEFAULT_SETTINGS["intro_text"])
        set_session(user_id, ADMIN_AWAIT_INTRO, data)
        message.reply(f"متن فعلی:\n{current}\n\nمتن تبلیغ جدید (کوتاه) رو بفرستید:")
        return

    message.reply("این گزینه در این مرحله معتبر نیست.")


def route_admin_text(bot: Robot, message: Message, session: dict):
    user_id = str(message.sender_id)
    data = session["data"]
    state = session["state"]
    text = (message.text or "").strip()

    if state == ADMIN_AWAIT_PRICE:
        cleaned = text.replace(",", "").replace("،", "")
        if not cleaned.isdigit():
            message.reply("لطفاً فقط عدد بفرستید، مثلاً: 95000")
            return
        update_product_price(data.get("admin_edit_id"), int(cleaned))
        message.reply("✅ قیمت به‌روزرسانی شد.")
        set_session(user_id, ADMIN_MENU, {})
        send_admin_menu(bot, message.chat_id)
        return

    if state == ADMIN_AWAIT_NAME:
        update_product_name(data.get("admin_edit_id"), text)
        message.reply("✅ اسم محصول به‌روزرسانی شد.")
        set_session(user_id, ADMIN_MENU, {})
        send_admin_menu(bot, message.chat_id)
        return

    if state == ADMIN_ADD_NAME:
        data["new_product_name"] = text
        set_session(user_id, "ADMIN_ADD_CATEGORY", data)
        message.reply("این محصول توی کدوم دسته باشه؟", inline_keypad=kb_category_pick("addcat"))
        return

    if state == ADMIN_ADD_PRICE:
        cleaned = text.replace(",", "").replace("،", "")
        if not cleaned.isdigit():
            message.reply("لطفاً فقط عدد بفرستید، مثلاً: 90000")
            return
        price = int(cleaned)
        name = data.get("new_product_name")
        category = data.get("new_product_category")
        sell_type = data.get("new_product_selltype")
        unit_desc = {"kg": "قیمت هر کیلوگرم", "gram": "قیمت هر گرم", "unit": "قیمت واحد"}[sell_type]
        new_id = f"custom_{int(datetime.now().timestamp())}"
        insert_product(new_id, category, name, price, unit_desc, 0, "", sell_type)
        data["admin_edit_id"] = new_id
        set_session(user_id, ADMIN_ADD_PHOTO, data)
        message.reply(
            f"✅ محصول «{name}» با موفقیت اضافه شد.\n\nاگه می‌خواید عکسش رو هم الان بفرستید، همینجا بفرستید، یا رد کنید:",
            inline_keypad=kb_skip_photo(),
        )
        return

    if state == ADMIN_AWAIT_CARD:
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        if len(lines) < 3:
            message.reply("لطفاً حداقل ۳ خط بفرستید: شماره کارت / شبا / نام صاحب حساب")
            return
        slot = data.get("card_slot", "a")
        set_setting(f"card_{slot}_number", lines[0])
        set_setting(f"card_{slot}_sheba", lines[1])
        set_setting(f"card_{slot}_holder", lines[2])
        if len(lines) >= 4:
            set_setting(f"card_{slot}_label", lines[3])
        message.reply("✅ اطلاعات این حساب به‌روزرسانی شد.")
        set_session(user_id, ADMIN_MENU, {})
        send_admin_menu(bot, message.chat_id)
        return

    if state == ADMIN_AWAIT_INTRO:
        set_setting("intro_text", text)
        message.reply("✅ متن تبلیغ به‌روزرسانی شد.")
        set_session(user_id, ADMIN_MENU, {})
        send_admin_menu(bot, message.chat_id)
        return

    if state == ADMIN_AWAIT_DELIVERY_FEE:
        cleaned = text.replace(",", "").replace("،", "")
        if not cleaned.isdigit():
            message.reply("لطفاً فقط عدد بفرستید، مثلاً: 150000")
            return
        key = data.get("delivery_fee_key", "outside_delivery_fee")
        set_setting(key, cleaned)
        message.reply("✅ هزینه ارسال به‌روزرسانی شد.")
        set_session(user_id, ADMIN_MENU, {})
        send_admin_menu(bot, message.chat_id)
        return

    if state == ADMIN_AWAIT_PACKAGE_DESC:
        update_product_description(SPECIAL_PACKAGE_ID, text)
        message.reply("✅ محتویات پکیج ویژه به‌روزرسانی شد.")
        set_session(user_id, ADMIN_MENU, {})
        send_admin_menu(bot, message.chat_id)
        return


def route_admin_photo(bot: Robot, message: Message, session: dict, file_id: str):
    user_id = str(message.sender_id)
    data = session["data"]
    state = session["state"]
    if state in (ADMIN_AWAIT_PHOTO, ADMIN_ADD_PHOTO):
        item_id = data.get("admin_edit_id")
        update_product_photo(item_id, file_id)
        message.reply("✅ عکس محصول ذخیره شد.")
        set_session(user_id, ADMIN_MENU, {})
        send_admin_menu(bot, message.chat_id)


def route_admin_location(bot: Robot, message: Message, session: dict, lat, lng):
    user_id = str(message.sender_id)
    if session["state"] == ADMIN_AWAIT_SHOP_LOCATION and lat is not None:
        set_setting("shop_lat", str(lat))
        set_setting("shop_lng", str(lng))
        message.reply("✅ لوکیشن مغازه ذخیره شد.")
        set_session(user_id, ADMIN_MENU, {})
        send_admin_menu(bot, message.chat_id)


# ==================================================================
# بخش ۷: راه‌اندازی و روتینگ اصلی
# ==================================================================
def run_keepalive_server():
    """یه وب‌سرور خیلی کوچیک که فقط جواب می‌ده 'ربات روشنه' - کارش اینه که یه
    سرویس رایگان مثل UptimeRobot بتونه هر چند دقیقه بهش سر بزنه تا Replit
    بات رو نخوابونه. این سرور هیچ ربطی به منطق فروش/ادمین نداره."""
    if Flask is None:
        logger.warning("پکیج flask نصب نیست، وب‌سرور بیدارنگه‌دار غیرفعاله. برای فعال‌سازی: pip install flask")
        return

    app = Flask(__name__)

    @app.route("/")
    def home():
        return "ربات روبیکا روشنه ✅"

    port = int(os.environ.get("PORT", 3000))
    app.run(host="0.0.0.0", port=port)


def main():
    init_db()

    # وب‌سرور کوچیک بیدارنگه‌دار رو توی یه ترد جدا اجرا می‌کنیم تا bot.run()
    # (که خودش تا ابد در حال اجراست) بلاک نشه
    threading.Thread(target=run_keepalive_server, daemon=True).start()

    bot = Robot(token=BOT_TOKEN)

    try:
        bot.set_commands([
            {"command": "start", "description": "🏠 بازگشت به منوی اصلی"},
            {"command": "cart", "description": "🛒 مشاهده سبد خرید"},
            {"command": "myinfo", "description": "👤 اطلاعات و سفارش‌های من"},
            {"command": "cancel", "description": "🔙 لغو مرحله فعلی"},
            {"command": "admin", "description": "🔧 پنل مدیریت (فقط ادمین)"},
        ])
    except Exception as e:
        logger.warning(f"ثبت دستورات ناموفق بود: {e}")

    @bot.on_message(commands=["start"])
    def _start(bot: Robot, message: Message):
        handle_start(bot, message)

    @bot.on_message(commands=["cancel"])
    def _cancel(bot: Robot, message: Message):
        handle_cancel(bot, message)

    @bot.on_message(commands=["cart"])
    def _cart(bot: Robot, message: Message):
        handle_cart_cmd(bot, message)

    @bot.on_message(commands=["myinfo"])
    def _myinfo(bot: Robot, message: Message):
        handle_myinfo_cmd(bot, message)

    @bot.on_message(commands=["admin"])
    def _admin(bot: Robot, message: Message):
        handle_admin_entry(bot, message)

    @bot.on_message(commands=["backup"])
    def _backup(bot: Robot, message: Message):
        handle_admin_backup(bot, message)

    @bot.on_message(commands=["myid"])
    def _myid(bot: Robot, message: Message):
        # این دستور موقتیه، فقط برای پیدا کردن آیدی خودتون - بعد از گرفتن آیدی
        # می‌تونید این هندلر رو حذف کنید (اختیاریه، ضرری هم نداره بمونه)
        message.reply(f"آیدی/گوید شما: {message.sender_id}")

    @bot.on_message()
    def _catch_all(bot: Robot, message: Message):
        text = message.text or ""
        if text.startswith("/"):
            return  # قبلاً توسط هندلرهای commands= بالا پردازش شده

        user_id = str(message.sender_id)
        session = get_session(user_id)
        state = session["state"]

        # ۱) عکس/فایل - بالاترین اولویت (رسید پرداخت یا عکس محصول در پنل ادمین)
        file_id = extract_incoming_file_id(message)
        if file_id:
            if is_admin(user_id) and state in (ADMIN_AWAIT_PHOTO, ADMIN_ADD_PHOTO):
                route_admin_photo(bot, message, session, file_id)
                return
            if state == AWAITING_RECEIPT:
                handle_receive_receipt(bot, message, session, file_id)
                return
            return

        # ۲) لوکیشن (فقط برای ثبت لوکیشن مغازه توسط ادمین)
        lat, lng = extract_incoming_location(message)
        if lat is not None:
            if is_admin(user_id) and state == ADMIN_AWAIT_SHOP_LOCATION:
                route_admin_location(bot, message, session, lat, lng)
            return

        # ۳) شماره تماس (دکمه «ارسال شماره تماس من»)
        phone = extract_incoming_phone(message)
        if phone and state == AWAITING_PHONE:
            handle_receive_phone(bot, message, session, phone)
            return

        # ۴) مسیرهای متنیِ پنل ادمین
        if is_admin(user_id) and state in (
            ADMIN_AWAIT_PRICE, ADMIN_AWAIT_NAME, ADMIN_ADD_NAME, ADMIN_ADD_PRICE,
            ADMIN_AWAIT_CARD, ADMIN_AWAIT_INTRO, ADMIN_AWAIT_DELIVERY_FEE, ADMIN_AWAIT_PACKAGE_DESC,
        ):
            route_admin_text(bot, message, session)
            return

        # ۵) مسیرهای متنیِ فروش
        if state == AWAITING_CUSTOM_QTY:
            handle_receive_custom_qty(bot, message, session)
            return
        if state == AWAITING_ADDR:
            handle_receive_address(bot, message, session)
            return
        if state == AWAITING_PHONE:
            # کاربر شماره رو به‌صورت متن فرستاده (fallback اگه دکمه کار نکرد)
            digits = re.sub(r"\D", "", text)
            if len(digits) >= 10:
                handle_receive_phone(bot, message, session, digits)
                return

        # پیش‌فرض: منوی اصلی
        send_main_menu(bot, message.chat_id)

    @bot.on_callback()
    def _callback(bot: Robot, message: Message):
        button_id = message.aux_data.button_id
        user_id = str(message.sender_id)
        session = get_session(user_id)
        state = session["state"]

        if button_id == "noop":
            return

        # --- پنل ادمین ---
        if is_admin(user_id) and (state.startswith("ADMIN") or button_id.startswith(("adm_", "admp_", "admn_", "admph_", "addcat_", "addsell_", "addphoto_", "admdel", "reorder", "cardslot_"))):
            route_admin_callback(bot, message, session, button_id)
            return

        # --- منوی اصلی و فروش ---
        if button_id == "quick_order":
            handle_quick_order(bot, message)
        elif button_id.startswith("cat_"):
            handle_show_category(bot, message.chat_id, button_id.replace("cat_", ""))
            set_session(user_id, BROWSING, session["data"])
        elif button_id.startswith("catnav_"):
            _, cat, idx = button_id.split("_")
            handle_category_nav(bot, message.chat_id, cat, int(idx))
        elif button_id.startswith("prod_"):
            handle_show_product(bot, message.chat_id, button_id.replace("prod_", ""))
            set_session(user_id, BROWSING, session["data"])
        elif button_id.startswith("customqty_"):
            handle_ask_custom_qty(bot, message, button_id.replace("customqty_", ""))
        elif button_id.startswith("qty_"):
            parts = button_id.split("_")
            qty = int(parts[-1])
            item_id = "_".join(parts[1:-1])
            finalize_add_to_cart(bot, user_id, message.chat_id, item_id, qty)
        elif button_id == "view_cart":
            handle_view_cart(bot, message)
        elif button_id == "clear_cart":
            handle_clear_cart(bot, message)
        elif button_id == "checkout":
            handle_checkout_start(bot, message)
        elif button_id.startswith("zone_") and state == AWAITING_ZONE:
            handle_receive_zone(bot, message, session, button_id.replace("zone_", ""))
        elif button_id.startswith("paidacc_") and state == AWAITING_PAYMENT_ACCOUNT:
            finalize_order_with_account(bot, message, session, button_id.replace("paidacc_", ""))
        elif button_id == "referral_info":
            handle_referral_info(bot, message)
        elif button_id == "contact_us":
            handle_contact_us(bot, message)
        elif button_id == "back_main":
            set_session(user_id, MAIN_MENU, session["data"])
            send_main_menu(bot, message.chat_id)
        else:
            message.reply("این دکمه دیگه معتبر نیست.")

    logger.info("ربات روبیکا در حال اجراست...")
    bot.run()


if __name__ == "__main__":
    main()
