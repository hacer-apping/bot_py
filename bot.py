import asyncio
import logging
import os
import json
from aiohttp import web
from telethon import TelegramClient, events
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, StateFilter
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

# ===========================
# ========== الإعدادات =======
# ===========================
API_ID = int(os.environ.get('API_ID', 35866755))
API_HASH = os.environ.get('API_HASH', 'a40825eeb71ecc77a29159c8c233b802')
PHONE_NUMBER = os.environ.get('PHONE_NUMBER', '+967784374974')
BOT_TOKEN = os.environ.get('BOT_TOKEN', 'your_bot_token')
ADMIN_IDS = [int(x) for x in os.environ.get('ADMIN_IDS', '123456789').split(',')]
SESSION_NAME = 'sager_personal'
CONFIG_FILE = 'config.json'
PORT = int(os.environ.get('PORT', 10000))

DEFAULT_AD = """📲 𝑺𝑨𝑸𝑬𝑹 | خدمات هكر واختراق #

# نقدم لك حلولاً تقنية سريعة وآمنة في عالم الاختراق والاسترجاع:

# اختراق الهواتف:
   - الوصول عن بعد (Remote Access)
   - عمل فورمات وحذف كل بيانات وملفات الهاتف عن بعد.
   - سحب بيانات وملفات من الهاتف عن بعد وبطرق سريه.

# إدارة الحسابات:
   - اختراق حسابات التواصل الاجتماعي
   - استرجاع حسابات مفقودة
   - تبنيد وغلق حسابات (بند)

# خدمات إضافية:
   - تبنيد وغلق مواقع وصفحات الويب
   - توفير وبيع بوتات وتطبيقات الاختراق والتجسس ع الهواتف عن بعد وبكل سريه.

# لماذا نحن؟
سرعة التنفيذ، سرية تامة، وأسعار مناسبه

📩 للطلب والاستفسار:
👉🏻 💻 @OX_U1

📢 تابع قناتنا لآخر العروض والخدمات:
👉🏻 @aoot2"""

DEFAULT_CONFIG = {
    'ad_message': DEFAULT_AD,
    'auto_interval': 300,
    'auto_enabled': False,
    'reply_enabled': True,
    'reply_cooldown': 600,
    'delay_between_messages': 2,
    'max_concurrent': 3,
    'muted_groups': [],
    'admin_ids': ADMIN_IDS
}


def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            cfg = json.load(f)
            for key, value in DEFAULT_CONFIG.items():
                if key not in cfg:
                    cfg[key] = value
            return cfg
    return DEFAULT_CONFIG.copy()


def save_config(cfg):
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


config = load_config()

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ===========================
# ====== سيرفر HTTP =========
# ===========================
async def health_check(request):
    return web.Response(text="SAQER Bot is running! ✅")

async def start_http_server():
    app = web.Application()
    app.router.add_get('/', health_check)
    app.router.add_get('/health', health_check)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', PORT)
    await site.start()
    logger.info(f"🌐 HTTP server running on port {PORT}")


# ===========================
# ======== Userbot =========
# ===========================
user_client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
last_reply_time = {}
all_groups = {}


async def send_ad(chat_id, title):
    sem = asyncio.Semaphore(config['max_concurrent'])
    async with sem:
        try:
            await asyncio.sleep(config['delay_between_messages'])
            await user_client.send_message(chat_id, config['ad_message'])
            logger.info(f"✅ [{title}] تم الإرسال")
        except Exception as e:
            logger.error(f"❌ [{title}] خطأ: {e}")


@user_client.on(events.NewMessage)
async def handle_new_message(event):
    if not config['reply_enabled']:
        return
    if not event.is_group:
        return
    if event.out:
        return
    if event.chat_id in config['muted_groups']:
        return

    sender = await event.get_sender()
    if sender and getattr(sender, 'bot', False):
        return

    chat_id = event.chat_id
    now = asyncio.get_event_loop().time()

    if chat_id in last_reply_time:
        if now - last_reply_time[chat_id] < config['reply_cooldown']:
            return

    chat = await event.get_chat()
    last_reply_time[chat_id] = now
    asyncio.create_task(send_ad(chat_id, chat.title))


async def auto_broadcast_loop():
    while True:
        if config['auto_enabled']:
            for chat_id, title in list(all_groups.items()):
                if chat_id not in config['muted_groups']:
                    asyncio.create_task(send_ad(chat_id, title))
            await asyncio.sleep(config['auto_interval'])
        else:
            await asyncio.sleep(10)


async def collect_groups():
    all_groups.clear()
    async for dialog in user_client.iter_dialogs():
        if dialog.is_group:
            all_groups[dialog.id] = dialog.title
    logger.info(f"📋 تم جمع {len(all_groups)} مجموعة")


# ===========================
# ======= بوت التحكم ========
# ===========================
control_bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


