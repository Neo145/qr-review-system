@echo off
REM ─────────────────────────────────────────────────────────────
REM  QR Review System — Windows launcher
REM  Run this instead of "python app.py" to avoid Anaconda
REM  watchdog noise.  Opens http://localhost:5000 automatically.
REM ─────────────────────────────────────────────────────────────

echo Starting QR Review System...
echo Open your browser at http://localhost:5000
echo Press CTRL+C to stop.
echo.

REM Use Werkzeug's stat reloader (no watchdog) and watch only this folder
set FLASK_ENV=development
set PYTHONDONTWRITEBYTECODE=1

python -c "
import app, webbrowser, threading, time

def open_browser():
    time.sleep(1.2)
    webbrowser.open('http://localhost:5000')

threading.Thread(target=open_browser, daemon=True).start()
app.app.run(host='0.0.0.0', port=5000, debug=True, use_reloader=False)
"
pause
