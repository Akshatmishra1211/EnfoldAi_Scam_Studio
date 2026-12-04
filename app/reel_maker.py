"""9:16 vertical scam awareness Reel generator (Edge-TTS voiceover + synced Indic captions + H.264 MP4)."""

from __future__ import annotations

import asyncio
import html
import os
import subprocess
import wave
from typing import Dict, List, Tuple

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

from app.analyzer import AnalysisResult
from app.i18n import SUPPORTED_LANGUAGES
from app.renderer import find_browser_executable, get_svg_illustration


def _format_srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    hrs = ms // 3_600_000
    ms %= 3_600_000
    mins = ms // 60_000
    ms %= 60_000
    secs = ms // 1000
    rem_ms = ms % 1000
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{rem_ms:03d}"


async def _synthesize_edge_tts(text: str, voice: str, out_mp3: str) -> bool:
    try:
        import edge_tts

        communicate = edge_tts.Communicate(text=text, voice=voice, rate="+2%")
        await communicate.save(out_mp3)
        return os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 500
    except Exception:
        return False


def _synthesize_windows_sapi(text: str, out_wav: str) -> bool:
    """Offline fallback TTS on Windows using System.Speech."""
    try:
        ps = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$s.SetOutputToWaveFile($env:TTS_OUT); "
            "$s.Speak($env:TTS_TEXT); "
            "$s.Dispose()"
        )
        env = os.environ.copy()
        env["TTS_OUT"] = os.path.abspath(out_wav)
        env["TTS_TEXT"] = text
        proc = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=20, env=env)
        return proc.returncode == 0 and os.path.exists(out_wav) and os.path.getsize(out_wav) > 1000
    except Exception:
        return False


def _generate_silence_wav(out_wav: str, duration: float = 3.5) -> None:
    sample_rate = 22050
    n_frames = int(sample_rate * duration)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * n_frames)


def _to_wav_and_duration(src_audio: str, out_wav: str, ffmpeg: str) -> float:
    subprocess.run(
        [ffmpeg, "-y", "-i", src_audio, "-ar", "22050", "-ac", "1", out_wav],
        capture_output=True,
        check=True,
        timeout=20,
    )
    with wave.open(out_wav, "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return max(1.5, frames / float(rate))


def _pad_wav(in_wav: str, out_wav: str, target_dur: float, ffmpeg: str) -> float:
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            in_wav,
            "-af",
            f"apad=whole_dur={target_dur:.2f}",
            "-ar",
            "22050",
            "-ac",
            "1",
            out_wav,
        ],
        capture_output=True,
        check=True,
        timeout=20,
    )
    return target_dur


