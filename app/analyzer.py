"""Input ingestion (text, URL/advisory, image screenshot, audio/voice-note) and scam analysis."""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import imageio_ffmpeg
import requests

from app.i18n import AUDIENCES, SCAM_CATALOG, SUPPORTED_LANGUAGES, enforce_max_words, get_scam_pack
from app.safety import SafetyReport, sanitize_image_file, sanitize_text


@dataclass
class AnalysisResult:
    """Structured scam analysis ready for rendering across all output formats."""

    input_type: str
    scam_key: str
    scam_type: str
    hook: str
    warning_signs: List[str]
    targets: str
    what_to_do: str
    official_short: str
    language: str
    language_name: str
    audience: str
    audience_label: str
    reel_lines: List[str]
    carousel_slides: List[str]
    ui: Dict[str, str]
    icon: str
    nudge: str
    extracted_raw_preview: str
    safety_report: SafetyReport
    sanitized_image_path: Optional[str] = None
    ai_mode: str = "built-in-engine"
    detected_signals: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return {
            "input_type": self.input_type,
            "scam_key": self.scam_key,
            "scam_type": self.scam_type,
            "hook": self.hook,
            "warning_signs": self.warning_signs,
            "targets": self.targets,
            "what_to_do": self.what_to_do,
            "official_short": self.official_short,
            "language": self.language,
            "language_name": self.language_name,
            "audience": self.audience,
            "audience_label": self.audience_label,
            "reel_lines": self.reel_lines,
            "carousel_slides": self.carousel_slides,
            "icon": self.icon,
            "nudge": self.nudge,
            "extracted_preview": self.extracted_raw_preview,
            "safety_summary": self.safety_report.summary_items(),
            "defanged_urls": self.safety_report.defanged_urls,
            "redactions": self.safety_report.redactions,
            "qr_codes_blurred": self.safety_report.qr_codes_blurred,
            "faces_blurred": self.safety_report.faces_blurred,
            "ai_mode": self.ai_mode,
            "detected_signals": self.detected_signals,
        }


def extract_text_from_image(image_path: str) -> str:
    """Run local OCR on an image screenshot."""
    # Primary: RapidOCR (fast, local ONNX, supports Latin + multilingual)
    try:
        from rapidocr_onnxruntime import RapidOCR

        engine = RapidOCR()
        result, _ = engine(image_path)
        if result:
            lines = [item[1] for item in result if len(item) >= 2 and item[1]]
            text = "\n".join(lines).strip()
            if text:
                return text
    except Exception:
        pass

    # Fallback: Windows built-in WinRT OCR via PowerShell (works offline on Windows 10/11)
    try:
        ps_script = (
            "Add-Type -AssemblyName System.Runtime.WindowsRuntime; "
            "$null = [Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]; "
            "$null = [Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]; "
            "$null = [Windows.Graphics.Imaging.BitmapDecoder,Windows.Foundation,ContentType=WindowsRuntime]; "
            "$file = [Windows.Storage.StorageFile]::GetFileFromPathAsync($env:OCR_IMG).GetAwaiter().GetResult(); "
            "$stream = $file.OpenAsync([Windows.Storage.FileAccessMode]::Read).GetAwaiter().GetResult(); "
            "$dec = [Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream).GetAwaiter().GetResult(); "
            "$bmp = $dec.GetSoftwareBitmapAsync().GetAwaiter().GetResult(); "
            "$eng = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages(); "
            "$res = $eng.RecognizeAsync($bmp).GetAwaiter().GetResult(); "
            "Write-Output $res.Text"
        )
        env = os.environ.copy()
        env["OCR_IMG"] = os.path.abspath(image_path)
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=20,
            env=env,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except Exception:
        pass

    return ""


def extract_text_from_audio(audio_path: str, language: str = "en") -> str:
    """Convert audio/voice-note to 16kHz WAV with ffmpeg and transcribe speech."""
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = tmp.name

    try:
        subprocess.run(
            [ffmpeg, "-y", "-i", audio_path, "-ar", "16000", "-ac", "1", wav_path],
            capture_output=True,
            check=True,
            timeout=30,
        )
        import speech_recognition as sr

        rec = sr.Recognizer()
        with sr.AudioFile(wav_path) as source:
            audio_data = rec.record(source)

        lang_tag = SUPPORTED_LANGUAGES.get(language, {}).get("speech_lang", "en-IN")
        try:
            text = rec.recognize_google(audio_data, language=lang_tag)
            if text:
                return text
        except Exception:
            if lang_tag != "en-IN":
                try:
                    return rec.recognize_google(audio_data, language="en-IN")
                except Exception:
                    pass
    except Exception:
        pass
    finally:
        if os.path.exists(wav_path):
            try:
                os.remove(wav_path)
            except OSError:
                pass
    return ""


