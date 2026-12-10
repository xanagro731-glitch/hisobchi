# @HisobchiZbot — Telegram Mini App (Kirim-Chiqim & Ovozli Hisobchi)

Zamonaviy **Telegram Mini App (Web App)** va **Telegram Bot** — foydalanuvchidan ovozli xabarlar yoki interfeys (UI) orqali kirim-chiqim ma’lumotlarini qabul qiladi, **AI (Gemini / OpenAI)** yordamida avtomatik tahlil qiladi, joriy balansni hisoblaydi va real vaqtda **Google Sheets** jadvaliga eksport qiladi.

---

## Asosiy imkoniyatlar

- **Xavfsizlik:**
  - Barcha kalitlar (`BOT_TOKEN`, `GEMINI_API_KEY`, `OPENAI_API_KEY`, Google Service Account) faqat `.env` faylida saqlanadi.
  - Har bir `/api/*` so‘rovda Telegram WebApp `initData` HMAC-SHA256 imzosi va amal qilish muddati (`auth_date`) majburiy tekshiriladi.
- **Telegram Mini App (React + Vite + Tailwind CSS v4):**
  - **Onboarding:** Birinchi kirishda tilni tanlash (`O'zbek`, `Русский`, `English`) va profilda saqlash.
  - **Asosiy ekran (Dashboard):** Umumiy balans, joriy oy Kirim (`+`) va Chiqim (`-`) kartasi, qo‘shimcha valyuta balansi.
  - **Ovozli kiritish (Voice Input):** Markaziy tugmani bosib turib yoki bir marta bosib gapirish (`MediaRecorder` + `16 kHz WAV` konvertatsiya + jonli ovoz to‘lqini animatsiyasi), shuningdek matn orqali tezkor AI kiritish.
  - **Tasdiqlash / Qo‘lda kiritish / Tahrirlash:** Summa (avto-formatlash bilan), Turi (`Kirim` / `Chiqim`), Valyuta (`UZS` / `USD`), Kategoriya (`Oziq-ovqat`, `Transport`, `Maosh`, `Savdo`, `Boshqa`), Izoh va Sana.
  - **Tarix va So‘nggi amallar:** Kunlar bo‘yicha guruhlangan ro‘yxat, Kirim/Chiqim filtri, tahrirlash va o‘chirish.
  - **Sozlamalar:** Tilni o‘zgartirish, asosiy valyutani (`UZS` / `USD`) tanlash, ovozli natijani avtomatik saqlash rejimi, shaxsiy Google Sheets jadvalini ulash va sinxronlash.
- **Telegram Bot (`aiogram 3.x`):**
  - `/start` buyrug‘i va chat **Menu Button** to‘g‘ridan-to‘g‘ri Mini App’ni ochadi.
  - Bot chatiga yuborilgan ovozli yoki matnli xabarlar ham AI orqali tahlil qilinib, `✅ Saqlash` / `✏️ Tahrirlash` (Mini App ichida ochiladi) / `❌ Bekor qilish` tugmalari bilan ko‘rsatiladi.
  - `/balans` va `/til` buyruqlari.
- **Google Sheets Integratsiyasi (`gspread`):**
  - **`Tranzaksiyalar` varag‘i:** `[ID | Sana va Vaqt | Foydalanuvchi | Turi (Kirim/Chiqim) | Kategoriya | Summa | Valyuta | Izoh | Manba]` — yangi qator qo‘shish, tahrirlanganda yangilash, o‘chirilganda o‘chirish (`RAW` rejimi formula-injection’dan himoyalaydi).
  - **`Hisobot` varag‘i:** `UZS` va `USD` uchun Jami kirim, Jami chiqim, Sof qoldiq va har bir kategoriya bo‘yicha `SUMIFS` formulalari avtomatik yaratiladi.

---

## Loyiha strukturasi

```text
hisobchi-miniapp/
├── .env.example              # Barcha muhit o'zgaruvchilari namunasi
├── Dockerfile                # Multi-stage production Docker image (Node + Python)
├── docker-compose.yml        # Bir buyruqda ishga tushirish uchun
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── config.py         # pydantic-settings (.env o'qish)
│   │   ├── security.py       # Telegram WebApp initData HMAC-SHA256 tekshiruvi
│   │   ├── db.py & models.py # Async SQLAlchemy + SQLite/PostgreSQL modellari
│   │   ├── schemas.py        # Pydantic sxemalari
│   │   ├── main.py           # FastAPI + aiogram lifespan + static frontend
│   │   ├── api/              # /api/* endpointlari va auth dependency
│   │   ├── bot/              # aiogram 3 handlerlari, Menu Button, 3 tildagi matnlar
│   │   └── services/
│   │       ├── ai.py         # Gemini Audio / OpenAI Whisper + Structured JSON
│   │       ├── sheets.py     # Google Sheets (Tranzaksiyalar + Hisobot SUMIFS)
│   │       ├── ledger.py     # Tranzaksiya CRUD va oylik balans hisob-kitobi
│   │       └── sync.py       # Orqa fonda Google Sheets sinxronizatsiyasi
│   └── tests/                # 35 ta avtomatlashtirilgan pytest testlari
└── frontend/
    ├── index.html            # Telegram WebApp JS SDK ulanishi
    ├── vite.config.ts
    └── src/
        ├── App.tsx
        ├── i18n.ts           # O'zbek, Rus, Ingliz lug'atlari
        ├── lib/              # telegram.ts, api.ts, audio.ts (WAV), format.ts
        ├── components/       # BalanceCard, VoiceRecorder, TxFormSheet, TxItem, ui
        └── screens/          # Onboarding, Home, History, Settings
```