class EditState(StatesGroup):
    waiting_ad = State()
    waiting_interval = State()
    waiting_cooldown = State()
    waiting_delay = State()
    waiting_concurrent = State()


def is_admin(uid):
    return uid in config['admin_ids'] or uid in ADMIN_IDS


def main_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📝 عرض الإعلان", callback_data="view_ad")],
        [InlineKeyboardButton(text="✏️ تعديل الإعلان", callback_data="edit_ad")],
        [InlineKeyboardButton(text="🔄 إعادة تعيين", callback_data="reset_ad")],
        [InlineKeyboardButton(text="🔁 النشر التلقائي", callback_data="auto_menu")],
        [InlineKeyboardButton(text="💬 الرد التلقائي", callback_data="reply_menu")],
        [InlineKeyboardButton(text="🔇 كتم مجموعة", callback_data="mute_list")],
        [InlineKeyboardButton(text="🔊 إلغاء كتم", callback_data="unmute_list")],
        [InlineKeyboardButton(text="⚙️ الإعدادات", callback_data="settings_menu")],
        [InlineKeyboardButton(text="📊 الحالة", callback_data="status")],
        [InlineKeyboardButton(text="📤 إرسال الآن", callback_data="send_now")],
    ])


def auto_kb():
    status = "🟢 مفعّل" if config['auto_enabled'] else "🔴 معطّل"
    mins = config['auto_interval'] // 60
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"📊 الحالة: {status}", callback_data="auto_toggle")],
        [InlineKeyboardButton(text=f"⏱ الفترة: {mins} دقيقة", callback_data="auto_set_interval")],
        [InlineKeyboardButton(text="📤 نشر الآن", callback_data="auto_send_all")],
        [InlineKeyboardButton(text="🔙 رجوع", callback_data="back_main")],
    ])


def reply_kb():
    status = "🟢 مفعّل" if config['reply_enabled'] else "🔴 معطّل"
    sec = config['reply_cooldown']
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"📊 الحالة: {status}", callback_data="reply_toggle")],
        [InlineKeyboardButton(text=f"⏱ التهدئة: {sec} ثانية", callback_data="reply_set_cooldown")],
        [InlineKeyboardButton(text="🔙 رجوع", callback_data="back_main")],
    ])


def settings_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"⌛ التأخير: {config['delay_between_messages']} ثانية", callback_data="set_delay")],
        [InlineKeyboardButton(text=f"📡 التوازي: {config['max_concurrent']}", callback_data="set_concurrent")],
        [InlineKeyboardButton(text="🔄 تحديث المجموعات", callback_data="refresh_groups")],
        [InlineKeyboardButton(text="🔙 رجوع", callback_data="back_main")],
    ])


def back_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 رجوع", callback_data="back_main")]
    ])


def mute_list_kb(action):
    buttons = []
    for gid, title in sorted(all_groups.items(), key=lambda x: x[1]):
        icon = "🔇" if gid in config['muted_groups'] else "🔊"
        buttons.append([InlineKeyboardButton(text=f"{icon} {title}", callback_data=f"{action}_{gid}")])
    buttons.append([InlineKeyboardButton(text="🔙 رجوع", callback_data="back_main")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def confirm_reset_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ نعم", callback_data="confirm_reset_yes"),
            InlineKeyboardButton(text="❌ لا", callback_data="back_main")
        ]
    ])


