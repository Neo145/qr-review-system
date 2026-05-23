#!/bin/bash
# ─────────────────────────────────────────────────────────────
#  QR Review System — macOS / Linux launcher
# ─────────────────────────────────────────────────────────────
echo "Starting QR Review System..."
echo "Open: http://localhost:5000"
echo "Press CTRL+C to stop."
echo ""
export FLASK_ENV=development
export PYTHONDONTWRITEBYTECODE=1
python app.py
