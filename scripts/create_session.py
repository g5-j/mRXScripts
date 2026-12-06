import asyncio
import os
from telethon import TelegramClient
from telethon.sessions import StringSession


async def main():
    api_id = os.environ.get("TG_API_ID", "").strip()
    api_hash = os.environ.get("TG_API_HASH", "").strip()
    if not api_id or not api_hash:
        raise SystemExit("Set TG_API_ID and TG_API_HASH first.")

    client = TelegramClient(StringSession(), int(api_id), api_hash)
    await client.start()
    print("\nCopy this session string into GitHub Secret TG_SESSION.")
    print("It grants access to your Telegram account. Keep it private.\n")
    print(StringSession.save(client.session))
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
