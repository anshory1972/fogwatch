@echo off
REM ---- Fogwatch STAGE 2: same-morning nowcast (run ~04:30 WIB) ----
REM Optional Telegram push: uncomment and fill in the two lines below.
REM set TELEGRAM_BOT_TOKEN=123456:ABC-your-bot-token
REM set TELEGRAM_CHAT_ID=your-chat-id

cd /d "%~dp0"
py fogwatch.py nowcast 2>nul || python fogwatch.py nowcast
