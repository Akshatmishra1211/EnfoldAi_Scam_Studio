"""FastAPI web server for SatarkAI Scam Studio."""

from __future__ import annotations

import os
import shutil
import tempfile
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from app.i18n import AUDIENCES, SUPPORTED_LANGUAGES
from app.studio import generate_studio_package

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(BASE_DIR, ".env")
if os.path.exists(ENV_PATH):
    with open(ENV_PATH, "r", encoding="utf-8") as _ef:
        for _line in _ef:
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))

OUTPUTS_DIR = os.path.join(BASE_DIR, "outputs")
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
os.makedirs(OUTPUTS_DIR, exist_ok=True)
os.makedirs(STATIC_DIR, exist_ok=True)

app = FastAPI(title="SatarkAI Scam Studio", version="1.0.0")
app.mount("/outputs", StaticFiles(directory=OUTPUTS_DIR), name="outputs")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

PRESET_INPUTS = [
    {
        "id": "digital_arrest_sms",
        "title": "Digital Arrest Video Call Story",
        "input_type": "text",
        "text": (
            "Caller claimed to be Inspector Vikram from Mumbai Crime Branch on Skype video call. "
            "Said Dear Rajesh Sharma, your Aadhaar 4821 9034 1122 was used in a FedEx parcel with MDMA drugs. "
            "Threatened digital arrest unless Rs 45,000 is sent to verify@okaxis or +91 9876543210 immediately."
        ),
    },
    {
        "id": "fake_kyc_sms",
        "title": "Fake Bank KYC & Link SMS",
        "input_type": "text",
        "text": (
            "URGENT: Dear Priya Patel, your SBI YONO account 30981234567 will be blocked tonight. "
            "Update PAN & KYC now at http://sbi-kyc-fast.in/verify or download SBI_KYC.apk. "
            "Call helpdesk 9811223344."
        ),
    },
    {
        "id": "fake_qr_olx",
        "title": "OLX / Shopkeeper QR Code Trap",
        "input_type": "text",
        "text": (
            "Buyer posing as an army officer on OLX offered Rs 12,000 for a sofa. "
            "Sent a QR code on WhatsApp from +91 9123456789 and told the seller to scan and enter UPI PIN "
            "to receive advance payment to rahul99@ybl."
        ),
    },
    {
        "id": "fake_job_telegram",
        "title": "Work-From-Home Telegram Task Offer",
        "input_type": "text",
        "text": (
            "HR Meera Verma messaged: Earn Rs 3,000-5,000 daily liking YouTube videos from home! "
            "Join https://t.me/fast_earn_india99. Paid Rs 150 first, then asked for Rs 5,000 prepaid task deposit."
        ),
    },
]


def _to_web_url(abs_or_rel: Optional[str]) -> Optional[str]:
    if not abs_or_rel:
        return None
    abs_p = os.path.abspath(abs_or_rel)
    out_abs = os.path.abspath(OUTPUTS_DIR)
    if abs_p.startswith(out_abs):
        rel = os.path.relpath(abs_p, out_abs).replace("\\", "/")
        return f"/outputs/{rel}"
    return None


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    index_path = os.path.join(STATIC_DIR, "index.html")
    if not os.path.exists(index_path):
        return HTMLResponse("<h1>SatarkAI Scam Studio</h1><p>UI loading...</p>")
    with open(index_path, "r", encoding="utf-8") as f:
        return HTMLResponse(f.read())


@app.get("/api/meta")
def get_meta() -> dict:
    return {
        "languages": [
            {"code": code, "name": info["name"], "native": info["native"]}
            for code, info in SUPPORTED_LANGUAGES.items()
        ],
        "audiences": [
            {"code": code, "label": info["label"]["en"], "label_hi": info["label"]["hi"]}
            for code, info in AUDIENCES.items()
        ],
        "presets": PRESET_INPUTS,
    }


@app.post("/api/generate")
def generate_endpoint(
    input_type: str = Form("text"),
    text: str = Form(""),
    language: str = Form("hi"),
    audience: str = Form("family"),
    formats: str = Form("reel,carousel,poster"),
    file: Optional[UploadFile] = File(None),
) -> dict:
    fmt_list: List[str] = [f.strip().lower() for f in formats.split(",") if f.strip()]
    if not fmt_list:
        fmt_list = ["reel", "carousel", "poster"]

    temp_file_path: Optional[str] = None
    if file is not None and file.filename:
        suffix = os.path.splitext(file.filename)[1] or ".bin"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            shutil.copyfileobj(file.file, tmp)
            temp_file_path = tmp.name

    if not text.strip() and not temp_file_path:
        raise HTTPException(status_code=400, detail="Provide text, a URL, an image screenshot, or an audio recording.")

    try:
        manifest = generate_studio_package(
            input_type=input_type,
            text=text,
            file_path=temp_file_path,
            language=language,
            audience=audience,
            formats=fmt_list,
            base_outputs_dir=OUTPUTS_DIR,
        )
    finally:
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
            except OSError:
                pass

    out = manifest["outputs"]
    web_outputs = {
        "reel_mp4": _to_web_url(out.get("reel_mp4")),
        "reel_duration_seconds": out.get("reel_duration_seconds"),
        "reel_size_kb": out.get("reel_size_kb"),
        "captions_srt": _to_web_url(out.get("captions_srt")),
        "carousel_slides": [_to_web_url(p) for p in out.get("carousel_slides", [])],
        "carousel_pdf": _to_web_url(out.get("carousel_pdf")),
        "alt_texts": out.get("alt_texts", []),
        "poster_phone": _to_web_url(out.get("poster_phone")),
        "poster_a4": _to_web_url(out.get("poster_a4")),
        "poster_a4_bw": _to_web_url(out.get("poster_a4_bw")),
        "poster_a4_pdf": _to_web_url(out.get("poster_a4_pdf")),
        "poster_alt": out.get("poster_alt"),
        "sanitized_evidence": _to_web_url(out.get("sanitized_evidence")),
        "zip_bundle": _to_web_url(out.get("zip_bundle")),
    }

    return {
        "job_id": manifest["job_id"],
        "elapsed_seconds": manifest["elapsed_seconds"],
        "analysis": manifest["analysis"],
        "whatsapp_message": manifest["whatsapp_message"],
        "urls": web_outputs,
    }


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<rect width="64" height="64" rx="14" fill="#0F172A"/>'
        '<circle cx="32" cy="32" r="14" fill="#F59E0B"/>'
        '</svg>'
    )
    return Response(content=svg, media_type="image/svg+xml")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "studio": "SatarkAI Scam Studio"}
