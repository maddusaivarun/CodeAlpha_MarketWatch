"""Send one explicit test and record confirmation without logging secrets."""
import asyncio
import secrets
import aiohttp
from app import token, recipient


async def test():
    if not token or not recipient:
        print("Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env first.")
        return
    code = secrets.token_hex(3)
    async with aiohttp.ClientSession(trust_env=True) as client:
        try:
            async with client.post(f"https://api.telegram.org/bot{token}/sendMessage",
                                   json={"chat_id": recipient, "text": "MarketWatch alert test " + code},
                                   timeout=30) as response:
                if not (await response.json()).get("ok"):
                    print("Telegram rejected delivery. Check bot token, chat ID and /start.")
                    return
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            print("Could not confirm delivery. Check your network and Telegram settings.")
            return
    print("Telegram accepted the message.")
    answer = input("Type the six characters from the MarketWatch test message on your phone: ")
    print("Phone receipt confirmed." if answer.strip().lower() == code else "Phone receipt unverified.")


if __name__ == "__main__":
    asyncio.run(test())
