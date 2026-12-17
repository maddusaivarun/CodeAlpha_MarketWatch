import asyncio
import contextlib
import json
import os
import secrets
import time
from pathlib import Path

import aiohttp
from aiohttp import web

ROOT = Path(__file__).resolve().parent
if (ROOT / ".env").exists():
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.startswith("#"):
            name, value = line.split("=", 1)
            os.environ.setdefault(name.strip(), value.strip())

folder = Path(os.getenv("DATA_DIR", ROOT / "data"))
folder.mkdir(parents=True, exist_ok=True)
file = folder / "state.json"
state = json.loads(file.read_text(encoding="utf8")) if file.exists() else {}
password = os.getenv("APP_PASSWORD", "")
routes = web.RouteTableDef()


def save():
    temp = file.with_suffix(".tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf8")
    temp.replace(file)


@web.middleware
async def guard(request, handler):
    if request.host.split(":")[0] not in ("127.0.0.1", "localhost", os.getenv("PUBLIC_HOST"), os.getenv("RAILWAY_PUBLIC_DOMAIN")):
        raise web.HTTPForbidden()
    if password:
        import base64
        token = base64.b64encode(("admin:" + password).encode()).decode()
        if not secrets.compare_digest(request.headers.get("Authorization", ""), "Basic " + token):
            raise web.HTTPUnauthorized(headers={"WWW-Authenticate": 'Basic realm="Private"'})
    if request.method != "GET" and request.headers.get("X-App") != "local":
        raise web.HTTPForbidden()
    try:
        return await handler(request)
    except (ValueError, TypeError, KeyError, AttributeError):
        raise web.HTTPBadRequest(text="Check your entries and try again.")
    except (aiohttp.ClientError, asyncio.TimeoutError):
        raise web.HTTPBadGateway(text="Service unavailable. Check your connection and retry.")


@routes.get("/")
async def home(request):
    return web.FileResponse(ROOT / "index.html", headers={"Cache-Control": "no-store"})


import re
from decimal import Decimal

PORT = 8766
key = os.getenv("TWELVE_DATA_KEY")
token = os.getenv("TELEGRAM_BOT_TOKEN")
recipient = os.getenv("TELEGRAM_CHAT_ID")
interval = max(10, int(os.getenv("POLL_SECONDS", "60")))
holdings = state.setdefault("holdings", {})
alerts = state.setdefault("alerts", [])
wake = asyncio.Event()


def amount(value):
    if not re.fullmatch(r"\d{1,10}(?:\.\d{1,8})?", str(value)) or Decimal(str(value)) <= 0:
        raise ValueError()
    return str(value)


@routes.get("/data")
async def data(request):
    return web.json_response(dict(**state, ready=bool(key), telegram=bool(token and recipient), interval=interval))


@routes.post("/edit")
async def edit(request):
    body = await request.json()
    symbol = body["symbol"].strip().upper()
    if not re.fullmatch(r"[A-Z0-9&.-]{1,20}(:[A-Z0-9]{2,12})?", symbol):
        raise web.HTTPBadRequest(text="Use a ticker such as AAPL or INFY:NSE.")
    if body.get("remove"):
        holdings.pop(symbol, None)
    else:
        low, high = [amount(body[k]) if body.get(k) else None for k in ("low", "high")]
        if low and high and Decimal(low) >= Decimal(high):
            raise web.HTTPBadRequest(text="The lower target must be below the upper target.")
        holdings[symbol] = dict(qty=amount(body["qty"]), cost=amount(body["cost"]),
                                low=low, high=high, zone="inside", error="Awaiting quote")
        wake.set()
    save()
    return web.json_response({})


def update(symbol, row, quote):
    ticker, _, exchange = symbol.partition(":")
    if quote.get("symbol") != ticker or (exchange and quote.get("exchange") != exchange):
        raise ValueError()
    price = Decimal(amount(quote["close"]))
    stamp = int(quote.get("last_quote_at") or quote["timestamp"])
    currency = quote["currency"]
    if not re.fullmatch("[A-Z]{3}", currency) or stamp < row.get("stamp", 0) or stamp > time.time()+60:
        raise ValueError()
    row.update(price=str(price), stamp=stamp, currency=currency, error="", checked=int(time.time()))
    if time.time() - stamp > max(300, interval * 2):
        row["error"] = "Older quote / market closed"
        return
    zone = "inside"
    if row["high"] and price >= Decimal(row["high"]):
        zone = "upper"
    if row["low"] and price <= Decimal(row["low"]):
        zone = "lower"
    if zone != "inside" and zone != row["zone"]:
        message = f"{symbol} reached the {zone} target at {currency} {price}"
        alerts.insert(0, dict(message=message, stamp=stamp, status="pending" if token and recipient else "in app"))
    row["zone"] = zone


async def refresh(symbol, row):
    ticker, _, exchange = symbol.partition(":")
    params = dict(symbol=ticker, interval="1min")
    if exchange:
        params["exchange"] = exchange
    try:
        async with client.get("https://api.twelvedata.com/quote", params=params, timeout=25,
                              headers={"Authorization": "apikey " + key}) as result:
            quote = await result.json()
            if holdings.get(symbol) is row:
                update(symbol, row, quote)
    except (ValueError, KeyError, TypeError, AttributeError, aiohttp.ClientError, asyncio.TimeoutError):
        row["error"] = "Quote unavailable. Check symbol, permissions or quota."


async def deliver():
    for alert in reversed(alerts):
        if alert["status"] != "pending" or not (token and recipient):
            continue
        try:
            async with client.post(f"https://api.telegram.org/bot{token}/sendMessage", timeout=10,
                                   json={"chat_id": recipient, "text": alert["message"]}) as result:
                if (await result.json()).get("ok"):
                    alert["status"] = "sent"
                    save()
                else:
                    break
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            break


async def worker():
    while True:
        wake.clear()
        if key:
            for symbol, row in list(holdings.items()):
                if time.time() - row.get("attempt", 0) >= interval:
                    row["attempt"] = time.time()
                    await refresh(symbol, row)
                    save()
        await deliver()
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(wake.wait(), timeout=min(5, interval))

@routes.get("/health")
async def health(request):
    return web.json_response({"running": True, "provider_configured": bool(key)})


async def lifecycle(app):
    global client
    async with aiohttp.ClientSession(trust_env=True, timeout=aiohttp.ClientTimeout(total=150)) as client:
        task = asyncio.create_task(worker()) if "worker" in globals() else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task


if __name__ == "__main__":
    host = os.getenv("BIND", "127.0.0.1")
    if host != "127.0.0.1" and len(password) < 16:
        raise SystemExit("Set APP_PASSWORD to at least 16 characters for remote access.")
    app = web.Application(middlewares=[guard], client_max_size=65536)
    app.cleanup_ctx.append(lifecycle)
    app.add_routes(routes)
    if os.getenv("OPEN_BROWSER") == "1" and host == "127.0.0.1":
        import webbrowser

        async def open_browser(server):
            asyncio.get_running_loop().call_later(1, webbrowser.open, f"http://127.0.0.1:{PORT}/")

        app.on_startup.append(open_browser)
    web.run_app(app, host=host, port=int(os.getenv("PORT", PORT)), access_log=None)