@dp.message(Command('start'))
async def cmd_start(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ لست مسؤولاً")
        return
    if message.from_user.id not in config['admin_ids']:
        config['admin_ids'].append(message.from_user.id)
        save_config(config)

    await message.answer(
        f"👋 أهلاً بك في لوحة تحكم SAQER\n\n"
        f"📊 المجموعات: {len(all_groups)}\n"
        f"🔁 تلقائي: {'🟢' if config['auto_enabled'] else '🔴'} | "
        f"💬 رد: {'🟢' if config['reply_enabled'] else '🔴'}\n\n"
        f"اختر إجراء:",
        reply_markup=main_kb()
    )


@dp.message(Command('id'))
async def cmd_id(message: types.Message):
    await message.answer(f"🆔 `{message.from_user.id}`", parse_mode='Markdown')


@dp.message(Command('groups'))
async def cmd_groups(message: types.Message):
    if not is_admin(message.from_user.id):
        return
    text = "📋 قائمة المجموعات:\n\n"
    for gid, title in sorted(all_groups.items(), key=lambda x: x[1]):
        muted = "🔇" if gid in config['muted_groups'] else "🔊"
        text += f"{muted} {title}\n"
    if len(text) > 4000:
        await message.answer(text[:4000])
        await message.answer(text[4000:])
    else:
        await message.answer(text)


@dp.callback_query()
async def handle_cb(callback: CallbackQuery, state: FSMContext):
    data = callback.data

    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ لست مسؤولاً", show_alert=True)
        return

    if data == "back_main":
        await callback.message.edit_text("🎛 لوحة التحكم:", reply_markup=main_kb())
        await callback.answer()
        return

    if data == "view_ad":
        await callback.message.edit_text(f"📝 الإعلان:\n\n{config['ad_message']}", reply_markup=back_kb())
        await callback.answer()

    elif data == "edit_ad":
        await state.set_state(EditState.waiting_ad)
        await callback.message.edit_text("✏️ أرسل الإعلان الجديد:", reply_markup=back_kb())
        await callback.answer()

    elif data == "reset_ad":
        await callback.message.edit_text("⚠️ هل تريد إعادة تعيين الإعلان؟", reply_markup=confirm_reset_kb())
        await callback.answer()

    elif data == "confirm_reset_yes":
        config['ad_message'] = DEFAULT_AD
        save_config(config)
        await callback.message.edit_text("✅ تم إعادة تعيين الإعلان", reply_markup=back_kb())
        await callback.answer()

    elif data == "auto_menu":
        await callback.message.edit_text("🔁 النشر التلقائي:", reply_markup=auto_kb())
        await callback.answer()

    elif data == "auto_toggle":
        config['auto_enabled'] = not config['auto_enabled']
        save_config(config)
        status = "🟢 تم التفعيل" if config['auto_enabled'] else "🔴 تم الإيقاف"
        await callback.answer(status)
        await callback.message.edit_text(f"🔁 النشر التلقائي: {status}", reply_markup=auto_kb())

    elif data == "auto_set_interval":
        await state.set_state(EditState.waiting_interval)
        mins = config['auto_interval'] // 60
        await callback.message.edit_text(
            f"⏱ أرسل الفترة الجديدة بالدقائق:\n\nالحالية: {mins} دقيقة\n\nمثال: 5",
            reply_markup=back_kb()
        )
        await callback.answer()

    elif data == "auto_send_all":
        count = 0
        for chat_id, title in all_groups.items():
            if chat_id not in config['muted_groups']:
                asyncio.create_task(send_ad(chat_id, title))
                count += 1
        await callback.answer(f"📤 جاري الإرسال في {count} مجموعة")

    elif data == "reply_menu":
        await callback.message.edit_text("💬 الرد التلقائي:", reply_markup=reply_kb())
        await callback.answer()

    elif data == "reply_toggle":
        config['reply_enabled'] = not config['reply_enabled']
        save_config(config)
        status = "🟢 تم التفعيل" if config['reply_enabled'] else "🔴 تم الإيقاف"
        await callback.answer(status)
        await callback.message.edit_text(f"💬 الرد التلقائي: {status}", reply_markup=reply_kb())

    elif data == "reply_set_cooldown":
        await state.set_state(EditState.waiting_cooldown)
        await callback.message.edit_text(
            f"⏱ أرسل التهدئة الجديدة بالثواني:\n\nالحالية: {config['reply_cooldown']} ثانية\n\nمثال: 300",
            reply_markup=back_kb()
        )
        await callback.answer()

    elif data == "mute_list":
        await callback.message.edit_text("🔇 اختر مجموعة للكتم:", reply_markup=mute_list_kb("mute"))
        await callback.answer()

    elif data == "unmute_list":
        await callback.message.edit_text("🔊 اختر مجموعة لإلغاء الكتم:", reply_markup=mute_list_kb("unmute"))
        await callback.answer()

    elif data.startswith("mute_") and data != "mute_list":
        try:
            gid = int(data.replace("mute_", ""))
        except ValueError:
            await callback.answer("❌ خطأ", show_alert=True)
            return
        if gid not in config['muted_groups']:
            config['muted_groups'].append(gid)
        save_config(config)
        await callback.answer(f"🔇 تم كتم {all_groups.get(gid, gid)}")
        await callback.message.edit_text("🔇 اختر مجموعة للكتم:", reply_markup=mute_list_kb("mute"))

    elif data.startswith("unmute_") and data != "unmute_list":
        try:
            gid = int(data.replace("unmute_", ""))
        except ValueError:
            await callback.answer("❌ خطأ", show_alert=True)
            return
        if gid in config['muted_groups']:
            config['muted_groups'].remove(gid)
        save_config(config)
        await callback.answer(f"🔊 تم إلغاء كتم {all_groups.get(gid, gid)}")
        await callback.message.edit_text("🔊 اختر مجموعة لإلغاء الكتم:", reply_markup=mute_list_kb("unmute"))

    elif data == "settings_menu":
        await callback.message.edit_text("⚙️ الإعدادات:", reply_markup=settings_kb())
        await callback.answer()

    elif data == "set_delay":
        await state.set_state(EditState.waiting_delay)
        await callback.message.edit_text(
            f"⌛ أرسل التأخير بالثواني:\n\nالحالي: {config['delay_between_messages']} ثانية\n\nمثال: 2",
            reply_markup=back_kb()
        )
        await callback.answer()

    elif data == "set_concurrent":
        await state.set_state(EditState.waiting_concurrent)
        await callback.message.edit_text(
            f"📡 أرسل عدد التوازي (1-20):\n\nالحالي: {config['max_concurrent']}",
            reply_markup=back_kb()
        )
        await callback.answer()

    elif data == "refresh_groups":
        await collect_groups()
        await callback.answer(f"✅ تم التحديث: {len(all_groups)} مجموعة")

    elif data == "status":
        muted_count = len(config['muted_groups'])
        auto_st = "🟢 مفعّل" if config['auto_enabled'] else "🔴 معطّل"
        reply_st = "🟢 مفعّل" if config['reply_enabled'] else "🔴 معطّل"
        await callback.message.edit_text(
            f"📊 حالة النظام:\n\n"
            f"📋 المجموعات: {len(all_groups)}\n"
            f"🔇 مكتومة: {muted_count}\n\n"
            f"🔁 النشر التلقائي:\n"
            f"   الحالة: {auto_st}\n"
            f"   الفترة: {config['auto_interval'] // 60} دقيقة\n\n"
            f"💬 الرد التلقائي:\n"
            f"   الحالة: {reply_st}\n"
            f"   التهدئة: {config['reply_cooldown']} ثانية\n\n"
            f"⌛ التأخير: {config['delay_between_messages']} ثانية\n"
            f"📡 التوازي: {config['max_concurrent']}",
            reply_markup=back_kb()
        )
        await callback.answer()

    elif data == "send_now":
        count = 0
        for chat_id, title in all_groups.items():
            if chat_id not in config['muted_groups']:
                asyncio.create_task(send_ad(chat_id, title))
                count += 1
        await callback.answer(f"📤 جاري الإرسال في {count} مجموعة")


@dp.message(F.text, StateFilter(EditState.waiting_ad))
async def process_ad(message: types.Message, state: FSMContext):
    config['ad_message'] = message.text
    save_config(config)
    await state.clear()
    await message.answer("✅ تم تعديل الإعلان!", reply_markup=main_kb())


@dp.message(F.text, StateFilter(EditState.waiting_interval))
async def process_interval(message: types.Message, state: FSMContext):
    try:
        mins = int(message.text)
        if mins < 1:
            raise ValueError
        config['auto_interval'] = mins * 60
        save_config(config)
        await state.clear()
        await message.answer(f"✅ الفترة: كل {mins} دقيقة", reply_markup=main_kb())
    except ValueError:
        await message.answer("❌ أرسل رقم صحيح (1 أو أكثر)")


@dp.message(F.text, StateFilter(EditState.waiting_cooldown))
async def process_cooldown(message: types.Message, state: FSMContext):
    try:
        val = int(message.text)
        if val < 30:
            raise ValueError
        config['reply_cooldown'] = val
        save_config(config)
        await state.clear()
        await message.answer(f"✅ التهدئة: {val} ثانية", reply_markup=main_kb())
    except ValueError:
        await message.answer("❌ أرسل رقم صحيح أكبر من 30")


@dp.message(F.text, StateFilter(EditState.waiting_delay))
async def process_delay(message: types.Message, state: FSMContext):
    try:
        val = float(message.text)
        if val < 0.5:
            raise ValueError
        config['delay_between_messages'] = val
        save_config(config)
        await state.clear()
        await message.answer(f"✅ التأخير: {val} ثانية", reply_markup=main_kb())
    except ValueError:
        await message.answer("❌ أرسل رقم صحيح أكبر من 0.5")


@dp.message(F.text, StateFilter(EditState.waiting_concurrent))
async def process_concurrent(message: types.Message, state: FSMContext):
    try:
        val = int(message.text)
        if val < 1 or val > 20:
            raise ValueError
        config['max_concurrent'] = val
        save_config(config)
        await state.clear()
        await message.answer(f"✅ التوازي: {val}", reply_markup=main_kb())
    except ValueError:
        await message.answer("❌ أرسل رقم بين 1 و 20")


# ===========================
# ======= التشغيل ===========
# ===========================
async def main():
    await start_http_server()

    await user_client.start(phone=PHONE_NUMBER)
    me = await user_client.get_me()
    print(f"👤 Userbot: {me.first_name} ({me.phone})")

    bot_info = await control_bot.get_me()
    print(f"🤖 Control Bot: @{bot_info.username}")

    await collect_groups()
    print(f"📋 المجموعات: {len(all_groups)}")
    print(f"✅ النظام جاهز!")

    asyncio.create_task(auto_broadcast_loop())
    await dp.start_polling(control_bot)


if __name__ == '__main__':
    asyncio.run(main())
