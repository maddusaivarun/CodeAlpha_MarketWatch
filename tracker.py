"""Calculate a portfolio using fixed sample prices in US dollars."""

PRICES = {"AAPL": 180, "TSLA": 250, "MSFT": 300}


def read_quantity():
    while True:
        try:
            quantity = int(input("Shares: "))
            if quantity > 0:
                return quantity
        except ValueError:
            pass
        print("Enter a positive whole number, for example 2.")


def print_summary(holdings):
    print("\nPortfolio summary (USD)")
    total = 0
    for symbol, shares in holdings.items():
        value = shares * PRICES[symbol]
        total += value
        print(f"{symbol}: {shares} x ${PRICES[symbol]:,} = ${value:,}")
    print(f"Total investment: ${total:,}")


def main():
    print("Stock Portfolio Tracker | Fixed example prices in USD")
    print(" | ".join(f"{symbol} ${price}" for symbol, price in PRICES.items()))
    holdings = {}
    while True:
        symbol = input("Stock symbol (or done): ").strip().upper()
        if symbol == "DONE":
            break
        if symbol not in PRICES:
            print("Choose a listed stock:", ", ".join(PRICES))
            continue
        shares = read_quantity()
        holdings[symbol] = holdings.get(symbol, 0) + shares
        print(f"Added {shares} shares of {symbol}.")
    print_summary(holdings)


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\nSession closed.")
