@echo off
REM ---- Fogwatch STAGE 1: day-ahead forecast (run in the EVENING, ~20:00 WIB) ----
REM Optional Telegram push: uncomment and fill in the two lines below.
REM set TELEGRAM_BOT_TOKEN=123456:ABC-your-bot-token
REM set TELEGRAM_CHAT_ID=your-chat-id

cd /d "%~dp0"
py fogwatch.py forecast 2>nul || python fogwatch.py forecast
