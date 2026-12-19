"""Public application. User state stays in the browser."""
import os
import re
import math
import time
import asyncio
from collections import deque
from aiohttp import ClientError
from aiohttp import web, ClientSession, ClientTimeout


PROVIDER_KEY = os.getenv("TWELVE_DATA_KEY", "").strip()
requests = deque()
daily = deque()


def reserve():
    now = time.monotonic()
    for queue, window in ((requests, 60), (daily, 86400)):
        while queue and queue[0] <= now - window:
            queue.popleft()
    if len(requests) >= 6 or len(daily) >= 760:
        raise web.HTTPTooManyRequests(text="Shared quota reached. Please try again later.")
    requests.append(now)
    daily.append(now)


@web.middleware
async def errors(request, handler):
    try:
        return await handler(request)
    except (ClientError, asyncio.TimeoutError, ValueError, KeyError, TypeError, AttributeError):
        raise web.HTTPBadGateway(text="Provider unavailable. Check access and quota.")


async def home(request):
    with open("demo.html", encoding="utf8") as page:
        html = page.read().replace("const hosted=false", "const hosted=" + str(bool(PROVIDER_KEY)).lower())
    return web.Response(text=html, content_type="text/html", headers={
        "Cache-Control": "no-cache",
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
    })


app = web.Application(client_max_size=120000, middlewares=[errors])
app.router.add_get("/", home)

cache = {}
locks = [asyncio.Lock() for _ in range(32)]


async def quote(request):
    symbol = request.query.get("symbol", "")
    key = request.headers.get("X-Quote-Key", "")
    shared = not key
    key = key or PROVIDER_KEY
    if not re.fullmatch(r"[A-Z0-9&.-]{1,20}(:[A-Z0-9]{2,12})?", symbol) or not re.fullmatch(r"[a-zA-Z0-9_-]{3,128}", key):
        raise web.HTTPBadRequest(text="Check your ticker and Twelve Data key.")
    if not shared:
        return await fetch_quote(symbol, key)
    async with locks[hash(symbol) % len(locks)]:
        now = time.monotonic()
        cached = cache.get(symbol)
        if cached and now < cached[0]:
            return web.json_response(cached[1], headers={"Cache-Control": "no-store"})
        reserve()
        return await fetch_quote(symbol, key, shared=True)


async def fetch_quote(symbol, key, shared=False):
    ticker, _, exchange = symbol.partition(":")
    params = {"symbol": ticker, "interval": "1min"}
    if exchange:
        params["exchange"] = exchange
    async with ClientSession(trust_env=True, timeout=ClientTimeout(total=20)) as session:
        async with session.get("https://api.twelvedata.com/quote", params=params,
                               headers={"Authorization": "apikey " + key}, allow_redirects=False) as response:
            data = await response.json()
            if response.status == 429 or str(data.get("code")) == "429":
                raise web.HTTPTooManyRequests(text="Quote limit reached. Try again later.")
            if str(data.get("code")) in ("400", "404"):
                raise web.HTTPBadRequest(text="Check the symbol and exchange.")
    if data.get("symbol") != ticker or (exchange and data.get("exchange") != exchange):
        raise web.HTTPBadGateway(text="Check ticker, exchange access and provider quota.")
    price = float(data["close"])
    stamp = int(data.get("last_quote_at") or data["timestamp"])
    if not math.isfinite(price) or price <= 0 or stamp <= 0 or not re.fullmatch("[A-Z]{3}", data["currency"]):
        raise web.HTTPBadGateway(text="Incomplete quote.")
    result = dict(price=data["close"], currency=data["currency"], stamp=stamp)
    if shared:
        lifetime = 300 if data.get("is_market_open") is False else 45
        cache[symbol] = (time.monotonic() + lifetime, result)
        if len(cache) > 512:
            del cache[next(iter(cache))]
    return web.json_response(result, headers={"Cache-Control": "no-store"})


app.router.add_get("/quote", quote)

async def explain(request):
    """Forward only rounded, currency-level totals to the hosted Atlas service."""
    if request.content_type != "application/json":
        raise web.HTTPUnsupportedMediaType()
    totals = await request.json()
    if not isinstance(totals, dict) or not 1 <= len(totals) <= 12:
        raise web.HTTPBadRequest()
    lines = []
    for currency, group in totals.items():
        if not re.fullmatch("[A-Z]{3}", currency) or not isinstance(group, dict):
            raise web.HTTPBadRequest()
        for field in ("value", "gain"):
            value = group.get(field)
            if type(value) not in (int, float) or abs(value) > 1e20 or not math.isfinite(value):
                raise web.HTTPBadRequest()
        lines.append(f"{currency} value {group['value']:.2f}, unrealised gain/loss {group['gain']:.2f}")
    question = ("In two short sentences explain these portfolio totals in plain English. "
                "Keep currencies separate. Use only the supplied figures. No trading advice: " + " | ".join(lines))
    async with ClientSession(timeout=ClientTimeout(total=90), trust_env=True) as session:
        async with session.post("https://atlasai-varun-demo.onrender.com/ask",
                                json={"items": [{"role": "user", "content": question}]},
                                allow_redirects=False) as response:
            if response.status != 200:
                raise web.HTTPBadGateway(text="Explanation unavailable. Please retry later.")
            return web.Response(text=await response.text(), headers={"Cache-Control": "no-store"})


app.router.add_post("/explain", explain)

if __name__ == "__main__":
    web.run_app(app, host="0.0.0.0", port=int(os.getenv("PORT", "10000")), access_log=None)

