# 📱 QR Review & Rating System

A complete, production-ready web application that lets businesses collect customer reviews through QR codes. Customers scan a QR code, land on a mobile-optimised review page, and submit star ratings + feedback in seconds.

---

## ✨ Features

| Feature | Details |
|---|---|
| **Admin Dashboard** | Stats cards, business grid, recent reviews table |
| **Business Registration** | Name, type, Maps link, phone, website, QR color |
| **QR Code Generation** | Real-time in-browser via qrcode.js; server-side PNG download via PIL |
| **Google Maps Integration** | One-tap "Open in Maps" button on every review page |
| **Star Rating System** | Tap-to-rate 1–5 stars with animated labels |
| **Review Analytics** | Avg rating, distribution bars, Chart.js bar chart |
| **Review Filtering** | Filter reviews by star count |
| **QR Download** | Download PNG with business name label |
| **Dark Mode** | System-aware toggle, persisted in localStorage |
| **Duplicate Prevention** | One review per IP per business per 24 hours |
| **Mobile-First UI** | Bootstrap 5, Sora + Plus Jakarta Sans fonts |
| **CSRF Protection** | Token-based, applied to every POST |
| **SQLite Database** | Zero-setup, file-based, foreign keys enforced |

---

## 🏗️ Project Structure

```
qr_review_system/
│
├── app.py                  ← Flask app (routes, DB, CSRF, helpers — single file)
├── requirements.txt        ← Python dependencies
├── Procfile                ← Gunicorn for Render/Railway/Heroku
├── runtime.txt             ← Python 3.11
├── .env.example            ← Environment variable template
├── reviews.db              ← SQLite database (auto-created)
│
├── templates/
│   ├── base.html           ← Master layout (navbar, dark mode, flash messages)
│   ├── dashboard.html      ← Admin overview
│   ├── add_business.html   ← Add / Edit business form
│   ├── reviews.html        ← Business detail + analytics
│   ├── public_review.html  ← Customer-facing review page
│   └── thank_you.html      ← Post-submission confirmation
│
└── static/
    ├── qr_codes/           ← (reserved for any server-generated QR PNGs)
    ├── css/                ← (place custom stylesheets here)
    └── js/                 ← (place custom scripts here)
```

---

## 🚀 Local Setup

### 1. Prerequisites
- Python 3.9 or higher
- pip

### 2. Clone / download the project
```bash
git clone https://github.com/yourname/qr-review-system.git
cd qr-review-system
```

### 3. Create a virtual environment
```bash
python -m venv venv
source venv/bin/activate        # macOS / Linux
venv\Scripts\activate           # Windows
```

### 4. Install dependencies
```bash
pip install -r requirements.txt
```

### 5. Configure environment
```bash
cp .env.example .env
# Edit .env and set:
#   SECRET_KEY   — a long random string
#   BASE_URL     — your public URL (http://localhost:5000 for local dev)
```

### 6. Run
```bash
python app.py
```
Open **http://localhost:5000** in your browser.

The SQLite database (`reviews.db`) is created automatically on first run.

---

## 📋 How to Use

### Adding a Business
1. Click **Add Business** in the navbar.
2. Fill in:
   - Business name and type
   - Google Maps link (see below)
   - Optional: description, phone, website
   - Choose a QR code colour
3. Click **Add Business & Generate QR** — your QR code appears instantly.

### Getting Your Google Maps Link
1. Open **Google Maps** ([maps.google.com](https://maps.google.com))
2. Search for your business name.
3. Click **Share** → **Copy link**.
4. Paste the `https://maps.google.com/...` or `https://goo.gl/...` URL into the form.

### Generating / Downloading QR Codes
- The QR code is rendered live in the browser on every page using **qrcode.js**.
- Click **Download QR** on the business detail page to save a PNG file.
- Print the PNG and place it at the counter, entrance, table, or receipt.

### Customer Flow
1. Customer scans the QR code with their phone camera.
2. The review page opens automatically in their browser.
3. They tap a star rating (1–5), optionally add their name and a comment.
4. They tap **Submit Review**.
5. They see a **Thank You** page and can optionally open Google Maps.

### Admin Analytics
- Click **Analytics** on any business card to see:
  - Average rating with star display
  - Rating distribution bars
  - Chart.js bar chart
  - Full reviews list with filter buttons (All / 5★ / 4★ / …)
  - Option to delete individual reviews

---

## 🌐 Deployment

### Option 1 — Render (recommended free tier)

1. Push your code to a GitHub repository.
2. Go to [render.com](https://render.com) → **New Web Service**.
3. Connect your repo.
4. Set:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app`
5. Add environment variables:
   - `SECRET_KEY` → a long random string (e.g. `python -c "import secrets; print(secrets.token_hex(32))"`)
   - `BASE_URL` → your Render service URL, e.g. `https://qr-review.onrender.com`
6. Deploy — Render auto-detects Python.

> **Note:** Render's free tier spins down after inactivity. Upgrade to a paid instance for production use.

### Option 2 — Railway

1. Install Railway CLI: `npm install -g @railway/cli`
2. `railway login && railway init`
3. `railway up`
4. Set environment variables in the Railway dashboard.

### Option 3 — VPS (Ubuntu)

```bash
# Install
sudo apt update && sudo apt install python3-pip python3-venv nginx

# Clone & setup
git clone … && cd qr-review-system
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# Run with gunicorn
gunicorn app:app --workers 2 --bind 127.0.0.1:5000 --daemon

# Nginx reverse proxy (create /etc/nginx/sites-available/qrreview)
server {
    listen 80;
    server_name yourdomain.com;
    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}

# Enable + restart
sudo ln -s /etc/nginx/sites-available/qrreview /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl restart nginx
```

---

## 🔒 Security Notes

- **CSRF:** Every POST form includes a session-bound CSRF token validated server-side.
- **Input sanitisation:** All user inputs are stripped and length-capped before insertion.
- **Duplicate reviews:** Same IP + same business is blocked for 24 hours.
- **SECRET_KEY:** Always set a strong secret in production — never use the default.
- **Foreign keys:** SQLite foreign keys are enforced via `PRAGMA foreign_keys = ON`.

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11, Flask 3.x |
| Database | SQLite 3 (via `sqlite3` stdlib) |
| Frontend | Bootstrap 5.3, Bootstrap Icons |
| Fonts | Sora (headings), Plus Jakarta Sans (body) |
| QR Generation | [qrcode.js](https://github.com/davidshimjs/qrcodejs) (browser) + PIL (server download) |
| Charts | Chart.js 4 |
| WSGI | Gunicorn |

---

## 📸 Screenshots

*(Add screenshots of the dashboard, add-business form, and public review page here)*

---

## 📄 License

MIT — free to use and modify for commercial and personal projects.