---

## 1. Tayyorgarlik (Kalitlarni olish)

### 1.1. Telegram Bot (`BOT_TOKEN`)
1. [@BotFather](https://t.me/BotFather) ga kiring (mavjud `@HisobchiZbot` yoki yangi bot).
2. `/token` orqali **API Token** ni oling va `.env` dagi `BOT_TOKEN` ga yozing.
3. Server ishga tushganda bot avtomatik ravishda komandalarni (`/start`, `/balans`, `/til`) va **Menu Button** (Web App tugmasini) `WEBAPP_URL` manziliga sozlaydi.

### 1.2. AI Kaliti (`Gemini` yoki `OpenAI`)
- **Gemini (tavsiya etiladi):** [Google AI Studio](https://aistudio.google.com/apikey) dan API kalit oling:
  ```env
  AI_PROVIDER=gemini
  GEMINI_API_KEY=AIza...
  ```
- **Yoki OpenAI:** [OpenAI Platform](https://platform.openai.com/api-keys) dan kalit oling:
  ```env
  AI_PROVIDER=openai
  OPENAI_API_KEY=sk-...
  ```

### 1.3. Google Sheets Service Account
1. [Google Cloud Console](https://console.cloud.google.com/) da loyiha yarating va **Google Sheets API** ni yoqing (`APIs & Services -> Library -> Google Sheets API -> Enable`).
2. `IAM & Admin -> Service Accounts -> Create Service Account` bo‘limidan yangi service account yarating.
3. Shu service account ichida `Keys -> Add Key -> Create new key -> JSON` ni tanlab, yuklab olingan faylni `backend/service-account.json` nomi bilan saqlang.
4. `.env` faylida ko‘rsating:
   ```env
   GOOGLE_SERVICE_ACCOUNT_FILE=./service-account.json
   ```
5. **Jadval ulashning 2 usuli:**
   - **Shaxsiy jadval (Ilova ichidan):** Foydalanuvchi Google Sheets’da jadval yaratadi, Ilovaning **Sozlamalar** bo‘limida ko‘rsatilgan Service Account email’iga **Editor (Muharrir)** ruxsatini beradi va jadval havolasini ilovaga ulaydi.
   - **Umumiy jadval (Ixtiyoriy):** Agar barcha foydalanuvchilar uchun yagona zaxira jadval bo‘lishini xohlasangiz, jadvalga Service Account email’ini Editor qilib qo‘shing va havolasini `.env` dagi `GOOGLE_SHEET_ID` ga yozing.

---

## 2. Lokal ishga tushirish

### 2.1. `.env` faylini yaratish
Loyiha ildizida `.env.example` dan nusxa oling:
```powershell
Copy-Item .env.example .env
```
Va ichiga `BOT_TOKEN`, `GEMINI_API_KEY` (yoki `OPENAI_API_KEY`), `WEBAPP_URL` qiymatlarini kiriting.

### 2.2. Frontendni yig‘ish (Build)
```powershell
cd frontend
npm install
npm run build
```
*(FastAPI yig‘ilgan `frontend/dist` papkasini avtomatik ravishda `/` manzilida beradi — alohida frontend server shart emas.)*

> **Dasturchi rejimi:** Frontend ustida jonli ishlash uchun ikkinchi terminalda `npm run dev` (`http://localhost:5173`) ni yoqing; u `/api` so‘rovlarini avtomatik `127.0.0.1:8000` ga yo‘naltiradi. Oddiy brauzerda dizaynni tekshirish uchungina `.env` da vaqtincha `DEV_MODE=true` qilish mumkin (**production’da har doim `DEV_MODE=false` bo‘lishi shart!**).

### 2.3. Backend va Botni ishga tushirish
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python -m app
```
Server `http://localhost:8000` da ishga tushadi (`GET /api/health` orqali holatni tekshirishingiz mumkin).

### 2.4. Telegram ichida lokal test qilish (HTTPS tunnel)
Telegram Mini App faqat **HTTPS** manzilni ochadi. Lokal kompyuterda test qilish uchun bepul Cloudflare Tunnel yoki ngrok ishlating:
```powershell
cloudflared tunnel --url http://localhost:8000
```
Chiqarilgan `https://xxxx.trycloudflare.com` manzilini `.env` dagi `WEBAPP_URL` ga yozing va `python -m app` ni qayta ishga tushiring. Endi Telegram’da `@HisobchiZbot` ga `/start` bosing!

---

## 3. Production’da ishga tushirish (Docker)

Serverda (VPS) HTTPS domen (masalan, Nginx / Caddy reverse-proxy orqali `https://hisobchi.sizningdomen.uz` -> `127.0.0.1:8000`) sozlangach:

1. `.env` faylida quyidagilarni belgilang:
   ```env
   WEBAPP_URL=https://hisobchi.sizningdomen.uz
   BOT_MODE=webhook
   WEBHOOK_SECRET=uzun-tasodifiy-maxfiy-satr
   DEV_MODE=false
   ```
2. Ishga tushiring:
   ```bash
   docker compose up -d --build
   ```

---

## 4. Testlarni ishga tushirish

Backendda `initData` kriptografik imzosi, foydalanuvchilar izolatsiyasi, CRUD va oylik balans, AI normalizatsiyasi, ovozli/matnli endpointlar va Google Sheets (`SUMIFS` formulalari va qator sinxronizatsiyasi) uchun **35 ta avtomatlashtirilgan test** mavjud:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
