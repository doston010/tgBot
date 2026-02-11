import logging
import asyncio
import sqlite3
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.exceptions import TelegramBadRequest

# =========================================================
# 🛠 KONFIGURATSIYA
# =========================================================
TOKEN = "7773158658:AAH-_2q-LOtmM0ksnspO0rEf5Om3Oi5V0xk"
ADMIN_ID = 7759936517 

logging.basicConfig(level=logging.INFO)
bot = Bot(token=TOKEN)
dp = Dispatcher(storage=MemoryStorage())

class States(StatesGroup):
    fill_amount = State() 
    fill_photo = State()  
    get_game_id = State() 
    # Admin states
    edit_price_key = State()
    edit_price_value = State()
    edit_card = State()
    add_channel = State()

# =========================================================
# 🗄 MA'LUMOTLAR BAZASI
# =========================================================
def init_db():
    conn = sqlite3.connect('kapi_stars.db')
    cursor = conn.cursor()
    cursor.execute('CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)')
    cursor.execute('CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, balance INTEGER DEFAULT 0)')
    cursor.execute('CREATE TABLE IF NOT EXISTS channels (channel_id TEXT PRIMARY KEY, url TEXT)')
    
    rate = 12310 * 1.01
    mlbb_prices = ",".join([f"{n}:{int(p * rate)}" for n, p in [("86 💎", 1.99), ("172 💎", 3.99), ("257 💎", 5.99), ("344 💎", 7.99), ("514 💎", 11.99), ("706 💎", 15.99), ("1050 💎", 23.99), ("1412 💎", 31.99), ("2195 💎", 47.99), ("3688 💎", 79.99), ("5532 💎", 119.99)]])
    uc_prices = ",".join([f"{n}:{int(p * rate)}" for n, p in [("60 UC", 0.99), ("120 UC", 1.99), ("180 UC", 2.99), ("325 UC", 4.99), ("660 UC", 9.99), ("1800 UC", 24.99), ("3850 UC", 49.99), ("8100 UC", 99.99)]])
    ff_prices = ",".join([f"{n}:{int(p * rate)}" for n, p in [("100 💎", 0.99), ("310 💎", 2.99), ("520 💎", 4.99), ("1060 💎", 9.99), ("2180 💎", 19.99), ("5600 💎", 49.99), ("11200 💎", 99.99)]])
    gold_prices = ",".join([f"{n}:{int(p * rate)}" for n, p in [("100 Gold", 0.99), ("500 Gold", 4.99), ("1000 Gold", 9.99), ("2000 Gold", 19.99), ("3000 Gold", 29.99), ("Gold Pass", 9.99)]])

    defaults = [
        ('gold_prices', gold_prices),
        ('uc_prices', uc_prices),
        ('ff_prices', ff_prices),
        ('mlbb_prices', mlbb_prices),
        ('premium_prices', '1 oy:45000,1 yil:450000'), 
        ('stars_prices', '50:15000,100:30000'),      
        ('card_number', '8600 0000 0000 0000'),
        ('usd_rate', '12310') 
    ]
    for key, val in defaults:
        cursor.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (key, val))
    conn.commit()
    conn.close()

def get_setting(key):
    conn = sqlite3.connect('kapi_stars.db')
    res = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    conn.close()
    return res[0] if res else None

def update_user_balance(user_id, amount):
    conn = sqlite3.connect('kapi_stars.db')
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, user_id))
    conn.commit()
    conn.close()

def get_balance(user_id):
    conn = sqlite3.connect('kapi_stars.db')
    cursor = conn.cursor()
    cursor.execute("SELECT balance FROM users WHERE user_id=?", (user_id,))
    res = cursor.fetchone()
    conn.close()
    return res[0] if res else 0

# =========================================================
# 🛡 MAJBURIY OBUNA
# =========================================================
async def check_subscription(user_id):
    if user_id == ADMIN_ID: return True
    conn = sqlite3.connect('kapi_stars.db')
    channels = conn.execute("SELECT channel_id FROM channels").fetchall()
    conn.close()
    
    for (cid,) in channels:
        try:
            member = await bot.get_chat_member(chat_id=cid, user_id=user_id)
            if member.status in ["left", "kicked"]:
                return False
        except:
            continue
    return True

