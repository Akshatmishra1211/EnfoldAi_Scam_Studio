"""End-to-end SatarkAI Scam Studio pipeline orchestrator."""

from __future__ import annotations

import json
import os
import time
import uuid
import zipfile
from typing import Dict, List, Optional

from app.analyzer import AnalysisResult, analyze_input
from app.reel_maker import render_reel
from app.renderer import render_carousel_and_posters


def build_whatsapp_message(analysis: AnalysisResult) -> str:
    """Create a concise, share-ready WhatsApp family group warning message."""
    signs = "\n".join(f"• {s}" for s in analysis.warning_signs[:3])
    return (
        f"⚠️ *{analysis.ui['scam_alert']}: {analysis.scam_type}*\n\n"
        f"*{analysis.hook}*\n\n"
        f"*{analysis.ui['warning_signs']}:*\n{signs}\n\n"
        f"✅ *{analysis.ui['what_to_do']}:*\n{analysis.what_to_do}\n\n"
        f"_{analysis.nudge}_\n"
        f"— *SatarkAI • EnfoldAI*"
    )


def generate_studio_package(
    *,
    input_type: str,
    text: str = "",
    file_path: Optional[str] = None,
    language: str = "hi",
    audience: str = "family",
    formats: Optional[List[str]] = None,
    output_dir: Optional[str] = None,
    base_outputs_dir: str = "outputs",
) -> Dict:
    """Run full pipeline from input to Reel + Carousel + Static Posters + Alt-text + ZIP."""
    t0 = time.perf_counter()
    selected = set(formats or ["reel", "carousel", "poster"])

    job_id = uuid.uuid4().hex[:10]
    out_dir = output_dir or os.path.join(base_outputs_dir, job_id)
    os.makedirs(out_dir, exist_ok=True)

    analysis = analyze_input(
        input_type=input_type,
        text=text,
        file_path=file_path,
        work_dir=out_dir,
        language=language,
        audience=audience,
    )

    outputs: Dict = {}
    if "carousel" in selected or "poster" in selected:
        visuals = render_carousel_and_posters(analysis, out_dir)
        outputs.update(visuals)

    if "reel" in selected:
        reel_info = render_reel(analysis, out_dir)
        outputs.update(reel_info)

    wa_text = build_whatsapp_message(analysis)
    wa_path = os.path.join(out_dir, "whatsapp_share.txt")
    with open(wa_path, "w", encoding="utf-8") as f:
        f.write(wa_text)

    # Package all generated outputs into a lightweight ZIP for 1-tap download
    zip_path = os.path.join(out_dir, "satarkai_scam_kit.zip")
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for root, _dirs, files in os.walk(out_dir):
            for fname in sorted(files):
                if fname in {"satarkai_scam_kit.zip", "enfoldai_scam_kit.zip"}:
                    continue
                full_p = os.path.join(root, fname)
                rel_p = os.path.relpath(full_p, out_dir)
                zf.write(full_p, rel_p)

    elapsed = round(time.perf_counter() - t0, 2)
    manifest = {
        "job_id": os.path.basename(out_dir),
        "output_dir": os.path.abspath(out_dir),
        "elapsed_seconds": elapsed,
        "analysis": analysis.to_dict(),
        "whatsapp_message": wa_text,
        "outputs": {
            "reel_mp4": outputs.get("reel_mp4"),
            "reel_duration_seconds": outputs.get("duration_seconds"),
            "reel_size_kb": outputs.get("size_kb"),
            "captions_srt": outputs.get("captions_srt"),
            "reel_alt_txt": outputs.get("reel_alt_txt"),
            "carousel_slides": outputs.get("carousel_slides", []),
            "carousel_pdf": outputs.get("carousel_pdf"),
            "carousel_alt_json": outputs.get("carousel_alt_json"),
            "alt_texts": outputs.get("alt_texts", []),
            "poster_phone": outputs.get("poster_phone"),
            "poster_a4": outputs.get("poster_a4"),
            "poster_a4_bw": outputs.get("poster_a4_bw"),
            "poster_a4_pdf": outputs.get("poster_a4_pdf"),
            "poster_alt_txt": outputs.get("poster_alt_txt"),
            "poster_alt": outputs.get("poster_alt"),
            "sanitized_evidence": analysis.sanitized_image_path,
            "whatsapp_share_txt": wa_path,
            "zip_bundle": zip_path,
        },
    }

    manifest_path = os.path.join(out_dir, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    return manifest
