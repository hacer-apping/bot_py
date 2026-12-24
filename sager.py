import asyncio
import random
import time
import os
import sys

try:
    from telethon import TelegramClient, events
    from telethon.tl.types import Chat, Channel
except ImportError:
    print("ثبّت telethon")
    sys.exit(1)

API_ID   = int(os.environ.get("API_ID", 0))
API_HASH = os.environ.get("API_HASH", "")
SESSION  = "saqer_bot"
PHONE    = os.environ.get("PHONE", "")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")

PROMO = """📲 𝑺𝑨𝑸𝑬𝑹 | خدمات هكر واختراق #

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

total_replies = 0
group_set     = set()
last_reply    = {}


async def load_groups(client):
    groups = []
    dialogs = await client.get_dialogs(limit=1000)
    for d in dialogs:
        e = d.entity
        if isinstance(e, Chat):
            groups.append(e)
            group_set.add(e.id)
        elif isinstance(e, Channel) and not e.broadcast:
            groups.append(e)
            group_set.add(e.id)
    return groups


async def send_promo(client, chat):
    global total_replies
    cid = chat.id
    now = time.time()
    if cid in last_reply and now - last_reply[cid] < 3:
        return
    try:
        await client.send_message(chat, PROMO)
        total_replies += 1
        last_reply[cid] = now
        name = chat.title[:30] if hasattr(chat, 'title') else str(cid)
        print(f"[OK] [{total_replies}] {name}", flush=True)
    except Exception as e:
        err = str(e)
        if "Flood" in err or "flood" in err:
            print("[WAIT] Flood - 60s", flush=True)
            await asyncio.sleep(60)
            try:
                await client.send_message(chat, PROMO)
                total_replies += 1
                last_reply[cid] = now
                print(f"[OK] [{total_replies}] {chat.title[:30]}", flush=True)
            except:
                pass


async def initial_broadcast(client, groups):
    global total_replies
    total = len(groups)
    print(f"[INFO] Sending to {total} groups...", flush=True)
    sent = 0
    fail = 0
    for i, g in enumerate(groups):
        try:
            await client.send_message(g, PROMO)
            sent += 1
            total_replies += 1
            last_reply[g.id] = time.time()
            print(f"[OK] [{sent}/{total}] {g.title[:35]}", flush=True)
        except Exception as e:
            fail += 1
            if "Flood" in str(e):
                print("[WAIT] Pause 60s...", flush=True)
                await asyncio.sleep(60)
                try:
                    await client.send_message(g, PROMO)
                    sent += 1
                    total_replies += 1
                    last_reply[g.id] = time.time()
                    print(f"[OK] [{sent}/{total}] {g.title[:35]}", flush=True)
                except:
                    fail += 1
            else:
                print(f"[SKIP] [{fail}] {g.title[:30]}", flush=True)
        await asyncio.sleep(random.uniform(3, 7))
        if (i + 1) % 15 == 0 and (i + 1) < total:
            pause = random.uniform(20, 40)
            print(f"[PAUSE] Rest {pause:.0f}s...", flush=True)
            await asyncio.sleep(pause)
    print(f"[DONE] Sent: {sent} | Failed: {fail}", flush=True)


async def keep_alive():
    """يبقي السيرفر نشط على Render"""
    from aiohttp import web

    async def health(request):
        return web.Response(text=f"OK | Replies: {total_replies} | Groups: {len(group_set)}")

    app = web.Application()
    app.router.add_get("/", health)
    port = int(os.environ.get("PORT", 10000))
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    print(f"[INFO] Health server on port {port}", flush=True)


async def main():
    print("=" * 50, flush=True)
    print("[START] SAQER Auto-Reply Bot", flush=True)
    print("=" * 50, flush=True)

    if not API_ID or not API_HASH:
        print("[ERROR] Set API_ID and API_HASH in environment variables!", flush=True)
        return

    if BOT_TOKEN:
        print("[INFO] Using Bot Token mode", flush=True)
        client = TelegramClient(BOT_TOKEN, API_ID, API_HASH)
        await client.start(bot_token=BOT_TOKEN)
    else:
        print("[INFO] Using Userbot mode", flush=True)
        client = TelegramClient(SESSION, API_ID, API_HASH)
        if PHONE:
            await client.start(phone=lambda: PHONE)
        else:
            print("[WARN] No PHONE set, trying interactive...", flush=True)
            await client.start()

    me = await client.get_me()
    print(f"[LOGIN] {me.first_name} | +{me.phone}", flush=True)

    print("[SEARCH] Loading groups...", flush=True)
    groups = await load_groups(client)
    print(f"[FOUND] {len(groups)} groups", flush=True)

    if not groups:
        print("[ERROR] No groups found!", flush=True)
        return

    await initial_broadcast(client, groups)

    print("[WATCH] Monitoring started", flush=True)

    @client.on(events.NewMessage)
    async def on_new(event):
        if event.chat_id not in group_set:
            return
        if event.out:
            return
        if event.action:
            return
        sender = await event.get_sender()
        if sender and getattr(sender, 'bot', False):
            return
        await asyncio.sleep(random.uniform(0.5, 2.0))
        await send_promo(client, event.chat)

    await keep_alive()

    await client.run_until_disconnected()


if __name__ == '__main__':
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(main())
    except KeyboardInterrupt:
        print(f"\n[STOP] Total replies: {total_replies}", flush=True)
    finally:
        loop.close()