def _build_reel_frame_html(
    analysis: AnalysisResult,
    *,
    scene_idx: int,
    total_scenes: int,
    caption_text: str,
) -> str:
    is_hook = scene_idx == 0
    is_final = scene_idx == total_scenes - 1

    if is_hook:
        bg = "linear-gradient(165deg, #111827 0%, #7C2D12 100%)"
        card_bg = "#1E293B"
        card_fg = "#FFFFFF"
        accent = "#F59E0B"
        kicker = f"▲ {analysis.ui['scam_alert']}"
        headline = analysis.hook
        svg = get_svg_illustration(analysis.icon)
    elif is_final:
        bg = "linear-gradient(165deg, #0F172A 0%, #1E3A8A 100%)"
        card_bg = "#FFFFFF"
        card_fg = "#0F172A"
        accent = "#1D4ED8"
        kicker = f"✔ {analysis.ui['what_to_do']}"
        headline = "1930 • cybercrime.gov.in • Chakshu"
        svg = get_svg_illustration("shield_help")
    else:
        bg = "linear-gradient(165deg, #111827 0%, #334155 100%)"
        card_bg = "#FFFBEB"
        card_fg = "#0F172A"
        accent = "#D97706"
        kicker = f"! {analysis.scam_type}"
        sign_idx = min(scene_idx - 1, len(analysis.warning_signs) - 1)
        headline = analysis.warning_signs[sign_idx] if analysis.warning_signs else analysis.hook
        svg = get_svg_illustration(analysis.icon)

    progress_pct = int(((scene_idx + 1) / float(total_scenes)) * 100)

    return f"""<!DOCTYPE html>
<html lang="{html.escape(analysis.language)}">
<head>
<meta charset="utf-8" />
<style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: 720px;
  height: 1280px;
  background: {bg};
  font-family: 'Nirmala UI', 'Noto Sans Devanagari', 'Noto Sans Tamil', 'Noto Sans Telugu', 'Noto Sans Bengali', 'Segoe UI', Arial, sans-serif;
  color: #FFFFFF;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 36px 34px 44px 34px;
}}
.progress-track {{
  width: 100%;
  height: 10px;
  background: rgba(255,255,255,0.22);
  border-radius: 999px;
  overflow: hidden;
}}
.progress-fill {{
  width: {progress_pct}%;
  height: 100%;
  background: #FBBF24;
}}
.top-row {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 16px;
}}
.brand {{
  display: inline-flex;
  align-items: center;
  gap: 8px;
  background: #FFFFFF;
  color: #0F172A;
  padding: 8px 18px;
  border-radius: 999px;
  font-size: 22px;
  font-weight: 900;
}}
.dot {{
  width: 11px;
  height: 11px;
  border-radius: 50%;
  background: #D97706;
}}
.lang-chip {{
  font-size: 20px;
  font-weight: 800;
  padding: 8px 16px;
  border-radius: 999px;
  background: rgba(255,255,255,0.16);
  border: 2px solid rgba(255,255,255,0.35);
}}
.card {{
  background: {card_bg};
  color: {card_fg};
  border: 6px solid {accent};
  border-radius: 30px;
  padding: 36px 30px;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 24px;
}}
.kicker {{
  background: {accent};
  color: #FFFFFF;
  font-size: 24px;
  font-weight: 900;
  padding: 10px 24px;
  border-radius: 999px;
}}
.card-svg svg {{
  width: 160px;
  height: 125px;
}}
.headline {{
  font-size: 40px;
  line-height: 1.28;
  font-weight: 900;
}}
.target-note {{
  font-size: 21px;
  font-weight: 700;
  opacity: 0.85;
}}
.caption-box {{
  background: rgba(0, 0, 0, 0.86);
  border: 3px solid #FBBF24;
  border-radius: 22px;
  padding: 22px 24px;
  text-align: center;
}}
.caption-text {{
  font-size: 31px;
  line-height: 1.34;
  font-weight: 800;
  color: #FFFFFF;
}}
.sub-footer {{
  margin-top: 12px;
  text-align: center;
  font-size: 19px;
  font-weight: 700;
  color: #E2E8F0;
}}
</style>
</head>
<body>
  <div>
    <div class="progress-track"><div class="progress-fill"></div></div>
    <div class="top-row">
      <div class="brand"><span class="dot"></span>SatarkAI • EnfoldAI</div>
      <div class="lang-chip">{html.escape(analysis.language_name)} • {scene_idx + 1}/{total_scenes}</div>
    </div>
  </div>

  <div class="card">
    <div class="kicker">{html.escape(kicker)}</div>
    <div class="card-svg">{svg}</div>
    <div class="headline">{html.escape(headline)}</div>
    <div class="target-note">{html.escape(analysis.audience_label)}</div>
  </div>

  <div>
    <div class="caption-box">
      <div class="caption-text">{html.escape(caption_text)}</div>
    </div>
    <div class="sub-footer">SatarkAI • EnfoldAI • 1930 • cybercrime.gov.in • Chakshu</div>
  </div>
</body>
</html>"""