def sub_keyboard():
    conn = sqlite3.connect('kapi_stars.db')
    channels = conn.execute("SELECT url FROM channels").fetchall()
    conn.close()
    builder = InlineKeyboardBuilder()
    for i, (url,) in enumerate(channels, 1):
        builder.row(types.InlineKeyboardButton(text=f"{i}-kanal", url=url))
    builder.row(types.InlineKeyboardButton(text="✅ Tasdiqlash", callback_data="check_sub"))
    return builder.as_markup()

# =========================================================
# 📈 NARXLARNI YANGILASH
# =========================================================
async def update_prices():
    try:
        usd_rate = float(get_setting('usd_rate') or 12310)
        star_price_uzs = (0.02 * usd_rate) * 1.03
        stars_list = [50, 100, 250, 500, 1000]
        stars_val = ",".join([f"{s}:{int(s * star_price_uzs)}" for s in stars_list])
        prem_1m = int((3.99 * usd_rate) * 1.10)
        prem_1y = int((35.99 * usd_rate) * 1.10)
        prem_val = f"1 oy:{prem_1m},1 yil:{prem_1y}"
        conn = sqlite3.connect('kapi_stars.db')
        conn.execute("UPDATE settings SET value=? WHERE key='stars_prices'", (stars_val,))
        conn.execute("UPDATE settings SET value=? WHERE key='premium_prices'", (prem_val,))
        conn.commit()
        conn.close()
    except Exception as e:
        logging.error(f"Narxlarni yangilashda xato: {e}")

# =========================================================
# ⌨️ KLAVIATURALAR
# =========================================================
def main_menu(user_id):
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(text="Stendoff gold ", callback_data="buy_gold_prices"),
                types.InlineKeyboardButton(text="Pubg uc ", callback_data="buy_uc_prices"))
    builder.row(types.InlineKeyboardButton(text="Fire firee ", callback_data="buy_ff_prices"),
                types.InlineKeyboardButton(text="Mlbb ", callback_data="buy_mlbb_prices"))
    builder.row(types.InlineKeyboardButton(text="Telegram premium 🎁", callback_data="buy_premium_prices"),
                types.InlineKeyboardButton(text="Telegram stars 🌟", callback_data="buy_stars_prices"))
    builder.row(types.InlineKeyboardButton(text="💰 Hisobim", callback_data="my_balance"))
    if user_id == ADMIN_ID:
        builder.row(types.InlineKeyboardButton(text="⚙️ ADMIN", callback_data="admin_panel"))
    return builder.as_markup()

def admin_menu():
    builder = InlineKeyboardBuilder()
    builder.row(types.InlineKeyboardButton(text="💰 Narxlarni tahrirlash", callback_data="adm_prices"))
    builder.row(types.InlineKeyboardButton(text="💳 Kartani yangilash", callback_data="adm_card"))
    builder.row(types.InlineKeyboardButton(text="📢 Kanallar (Majburiy obuna)", callback_data="adm_subs"))
    builder.row(types.InlineKeyboardButton(text="📊 Statistika", callback_data="adm_stats"))
    builder.row(types.InlineKeyboardButton(text="⬅️ Orqaga", callback_data="home"))
    return builder.as_markup()

# =========================================================
# 🚀 HANDLERLAR
# =========================================================
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    conn = sqlite3.connect('kapi_stars.db')
    conn.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (message.from_user.id,))
    conn.commit()
    conn.close()
    
    if not await check_subscription(message.from_user.id):
        return await message.answer("Botdan foydalanish uchun kanallarga obuna bo'ling:", reply_markup=sub_keyboard())
        
    await update_prices()
    await message.answer("Xush kelibsiz! Bo'limni tanlang:", reply_markup=main_menu(message.from_user.id))

@dp.callback_query(F.data == "check_sub")
async def check_sub_callback(callback: types.CallbackQuery):
    if await check_subscription(callback.from_user.id):
        await callback.message.delete()
        await callback.message.answer("Obuna tasdiqlandi! Bo'limni tanlang:", reply_markup=main_menu(callback.from_user.id))
    else:
        await callback.answer("Hamma kanallarga obuna bo'lmagansiz!", show_alert=True)

