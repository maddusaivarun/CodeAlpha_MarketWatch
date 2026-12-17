# MarketWatch | CodeAlpha Python internship

## Free public demo

Run `pip install -r requirements.txt` and `python demo.py`, then visit http://localhost:10000. Render uses render.yaml from the repository root. The demo uses the assignment logic, needs no credentials and keeps each visitor’s session in their page until refresh. The private extension below uses separate provider accounts and may incur charges.


## Task 2 · Offline assignment

Run `python tracker.py` or double-click **Run_Offline.bat** on Windows with Python 3 installed. No keys or packages are needed for this version.

Enter AAPL, 2, TSLA, 3 and done on separate lines. Two shares at $180 and three at $250 give a total of $1,110. Prices are fixed examples.

## Web application

The extension polls Twelve Data, groups holdings by currency and supports Telegram price alerts. Run Start.cmd on Windows and open http://127.0.0.1:8766/ in a browser on the same computer.
The web version requires internet access and the provider credentials below. Its live integrations require account-level verification.


## Windows setup

1. Install Python 3.12 from https://www.python.org/downloads/windows/ if needed.
2. Extract the entire ZIP. Double-click Start.cmd. On first launch it opens .env in Notepad.
3. Follow the settings instructions below. Save and close Notepad. The launcher installs
   dependencies into a private environment. Keep the terminal running.
4. Open http://127.0.0.1:8766/ if the page does not open automatically.
5. To change settings, edit .env in this folder and restart. Stop with Ctrl+C.

## Settings and first test

Create a key at https://twelvedata.com/ and paste it after TWELVE_DATA_KEY=.
Check exchange coverage, delay and credits on your plan. Each saved symbol makes one
quote request per cycle, including outside market hours. At 60 seconds this can use
1,440 requests per symbol per day. Increase POLL_SECONDS for smaller quotas.
Enter a symbol such as AAPL or INFY:NSE, quantity and average purchase price in its
trading currency. Use a decimal point. Enter optional upper and lower targets and save.
The first fresh price already beyond a target triggers an alert. A return inside the
range rearms it. A quote older than the larger of five minutes or two poll intervals
is marked old and cannot trigger an alert. A price can cross between polls and be missed.
The page refreshes every five seconds. Totals group currencies separately.
For Telegram, use @BotFather in Telegram to create a bot with /newbot. Open your new
bot and send /start. Put its token in TELEGRAM_BOT_TOKEN. To find your private chat ID,
run the following command in PowerShell from the project folder after saving .env.
$t = (Get-Content .env | Where-Object { $_ -like 'TELEGRAM_BOT_TOKEN=*' }).Split('=',2)[1]
(Invoke-RestMethod "https://api.telegram.org/bot$t/getUpdates").result.message.chat
Copy your numeric id into TELEGRAM_CHAT_ID, save and restart. Test with a target just
below a fresh quote in the upper field. Verify the message on your phone. Pending
alerts retry while running. Delivery can be delayed or duplicated during outages.
The app uses manual holdings and provider quotes. It does not place orders.
This extends the fixed-price CodeAlpha assignment.

## Always-on private hosting

Use one instance on a persistent server. From this directory copy settings.example to
.env and fill in the keys. Add APP_PASSWORD with a unique random password of at least
16 characters and PUBLIC_HOST with your exact hostname, without a scheme or port.
Run these commands from this folder on a Docker host.

```sh
docker build -t marketwatch .
docker run -d --name marketwatch --restart unless-stopped --env-file .env -v marketwatch_data:/app/data -p 127.0.0.1:8766:8766 marketwatch
```

Use an HTTPS reverse proxy on the same host, preserve the Host header, disable response
buffering and set a 180-second read timeout. Sign in as admin with APP_PASSWORD.
All sessions share one private account. Keep .env and data/ private. Back up the data
volume securely. Monitor uptime, disk and provider quotas. Test restart, recovery and
live provider access before relying on it. Closing a browser leaves the server running.
Powering off a local PC stops its services. Never upload .env or data/ to GitHub.

## Railway setup

Deploy this folder as one Docker service. Keep one replica and disable sleep.
Mount persistent storage at /app/data with write permissions for UID 10001.
Set APP_PASSWORD to a unique random password of 16 or more characters and add
the provider settings from settings.example as Railway variables. Generate a public
HTTPS domain, sign in as admin and check /health after deployment. The health
endpoint requires the same password and only reports process and configuration
status. Verify a real request and persistence after restarting the service.
