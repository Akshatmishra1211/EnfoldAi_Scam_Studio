# SatarkAI by EnfoldAI — Scam Studio

**Make the warning travel as fast as the scam.**

**Live Hosted Studio:** https://enfoldai-scam-studio.onrender.com/

SatarkAI Scam Studio turns any Indian scam message, screenshot, call recording/voice note, news article, or police/RBI advisory into **shareable, accessible scam warnings** in **Hindi, English, Tamil, Telugu, Marathi, and Bengali** — with **zero manual editing**.

Every generated asset carries the **SatarkAI • EnfoldAI** mark, uses pictures-first layouts with high contrast and non-color-only cues (icons, borders, shapes), keeps file sizes small for budget phones, and links **only to official sources**: `1930`, `cybercrime.gov.in`, and **Chakshu on Sanchar Saathi** (`sancharsaathi.gov.in`).

<img width="617" height="684" alt="image" src="https://github.com/user-attachments/assets/7565a718-8f1a-4b1a-928c-4d096caab6ff" />


---

## Working Output Formats (All 3 Built)

| Format | What It Generates | Key Specifications |
| :--- | :--- | :--- |
| **A. Reel** (`reel/reel.mp4`, `captions.srt`) | 9:16 vertical video (`720x1280`, H.264 + AAC) | Hook in first 2s, neural voiceover (`edge-tts`) with frame-synced burned-in Indic captions, ends on `1930` / `cybercrime.gov.in` / `Chakshu`, generated in ~15–25s, compact `< 2 MB` size |
| **B. Carousel** (`carousel/slide_01..07.png`, `carousel.pdf`, `alt_text.json`) | 6–7 swipeable portrait slides (`1080x1350`) + PDF | Strictly 1 idea and **<= 12 words per slide**, ends on official help, quantized PNGs (`~40–90 KB/slide`) |
| **C. Static Poster** (`poster/poster_phone.png`, `poster_a4.png`, `poster_a4_bw.png`, `poster_a4.pdf`) | Phone WhatsApp Status + A4 300 DPI print + Black & White shop-counter print | Lands in 3 seconds, readable in pure monochrome on cheap shop printers |

---

## Supported Inputs & Intelligence

1. **Text / Advisory**: Paste an SMS, WhatsApp forward, victim story, fake job offer, or RBI/police advisory.
2. **Image / QR Screenshot**: Upload screenshots of WhatsApp chats, fake websites, or payment QR codes. Automatically runs local OCR (`rapidocr-onnxruntime`) and **blurs detected QR codes and faces** (`sanitized_evidence.png`).
3. **Audio / Voice Note**: Upload `.mp3`, `.wav`, `.ogg`, `.m4a`, `.webm` call recordings or record a voice note directly in the browser (`ffmpeg` + speech recognition).
4. **News / Official URL**: Paste a URL to extract and analyze advisory text.

From any input, the studio identifies:
- **Scam type** (Digital Arrest, Fake QR/UPI Collect, Fake KYC & APK, Fake Job/Telegram Task, Courier/Customs Parcel, VIP Investment/Trading)
- **Hook**, **2–4 warning signs**, **who it targets**, and **official action**
- **Audience adaptation** (`Family WhatsApp Group`, `Senior Citizens`, `Students & Job Seekers`, `Shopkeepers & Merchants`)

*(Works 100% out of the box with zero API keys required; optionally enriches with Gemini if `GEMINI_API_KEY` is set.)*

---

## Safety & Inclusive Design Guarantees

- **Automatic PII Redaction**: Strips personal names, mobile numbers (while preserving `1930`), UPI IDs, Aadhaar/PAN/IFSC/bank account numbers, and personal emails.
- **Link Defanging**: Converts suspicious links to `hxxp://fake-sbi[.]in` while preserving official `.gov.in` portals.
- **QR & Face Blurring**: Automatically detects and pixelates QR codes and faces in uploaded images.
- **No Real Logos or Faces**: Uses original geometric vector illustrations (`SatarkAI • EnfoldAI` badge only).
- **Indic Script Fidelity**: Renders all HTML/CSS templates through headless Chromium (HarfBuzz + `Nirmala UI` / Noto Sans) so Devanagari, Tamil, Telugu, and Bengali matras and ligatures render cleanly without broken glyphs.
- **Accessibility**: Alt text generated for every slide, poster, and reel (`alt_text.json`, `alt_text.txt`, `captions.srt`); never relies on red vs. green alone; zero victim-blaming.

---

## How to Run

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```
*(Requires Google Chrome or Microsoft Edge installed on the system for headless Chromium rendering.)*

### 2. Start the Web Studio
```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000` in your browser to paste text, upload screenshots/voice notes, preview reels/carousels/posters, and share in one tap to WhatsApp or download a ZIP bundle.

### 3. Generate All Samples (CLI)
```bash
python scripts/generate_samples.py
```

### 4. Run Automated Tests
```bash
pytest -v
```

---

## Included Samples (`samples/`)

| Folder | Input Type | Language | Audience |
| :--- | :--- | :--- | :--- |
| `samples/01_digital_arrest_text_hi_family/` | Text story (with PII redacted) | Hindi (`hi`) | Family WhatsApp Group |
| `samples/02_fake_qr_image_ta_merchants/` | Image screenshot with QR code (QR blurred in `sanitized_evidence.png`) | Tamil (`ta`) | Shopkeepers & Merchants |
| `samples/03_courier_voice_en_seniors/` | Audio call recording / voice note | English (`en`) | Senior Citizens |
| `samples/04_fake_kyc_sms_mr_youth/` | Smishing SMS (`http://fake-sbi.in` defanged to `hxxp://fake-sbi[.]in`) | Marathi (`mr`) | Students & Youth |
