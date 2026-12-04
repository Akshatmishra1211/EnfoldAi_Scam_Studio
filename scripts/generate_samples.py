"""Generate the required samples/ folder from diverse inputs, languages, and audiences."""

from __future__ import annotations

import asyncio
import os
import sys
import tempfile

import edge_tts
import qrcode
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.studio import generate_studio_package  # noqa: E402

SAMPLES_DIR = os.path.join(BASE_DIR, "samples")


def _make_synthetic_qr_screenshot(out_path: str) -> None:
    """Create a synthetic WhatsApp/OLX scam QR screenshot (no real user data)."""
    canvas = Image.new("RGB", (820, 960), "#F8FAFC")
    draw = ImageDraw.Draw(canvas)
    font_b = ImageFont.truetype("arialbd.ttf", 30)
    font_r = ImageFont.truetype("arial.ttf", 26)

    draw.rectangle([0, 0, 820, 96], fill="#075E54")
    draw.text((32, 30), "Unknown Buyer (+91 9123456789)", fill="#FFFFFF", font=font_b)
    draw.text((36, 130), "OLX Advance Payment Rs 12,000", fill="#0F172A", font=font_b)
    draw.text((36, 178), "Scan this QR code and enter your UPI PIN", fill="#1E293B", font=font_r)
    draw.text((36, 218), "to RECEIVE money from buyer99@okaxis", fill="#1E293B", font=font_r)

    qr = qrcode.make("upi://pay?pa=scam-demo@ybl&pn=Demo&am=12000").convert("RGB").resize((420, 420))
    canvas.paste(qr, (200, 300))
    draw.text((150, 760), "[Synthetic Demo Input - EnfoldAI]", fill="#64748B", font=font_r)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    canvas.save(out_path)


async def _make_synthetic_voice_note(out_path: str) -> None:
    """Create a synthetic scam call voice note for audio input testing."""
    script = (
        "Hello, this is FedEx courier security desk. A parcel with illegal drugs "
        "was seized at Mumbai customs using your Aadhaar number. "
        "Stay on the call and transfer money for police clearance."
    )
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    comm = edge_tts.Communicate(script, voice="en-IN-PrabhatNeural")
    await comm.save(out_path)


def main() -> None:
    os.makedirs(SAMPLES_DIR, exist_ok=True)

    # Sample 1: Text input (Digital Arrest victim/advisory story with PII) -> Hindi, Family Group
    s1_dir = os.path.join(SAMPLES_DIR, "01_digital_arrest_text_hi_family")
    s1_text = (
        "Caller posed as CBI officer on Skype video call. Said Dear Rajesh Verma, "
        "your Aadhaar 4821 9034 1122 is linked to money laundering. Threatened digital arrest "
        "unless Rs 50,000 is sent to verify@okaxis or +91 9876543210."
    )
    os.makedirs(s1_dir, exist_ok=True)
    m1 = generate_studio_package(
        input_type="text",
        text=s1_text,
        language="hi",
        audience="family",
        formats=["reel", "carousel", "poster"],
        output_dir=s1_dir,
    )
    with open(os.path.join(s1_dir, "input_sanitized.txt"), "w", encoding="utf-8") as f:
        f.write(m1["analysis"]["extracted_preview"])
    print("Sample 1 done:", m1["elapsed_seconds"], "s ->", s1_dir)

    with tempfile.TemporaryDirectory() as tmp:
        # Sample 2: Image screenshot input (Synthetic QR code WhatsApp scam) -> Tamil, Shopkeepers/Merchants
        s2_dir = os.path.join(SAMPLES_DIR, "02_fake_qr_image_ta_merchants")
        qr_input = os.path.join(tmp, "input_fake_qr_screenshot.png")
        _make_synthetic_qr_screenshot(qr_input)
        m2 = generate_studio_package(
            input_type="image",
            file_path=qr_input,
            language="ta",
            audience="merchants",
            formats=["reel", "carousel", "poster"],
            output_dir=s2_dir,
        )
        print("Sample 2 done:", m2["elapsed_seconds"], "s ->", s2_dir)

        # Sample 3: Audio voice-note input (Synthetic FedEx/Customs call) -> English, Senior Citizens
        s3_dir = os.path.join(SAMPLES_DIR, "03_courier_voice_en_seniors")
        audio_input = os.path.join(tmp, "input_scam_voice_note.mp3")
        asyncio.run(_make_synthetic_voice_note(audio_input))
        m3 = generate_studio_package(
            input_type="audio",
            file_path=audio_input,
            language="en",
            audience="seniors",
            formats=["reel", "carousel", "poster"],
            output_dir=s3_dir,
        )
        print("Sample 3 done:", m3["elapsed_seconds"], "s ->", s3_dir)

    # Sample 4: Phishing SMS / Fake KYC Link -> Marathi, Youth
    s4_dir = os.path.join(SAMPLES_DIR, "04_fake_kyc_sms_mr_youth")
    s4_text = (
        "URGENT SMS: Dear Priya Kulkarni, your SBI account 309812345678 will be blocked tonight! "
        "Update KYC immediately at http://fake-sbi.in/kyc or download SBI_Update.apk. "
        "Helpdesk: +91 9811223344."
    )
    os.makedirs(s4_dir, exist_ok=True)
    m4 = generate_studio_package(
        input_type="text",
        text=s4_text,
        language="mr",
        audience="youth",
        formats=["reel", "carousel", "poster"],
        output_dir=s4_dir,
    )
    with open(os.path.join(s4_dir, "input_sanitized.txt"), "w", encoding="utf-8") as f:
        f.write(m4["analysis"]["extracted_preview"])
    print("Sample 4 done:", m4["elapsed_seconds"], "s ->", s4_dir)


if __name__ == "__main__":
    main()