@dp.callback_query(F.data == "my_balance")
async def show_balance(callback: types.CallbackQuery):
    balance = get_balance(callback.from_user.id)
    kb = InlineKeyboardBuilder()
    kb.row(types.InlineKeyboardButton(text="➕ Hisobni to'ldirish", callback_data="top_up"))
    kb.row(types.InlineKeyboardButton(text="⬅️ Orqaga", callback_data="home"))
    await callback.message.edit_text(f"💰 Balansingiz: **{balance:,} so'm**\n🆔 ID: `{callback.from_user.id}`", 
                                    reply_markup=kb.as_markup(), parse_mode="Markdown")

# --- ADMIN PANEL (FAQAT ADMIN UCHUN) ---
@dp.callback_query(F.data == "admin_panel")
async def show_admin_panel(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    await callback.message.edit_text("⚙️ Admin paneliga xush kelibsiz:", reply_markup=admin_menu())

@dp.callback_query(F.data == "adm_stats")
async def admin_stats(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    conn = sqlite3.connect('kapi_stars.db')
    users_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    total_balance = conn.execute("SELECT SUM(balance) FROM users").fetchone()[0] or 0
    conn.close()
    await callback.message.edit_text(f"📊 **Bot statistikasi:**\n\n👤 Jami foydalanuvchilar: {users_count}\n💰 Jami foydalanuvchi balanslari: {total_balance:,} so'm", parse_mode="Markdown", reply_markup=admin_menu())

@dp.callback_query(F.data == "adm_card")
async def admin_edit_card(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID: return
    current = get_setting('card_number')
    await callback.message.answer(f"Hozirgi karta: `{current}`\nYangi karta raqamini yuboring:")
    await state.set_state(States.edit_card)

@dp.message(States.edit_card)
async def process_edit_card(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    conn = sqlite3.connect('kapi_stars.db')
    conn.execute("UPDATE settings SET value=? WHERE key='card_number'", (message.text,))
    conn.commit()
    conn.close()
    await message.answer(f"✅ Karta raqami yangilandi: `{message.text}`", reply_markup=admin_menu())
    await state.clear()

@dp.callback_query(F.data == "adm_subs")
async def admin_subs_list(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    conn = sqlite3.connect('kapi_stars.db')
    channels = conn.execute("SELECT channel_id, url FROM channels").fetchall()
    conn.close()
    
    text = "📢 **Majburiy obuna kanallari:**\n\n"
    kb = InlineKeyboardBuilder()
    for cid, url in channels:
        text += f"🔹 `{cid}` - [Link]({url})\n"
        kb.row(types.InlineKeyboardButton(text=f"❌ O'chirish {cid}", callback_data=f"del_sub_{cid}"))
    kb.row(types.InlineKeyboardButton(text="➕ Kanal qo'shish", callback_data="add_sub"))
    kb.row(types.InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_panel"))
    await callback.message.edit_text(text, parse_mode="Markdown", reply_markup=kb.as_markup(), disable_web_page_preview=True)

@dp.callback_query(F.data == "add_sub")
async def admin_add_sub(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID: return
    await callback.message.answer("Kanal ma'lumotlarini quyidagi formatda yuboring:\n`ID|URL` (Masalan: `-10012345678|https://t.me/kanal_link`)")
    await state.set_state(States.add_channel)

@dp.message(States.add_channel)
async def process_add_channel(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    try:
        cid, url = message.text.split("|")
        conn = sqlite3.connect('kapi_stars.db')
        conn.execute("INSERT INTO channels (channel_id, url) VALUES (?, ?)", (cid.strip(), url.strip()))
        conn.commit()
        conn.close()
        await message.answer("✅ Kanal qo'shildi!", reply_markup=admin_menu())
    except:
        await message.answer("❌ Xato format! Qaytadan urinib ko'ring.")
    await state.clear()

@dp.callback_query(F.data.startswith("del_sub_"))
async def admin_del_sub(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    cid = callback.data.replace("del_sub_", "")
    conn = sqlite3.connect('kapi_stars.db')
    conn.execute("DELETE FROM channels WHERE channel_id=?", (cid,))
    conn.commit()
    conn.close()
    await callback.answer("Kanal o'chirildi.")
    await admin_subs_list(callback)

@dp.callback_query(F.data == "adm_prices")
async def admin_prices_list(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    kb = InlineKeyboardBuilder()
    keys = [('gold_prices', 'Standoff'), ('uc_prices', 'PUBG'), ('ff_prices', 'Free Fire'), ('mlbb_prices', 'MLBB'), ('stars_prices', 'Stars'), ('premium_prices', 'Premium')]
    for k, n in keys:
        kb.row(types.InlineKeyboardButton(text=n, callback_data=f"edit_pr_{k}"))
    kb.row(types.InlineKeyboardButton(text="⬅️ Orqaga", callback_data="admin_panel"))
    await callback.message.edit_text("Qaysi bo'lim narxlarini o'zgartirmoqchisiz?", reply_markup=kb.as_markup())

@dp.callback_query(F.data.startswith("edit_pr_"))
async def admin_edit_price_start(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID: return
    key = callback.data.replace("edit_pr_", "")
    current = get_setting(key)
    await state.update_data(edit_key=key)
    await callback.message.answer(f"Hozirgi narxlar:\n`{current}`\n\nYangi narxlarni quyidagi formatda yuboring:\n`Nomi:Narxi,Nomi:Narxi` (Masalan: `60 UC:15000,120 UC:30000`)")
    await state.set_state(States.edit_price_value)

@dp.message(States.edit_price_value)
async def process_edit_price(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    data = await state.get_data()
    key = data['edit_key']
    conn = sqlite3.connect('kapi_stars.db')
    conn.execute("UPDATE settings SET value=? WHERE key=?", (message.text, key))
    conn.commit()
    conn.close()
    await message.answer("✅ Narxlar yangilandi!", reply_markup=admin_menu())
    await state.clear()

# --- SOTIB OLISH HANDLERLARI ---
@dp.callback_query(F.data.startswith("buy_"))
async def show_items(callback: types.CallbackQuery):
    if not await check_subscription(callback.from_user.id):
        return await callback.message.answer("Botdan foydalanish uchun kanallarga obuna bo'ling:", reply_markup=sub_keyboard())
    key = callback.data.replace("buy_", "")
    prices = get_setting(key)
    kb = InlineKeyboardBuilder()
    for p in prices.split(','):
        try:
            name, price = p.split(':')
            kb.row(types.InlineKeyboardButton(text=f"{name} — {int(price):,} so'm", callback_data=f"ord|{key}|{name}|{price}"))
        except: continue
    kb.row(types.InlineKeyboardButton(text="⬅️ Orqaga", callback_data="home"))
    await callback.message.edit_text("Paketni tanlang:", reply_markup=kb.as_markup())

@dp.callback_query(F.data.startswith("ord|"))
async def ask_id(callback: types.CallbackQuery, state: FSMContext):
    parts = callback.data.split("|")
    key, name, price = parts[1], parts[2], parts[3]
    user_bal = get_balance(callback.from_user.id)
    if user_bal < int(price):
        kb = InlineKeyboardBuilder()
        kb.row(types.InlineKeyboardButton(text="➕ Hisobni to'ldirish", callback_data="top_up"))
        kb.row(types.InlineKeyboardButton(text="⬅️ Orqaga", callback_data="home"))
        return await callback.message.edit_text(f"❌ Balansingizda mablag' yetarli emas!\n💰 Kerakli summa: {int(price):,} so'm\n💳 Balansingiz: {user_bal:,} so'm\n\nIltimos, hisobingizni to'ldiring.", reply_markup=kb.as_markup())
    await state.update_data(item_key=key, item_name=name, item_price=price)
    text = "Telegram ID yoki @username yuboring:" if "stars" in key or "premium" in key else "O'yin ID raqamini yuboring:"
    await callback.message.answer(f"📦 {name} tanlandi.\n📝 {text}")
    await state.set_state(States.get_game_id)

@dp.message(States.get_game_id)
async def confirm_purchase(message: types.Message, state: FSMContext):
    data = await state.get_data()
    target_id = message.text
    await state.update_data(target_id=target_id)
    kb = InlineKeyboardBuilder()
    kb.row(types.InlineKeyboardButton(text="✅ Tasdiqlash", callback_data="final_buy"),
           types.InlineKeyboardButton(text="❌ Bekor qilish", callback_data="home"))
    await message.answer(f"❓ **Xaridni tasdiqlaysizmi?**\n\n🔹 Paket: {data['item_name']}\n🔹 Manzil: `{target_id}`\n💰 Narxi: {int(data['item_price']):,} so'm", reply_markup=kb.as_markup(), parse_mode="Markdown")

@dp.callback_query(F.data == "final_buy")
async def process_final_buy(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if not data: return await callback.answer("Xatolik!")
    price = int(data['item_price'])
    user_id = callback.from_user.id
    if get_balance(user_id) < price:
        await state.clear()
        return await callback.message.edit_text("❌ Balans yetarli emas.")
    update_user_balance(user_id, -price)
    admin_msg = f"🆕 **YANGI BUYURTMA**\n👤 Kimdan: {callback.from_user.full_name} (@{callback.from_user.username})\n🆔 ID: `{user_id}`\n🎮 Tur: {data['item_key']}\n📦 Paket: {data['item_name']}\n🎯 Manzil: `{data['target_id']}`"
    try: await bot.send_message(ADMIN_ID, admin_msg, parse_mode="Markdown")
    except: pass
    await callback.message.edit_text("✅ Sizning so'rovingiz qabul qilindi. 4 soat ichida ko'rib chiqiladi.\n💰 Hisobingizdan pul yechildi.")
    await state.clear()

# --- HISOB TO'LDIRISH ---
@dp.callback_query(F.data == "top_up")
async def top_up_start(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("To'ldirmoqchi bo'lgan summani kiriting (masalan: 10000):")
    await state.set_state(States.fill_amount)

@dp.message(States.fill_amount)
async def fill_amt(message: types.Message, state: FSMContext):
    if not message.text.isdigit(): return await message.answer("Faqat raqam!")
    amount = int(message.text)
    fee = amount * 0.0012
    total = amount + fee
    card = get_setting('card_number')
    await state.update_data(amt=amount, total=total)
    await message.answer(f"💳 Karta: `{card}`\n💰 Summa: {amount:,} so'm\n➕ Komissiya (0.12%): {fee} so'm\n🚀 To'lov: **{total:,} so'm**\n\n⚠️ Chekni rasm ko'rinishida yuboring!", parse_mode="Markdown")
    await state.set_state(States.fill_photo)

@dp.message(States.fill_photo, F.photo)
async def fill_photo(message: types.Message, state: FSMContext):
    data = await state.get_data()
    kb = InlineKeyboardBuilder()
    kb.row(types.InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"ok_{message.from_user.id}_{data['amt']}"),
           types.InlineKeyboardButton(text="❌ Rad etish", callback_data=f"no_{message.from_user.id}"))
    caption = f"💰 To'lov: {data['amt']:,} so'm\n👤 Foydalanuvchi: {message.from_user.full_name}\n🆔 ID: {message.from_user.id}"
    await bot.send_photo(ADMIN_ID, message.photo[-1].file_id, caption=caption, reply_markup=kb.as_markup())
    await message.answer("✅ Chek adminga yuborildi.")
    await state.clear()

@dp.callback_query(F.data.startswith("ok_"))
async def admin_ok(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    _, uid, amt = callback.data.split("_")
    update_user_balance(int(uid), int(amt))
    await bot.send_message(uid, f"✅ Hisobingiz {int(amt):,} so'mga to'ldirildi!")
    await callback.message.edit_caption(caption=f"✅ Tasdiqlandi: {amt} so'm")

@dp.callback_query(F.data.startswith("no_"))
async def admin_no(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID: return
    _, uid = callback.data.split("_")
    await bot.send_message(uid, "❌ To'lovingiz rad etildi.")
    await callback.message.edit_caption(caption="❌ Rad etildi")

@dp.callback_query(F.data == "home")
async def go_home(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    if not await check_subscription(callback.from_user.id):
        return await callback.message.answer("Botdan foydalanish uchun kanallarga obuna bo'ling:", reply_markup=sub_keyboard())
    await callback.message.edit_text("Asosiy menyu:", reply_markup=main_menu(callback.from_user.id))

async def main():
    init_db()
    await update_prices()
    print("Bot ishga tushdi...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
