import os
from aiohttp import web

async def home(request):
    return web.FileResponse("demo.html")


from tracker import PRICES


async def calculate(request):
    holdings = await request.json()
    if not isinstance(holdings, dict):
        raise web.HTTPBadRequest(text="Invalid portfolio.")
    rows = []
    total = 0
    for symbol, shares in holdings.items():
        if symbol not in PRICES or type(shares) is not int or not 1 <= shares <= 1000000:
            raise web.HTTPBadRequest(text="Choose a listed stock and 1 to 1,000,000 whole shares.")
        value = shares * PRICES[symbol]
        total += value
        rows.append(dict(symbol=symbol, shares=shares, price=PRICES[symbol], value=value))
    return web.json_response(dict(rows=rows, total=total))


if __name__ == "__main__":
    app = web.Application(client_max_size=8192)
    app.router.add_get("/", home)
    app.router.add_post("/calculate", calculate)
    web.run_app(app, host="0.0.0.0", port=int(os.getenv("PORT", "10000")), access_log=None)