def render_reel(analysis: AnalysisResult, output_dir: str) -> Dict:
    """Generate a 9:16 MP4 reel (15-45s) with synced voiceover and captions."""
    reel_dir = os.path.join(output_dir, "reel")
    os.makedirs(reel_dir, exist_ok=True)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()

    lines = list(analysis.reel_lines)
    if len(lines) < 5:
        lines.append(analysis.what_to_do)

    voice = SUPPORTED_LANGUAGES.get(analysis.language, {}).get("voice", "en-IN-NeerjaNeural")

    # 1. Synthesize each spoken scene line and measure exact duration
    scene_wavs: List[str] = []
    scene_durations: List[float] = []

    async def _synth_all() -> List[Tuple[str, float]]:
        results: List[Tuple[str, float]] = []
        for idx, line in enumerate(lines):
            mp3_path = os.path.join(reel_dir, f"scene_{idx + 1:02d}.mp3")
            wav_path = os.path.join(reel_dir, f"scene_{idx + 1:02d}.wav")
            ok = await _synthesize_edge_tts(line, voice, mp3_path)
            if ok:
                dur = _to_wav_and_duration(mp3_path, wav_path, ffmpeg)
            elif _synthesize_windows_sapi(line, wav_path):
                dur = _to_wav_and_duration(wav_path, wav_path + ".norm.wav", ffmpeg)
                os.replace(wav_path + ".norm.wav", wav_path)
            else:
                dur = max(3.2, min(5.5, len(line.split()) * 0.42))
                _generate_silence_wav(wav_path, duration=dur)
            # Ensure hook fits cleanly and each card stays readable
            if idx == 0 and dur < 2.2:
                padded = os.path.join(reel_dir, f"scene_{idx + 1:02d}_pad.wav")
                dur = _pad_wav(wav_path, padded, 2.5, ffmpeg)
                os.replace(padded, wav_path)
            else:
                # Add a brief 0.35s breath pause between scenes
                padded = os.path.join(reel_dir, f"scene_{idx + 1:02d}_pad.wav")
                dur = _pad_wav(wav_path, padded, dur + 0.35, ffmpeg)
                os.replace(padded, wav_path)
            results.append((wav_path, dur))
        return results

    synth_results = asyncio.run(_synth_all())
    for wav_p, d in synth_results:
        scene_wavs.append(wav_p)
        scene_durations.append(d)

    # Guarantee total reel length is within 15-45s
    total_dur = sum(scene_durations)
    if total_dur < 16.0 and scene_wavs:
        extra = 16.2 - total_dur
        last_wav = scene_wavs[-1]
        padded_last = last_wav + ".ext.wav"
        new_last_dur = _pad_wav(last_wav, padded_last, scene_durations[-1] + extra, ffmpeg)
        os.replace(padded_last, last_wav)
        scene_durations[-1] = new_last_dur
        total_dur = sum(scene_durations)

    # 2. Render 720x1280 scene frames using Chromium
    frame_paths: List[str] = []
    exe_path = find_browser_executable()
    with sync_playwright() as p:
        launch_kwargs: Dict = {"headless": True}
        if exe_path:
            launch_kwargs["executable_path"] = exe_path
        elif os.name != "nt":
            launch_kwargs["args"] = ["--no-sandbox", "--disable-dev-shm-usage"]
        browser = p.chromium.launch(**launch_kwargs)
        try:
            page = browser.new_page(viewport={"width": 720, "height": 1280}, device_scale_factor=1)
            for idx, line in enumerate(lines):
                frame_html = _build_reel_frame_html(
                    analysis,
                    scene_idx=idx,
                    total_scenes=len(lines),
                    caption_text=line,
                )
                page.set_content(frame_html, wait_until="load")
                frame_png = os.path.join(reel_dir, f"frame_{idx + 1:02d}.png")
                page.screenshot(path=frame_png, type="png")
                frame_paths.append(frame_png)
            page.close()
        finally:
            browser.close()

    # 3. Concatenate WAV voiceover tracks
    concat_audio_list = os.path.join(reel_dir, "audio_list.txt")
    with open(concat_audio_list, "w", encoding="utf-8") as f:
        for wp in scene_wavs:
            safe_p = wp.replace("\\", "/")
            f.write(f"file '{safe_p}'\n")

    full_audio_wav = os.path.join(reel_dir, "voiceover.wav")
    subprocess.run(
        [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", concat_audio_list, "-c", "copy", full_audio_wav],
        capture_output=True,
        check=True,
        timeout=30,
    )

    # 4. Build video from exact-timed scene PNGs + voiceover WAV
    concat_video_list = os.path.join(reel_dir, "video_list.txt")
    with open(concat_video_list, "w", encoding="utf-8") as f:
        for fp, dur in zip(frame_paths, scene_durations):
            safe_fp = fp.replace("\\", "/")
            f.write(f"file '{safe_fp}'\n")
            f.write(f"duration {dur:.3f}\n")
        # FFmpeg concat demuxer requires repeating the final file at the end
        last_fp = frame_paths[-1].replace("\\", "/")
        f.write(f"file '{last_fp}'\n")

    reel_mp4 = os.path.join(reel_dir, "reel.mp4")
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            concat_video_list,
            "-i",
            full_audio_wav,
            "-pix_fmt",
            "yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "28",
            "-r",
            "24",
            "-c:a",
            "aac",
            "-b:a",
            "96k",
            "-movflags",
            "+faststart",
            "-shortest",
            reel_mp4,
        ],
        capture_output=True,
        check=True,
        timeout=90,
    )

    # 5. Export SRT captions & accessible alt transcript
    srt_path = os.path.join(reel_dir, "captions.srt")
    cursor = 0.0
    srt_blocks: List[str] = []
    for idx, (line, dur) in enumerate(zip(lines, scene_durations), start=1):
        start_s = _format_srt_time(cursor)
        end_s = _format_srt_time(cursor + dur)
        srt_blocks.append(f"{idx}\n{start_s} --> {end_s}\n{line}\n")
        cursor += dur
    with open(srt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(srt_blocks))

    reel_alt_path = os.path.join(reel_dir, "alt_text.txt")
    with open(reel_alt_path, "w", encoding="utf-8") as f:
        f.write(
            f"SatarkAI (EnfoldAI) 9:16 Scam Awareness Reel ({round(total_dur, 1)}s, {analysis.language_name}). "
            f"Scam: {analysis.scam_type}. Transcript: {' '.join(lines)}"
        )

    # Clean up intermediate wav/mp3 files to keep output folders super clean & small
    for fname in os.listdir(reel_dir):
        if fname.startswith("scene_") or fname in {"audio_list.txt", "video_list.txt", "voiceover.wav"}:
            try:
                os.remove(os.path.join(reel_dir, fname))
            except OSError:
                pass
        if fname.startswith("frame_") and fname.endswith(".png"):
            try:
                os.remove(os.path.join(reel_dir, fname))
            except OSError:
                pass

    return {
        "reel_mp4": reel_mp4,
        "captions_srt": srt_path,
        "reel_alt_txt": reel_alt_path,
        "duration_seconds": round(total_dur, 1),
        "size_kb": round(os.path.getsize(reel_mp4) / 1024.0, 1),
    }