def fetch_article_text(url: str) -> str:
    """Fetch readable text from a news article or advisory URL."""
    try:
        resp = requests.get(
            url.strip(),
            timeout=10,
            headers={"User-Agent": "SatarkAI-ScamStudio/1.0"},
        )
        resp.raise_for_status()
        html = resp.text
        # Strip scripts/styles and HTML tags safely
        html = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
        text = re.sub(r"<[^>]+>", " ", html)
        text = re.sub(r"\s+", " ", text).strip()
        return text[:4000]
    except Exception:
        return url


def classify_scam(text: str, qr_detected: bool = False) -> tuple[str, List[str]]:
    """Score input text against Indian scam archetypes and extract detected signals."""
    lower = (text or "").lower()
    scores: Dict[str, int] = {k: 0 for k in SCAM_CATALOG}
    signals: List[str] = []

    for key, data in SCAM_CATALOG.items():
        for kw in data["keywords"]:
            if kw in lower:
                scores[key] += 2 if len(kw) > 5 else 1
                if kw not in signals and len(signals) < 5:
                    signals.append(kw)

    if qr_detected:
        scores["upi_qr"] += 5
        signals.insert(0, "QR code detected & blurred")

    if "hxxp" in lower or "[.]" in lower or "http" in lower:
        scores["kyc_apk"] += 1
        signals.append("Suspicious link disabled")

    best_key = max(scores, key=lambda k: scores[k])
    if scores[best_key] == 0:
        # Sensible default based on phrasing
        if "call" in lower or "police" in lower or "arrest" in lower:
            best_key = "digital_arrest"
        elif "pay" in lower or "upi" in lower or "rupee" in lower or "₹" in lower:
            best_key = "upi_qr"
        else:
            best_key = "kyc_apk"
    return best_key, signals[:5]


