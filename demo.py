"""Public application. User state stays in the browser."""
import os
from aiohttp import web, ClientSession, ClientTimeout


async def home(request):
    return web.FileResponse("demo.html", headers={
        "Cache-Control": "no-cache",
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
    })


app = web.Application(client_max_size=4096)
app.router.add_get("/", home)

import re


async def quote(request):
    symbol = request.query.get("symbol", "")
    key = request.headers.get("X-Quote-Key", "")
    if not re.fullmatch(r"[A-Z0-9&.-]{1,20}(:[A-Z0-9]{2,12})?", symbol) or not re.fullmatch(r"[a-zA-Z0-9_-]{3,128}", key):
        raise web.HTTPBadRequest(text="Check your ticker and Twelve Data key.")
    ticker, _, exchange = symbol.partition(":")
    params = {"symbol": ticker, "interval": "1min"}
    if exchange:
        params["exchange"] = exchange
    async with ClientSession(trust_env=True, timeout=ClientTimeout(total=20)) as session:
        async with session.get("https://api.twelvedata.com/quote", params=params,
                               headers={"Authorization": "apikey " + key}, allow_redirects=False) as response:
            data = await response.json()
    if data.get("symbol") != ticker or (exchange and data.get("exchange") != exchange):
        raise web.HTTPBadGateway(text="Check ticker, exchange access and provider quota.")
    return web.json_response(dict(price=data["close"], currency=data["currency"],
                                  stamp=data.get("last_quote_at") or data["timestamp"]),
                             headers={"Cache-Control": "no-store"})


app.router.add_get("/quote", quote)

if __name__ == "__main__":
    web.run_app(app, host="0.0.0.0", port=int(os.getenv("PORT", "10000")), access_log=None)
