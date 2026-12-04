"""Automated tests for SatarkAI Scam Studio safety, word limits, and outputs."""

from __future__ import annotations

import os
import tempfile

from PIL import Image, ImageDraw, ImageFont

from app.analyzer import analyze_input
from app.i18n import SCAM_CATALOG, SUPPORTED_LANGUAGES, enforce_max_words, get_scam_pack
from app.safety import defang_urls, sanitize_image_file, sanitize_text


def test_pii_redaction_and_official_helpline_preserved():
    raw = (
        "Dear Rajesh Sharma, call +91 9876543210 or pay to rahul99@ybl "
        "for account 309812345678. Official help: call 1930 or visit cybercrime.gov.in."
    )
    report = sanitize_text(raw)
    assert "Rajesh Sharma" not in report.sanitized_text
    assert "9876543210" not in report.sanitized_text
    assert "rahul99@ybl" not in report.sanitized_text
    assert "309812345678" not in report.sanitized_text
    assert "1930" in report.sanitized_text
    assert "cybercrime.gov.in" in report.sanitized_text


def test_url_defanging_preserves_official_domains():
    text = "Visit http://fake-sbi.in/kyc or https://bit.ly/3scam or https://cybercrime.gov.in/ and https://sancharsaathi.gov.in/"
    safe, defanged = defang_urls(text)
    assert "hxxp://fake-sbi[.]in/kyc" in safe
    assert "hxxps://bit[.]ly/3scam" in safe
    assert "https://cybercrime.gov.in/" in safe
    assert "https://sancharsaathi.gov.in/" in safe
    assert len(defanged) == 2


def test_carousel_slides_strictly_5_to_8_and_max_12_words():
    for scam_key in SCAM_CATALOG:
        for lang in SUPPORTED_LANGUAGES:
            pack = get_scam_pack(scam_key, lang, "family")
            slides = pack["carousel_slides"]
            assert 5 <= len(slides) <= 8, f"{scam_key}/{lang} slide count={len(slides)}"
            for s in slides:
                assert len(s.split()) <= 12, f"{scam_key}/{lang} slide too long: {s}"
            assert "1930" in " ".join(slides)
            assert "cybercrime.gov.in" in " ".join(slides)


def test_enforce_max_words():
    long_line = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen"
    trimmed = enforce_max_words(long_line, 12)
    assert len(trimmed.split()) <= 12


def test_qr_blur_and_image_analysis():
    import qrcode

    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "fake_qr_msg.png")
        dst = os.path.join(tmp, "sanitized.png")

        canvas = Image.new("RGB", (800, 900), "white")
        draw = ImageDraw.Draw(canvas)
        font = ImageFont.truetype("arial.ttf", 28)
        draw.text((40, 40), "Scan QR to receive Rs 12000 OLX payment", fill="black", font=font)
        draw.text((40, 90), "Call +91 9876543210 or pay rahul@okaxis", fill="black", font=font)

        qr_img = qrcode.make("upi://pay?pa=scammer@ybl&am=12000").convert("RGB").resize((360, 360))
        canvas.paste(qr_img, (220, 220))
        canvas.save(src)

        qr_count, _ = sanitize_image_file(src, dst)
        assert qr_count >= 1
        assert os.path.exists(dst)

        res = analyze_input(input_type="image", file_path=src, work_dir=tmp, language="hi", audience="merchants")
        assert res.scam_key == "upi_qr"
        assert res.safety_report.qr_codes_blurred >= 1
        assert "1930" in res.what_to_do


def test_web_api_meta_and_health():
    from app.main import get_meta, health

    assert health()["status"] == "ok"
    meta = get_meta()
    lang_codes = {item["code"] for item in meta["languages"]}
    assert {"hi", "en", "ta", "te", "mr", "bn"}.issubset(lang_codes)
    assert len(meta["audiences"]) == 4
    assert len(meta["presets"]) >= 3