def _maybe_enrich_with_llm(
    sanitized_text: str,
    pack: Dict,
    language: str,
    audience: str,
) -> Optional[Dict]:
    """Optionally enrich scam breakdown with Gemini API if GEMINI_API_KEY is configured."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or len(sanitized_text.strip()) < 15:
        return None

    lang_name = SUPPORTED_LANGUAGES[language]["name"]
    aud_label = AUDIENCES[audience]["label"]["en"]
    prompt = (
        f"You are SatarkAI (with EnfoldAI) Scam Shield. Analyze this sanitized Indian scam input and output JSON ONLY.\n"
        f"Language: {lang_name} ({language}). Audience: {aud_label}.\n"
        f"Input:\n{sanitized_text[:1500]}\n\n"
        f"Rules:\n"
        f"1. Never include personal names, phone numbers, UPI IDs, account numbers, or live links.\n"
        f"2. Never blame victims or stereotype.\n"
        f"3. Official advice MUST only cite: 1930, cybercrime.gov.in, Chakshu on sancharsaathi.gov.in.\n"
        f"4. Each carousel_slide MUST be <= 12 words in {lang_name}.\n"
        f"5. Return JSON with keys: scam_type, hook, targets, warning_signs (list of 3 short strings), "
        f"carousel_slides (list of 6 strings <=12 words each, ending on 1930/cybercrime.gov.in/Chakshu), "
        f"reel_lines (list of 5 short spoken lines)."
    )
    try:
        endpoints = [
            f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}",
            f"https://aiplatform.googleapis.com/v1/publishers/google/models/gemini-2.5-flash:generateContent?key={api_key}",
        ]
        if api_key.startswith("AQ."):
            endpoints.reverse()

        resp = None
        for url in endpoints:
            r = requests.post(
                url,
                json={"contents": [{"role": "user", "parts": [{"text": prompt}]}]},
                timeout=15,
            )
            if r.status_code == 200:
                resp = r
                break
        if resp is None:
            return None
        raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        match = re.search(r"\{.*\}", raw, re.S)
        if not match:
            return None
        parsed = json.loads(match.group(0))
        if isinstance(parsed.get("warning_signs"), list) and len(parsed["warning_signs"]) >= 2:
            # Re-sanitize LLM output for absolute safety
            parsed["scam_type"] = sanitize_text(str(parsed.get("scam_type", pack["scam_type"]))).sanitized_text
            parsed["hook"] = sanitize_text(str(parsed.get("hook", pack["hook"]))).sanitized_text
            parsed["targets"] = sanitize_text(str(parsed.get("targets", pack["targets"]))).sanitized_text
            parsed["warning_signs"] = [
                sanitize_text(str(x)).sanitized_text for x in parsed["warning_signs"][:4]
            ]
            slides = parsed.get("carousel_slides") or pack["carousel_slides"]
            parsed["carousel_slides"] = [
                enforce_max_words(sanitize_text(str(s)).sanitized_text, 12) for s in slides[:8]
            ]
            if len(parsed["carousel_slides"]) < 5:
                parsed["carousel_slides"] = pack["carousel_slides"]
            reel = parsed.get("reel_lines") or pack["reel_lines"]
            parsed["reel_lines"] = [sanitize_text(str(r)).sanitized_text for r in reel[:6]]
            return parsed
    except Exception:
        return None
    return None


def analyze_input(
    *,
    input_type: str,
    text: str = "",
    file_path: Optional[str] = None,
    work_dir: Optional[str] = None,
    language: str = "hi",
    audience: str = "family",
) -> AnalysisResult:
    """Ingest text, URL, image screenshot, or audio/voice-note and produce a safe AnalysisResult."""
    lang = language if language in SUPPORTED_LANGUAGES else "hi"
    aud = audience if audience in AUDIENCES else "family"

    combined_raw = (text or "").strip()
    qr_blurred = 0
    faces_blurred = 0
    sanitized_img_out: Optional[str] = None

    if input_type == "url" and combined_raw.startswith(("http://", "https://")):
        fetched = fetch_article_text(combined_raw)
        combined_raw = f"{combined_raw}\n{fetched}".strip()
    elif input_type == "image" and file_path and os.path.exists(file_path):
        out_dir = work_dir or os.path.dirname(file_path)
        sanitized_img_out = os.path.join(out_dir, "sanitized_evidence.png")
        qr_blurred, faces_blurred = sanitize_image_file(file_path, sanitized_img_out)
        ocr_text = extract_text_from_image(file_path)
        combined_raw = "\n".join(filter(None, [combined_raw, ocr_text])).strip()
    elif input_type == "audio" and file_path and os.path.exists(file_path):
        transcript = extract_text_from_audio(file_path, language=lang)
        combined_raw = "\n".join(filter(None, [combined_raw, transcript])).strip()
        if not combined_raw:
            combined_raw = os.path.basename(file_path).replace("_", " ").replace("-", " ")

    safety_report = sanitize_text(combined_raw)
    safety_report.qr_codes_blurred = qr_blurred
    safety_report.faces_blurred = faces_blurred

    scam_key, signals = classify_scam(
        safety_report.sanitized_text,
        qr_detected=(qr_blurred > 0),
    )
    pack = get_scam_pack(scam_key, lang, aud)

    ai_mode = "built-in-engine"
    enriched = _maybe_enrich_with_llm(safety_report.sanitized_text, pack, lang, aud)
    if enriched:
        ai_mode = "gemini-api + safety-guard"
        scam_type = enriched["scam_type"]
        hook = enriched["hook"]
        targets = enriched["targets"]
        warning_signs = enriched["warning_signs"]
        carousel_slides = enriched["carousel_slides"]
        reel_lines = enriched["reel_lines"]
    else:
        scam_type = pack["scam_type"]
        hook = pack["hook"]
        targets = pack["targets"]
        warning_signs = pack["warning_signs"]
        carousel_slides = pack["carousel_slides"]
        reel_lines = pack["reel_lines"]

    preview = safety_report.sanitized_text[:420].strip()
    if len(safety_report.sanitized_text) > 420:
        preview += "..."

    return AnalysisResult(
        input_type=input_type,
        scam_key=scam_key,
        scam_type=scam_type,
        hook=hook,
        warning_signs=warning_signs,
        targets=targets,
        what_to_do=pack["what_to_do"],
        official_short=pack["official_short"],
        language=lang,
        language_name=pack["language_name"],
        audience=aud,
        audience_label=pack["audience_label"],
        reel_lines=reel_lines,
        carousel_slides=carousel_slides,
        ui=pack["ui"],
        icon=pack["icon"],
        nudge=pack["nudge"],
        extracted_raw_preview=preview,
        safety_report=safety_report,
        sanitized_image_path=sanitized_img_out,
        ai_mode=ai_mode,
        detected_signals=signals,
    )
