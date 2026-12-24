from __future__ import annotations

import json
import logging
import os
import sys
import uuid
from pathlib import Path

_BASE = str(Path(__file__).resolve().parent.parent)
if _BASE not in sys.path:
    sys.path.insert(0, _BASE)

from dotenv import load_dotenv
load_dotenv(dotenv_path=str(Path(_BASE) / ".env"), verbose=True)

from concurrent.futures import ThreadPoolExecutor
import queue
import threading
import time
from datetime import datetime, timedelta

from flask import Flask, render_template, request, jsonify, send_from_directory, Response, stream_with_context

from src.core.translator import ContentTranslator, LANGUAGE_MAP
from src.core.video_processor import VideoProcessor
from src.core.humanizer import ContentHumanizer
from src.core.database import Database
from src.core.media_pipeline import MediaPipeline
from src.utils.drive_downloader import (
    is_google_drive_url,
    download_from_drive,
    fetch_sheet_urls,
    fetch_sheet_with_status,
    update_sheet_statuses,
    update_row_columns,
)

app = Flask(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
app.secret_key = uuid.uuid4().hex
_LIVE_STATS = {"active_requests": 0, "video_jobs": 0, "translate_jobs": 0}
app.config["MAX_CONTENT_LENGTH"] = 5000 * 1024 * 1024

UPLOAD_DIR = Path(_BASE) / "data" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@app.errorhandler(400)
def bad_request(e):
    return jsonify({"error": "Bad request"}), 400


@app.errorhandler(413)
def too_large(e):
    return jsonify({"error": "File too large (max 5000MB)"}), 413

LANGUAGES = dict(sorted({
    **LANGUAGE_MAP,
    "bn": "Bengali", "te": "Telugu", "mr": "Marathi", "ta": "Tamil",
    "gu": "Gujarati", "ml": "Malayalam", "kn": "Kannada", "or": "Odia",
    "pa": "Punjabi", "as": "Assamese", "mai": "Maithili", "sa": "Sanskrit",
    "sd": "Sindhi", "gom": "Konkani", "doi": "Dogri", "bho": "Bhojpuri",
    "mni-Mtei": "Manipuri (Meiteilon)", "ks": "Kashmiri", "ne": "Nepali",
    "ur": "Urdu", "hi": "Hindi",
}.items(), key=lambda x: x[1]))
CONTENT_TYPES = ["seo", "social", "script", "subtitle", "content_writer"]


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        source_text = request.form.get("source_text", "")
        source_lang = request.form.get("source_lang", "auto")
        target_langs = request.form.getlist("target_langs")

        if not source_text.strip():
            return render_template("index.html", languages=LANGUAGES, error="Please enter text to translate.")

        if not target_langs:
            return render_template("index.html", languages=LANGUAGES, error="Please select at least one target language.")

        t = ContentTranslator(source_lang=source_lang if source_lang != "auto" else "auto")
        results = []
        for lang in target_langs:
            try:
                translated = t.translate_text(source_text, lang)
                results.append({"code": lang, "name": LANGUAGES.get(lang, lang), "text": translated})
            except Exception as e:
                results.append({"code": lang, "name": LANGUAGES.get(lang, lang), "text": f"Error: {e}"})

        return render_template("index.html", languages=LANGUAGES, source_text=source_text, source_lang=source_lang, results=results)

    return render_template("index.html", languages=LANGUAGES)


@app.after_request
def add_header(response):
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, post-check=0, pre-check=0, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '-1'
    return response


@app.route("/video", methods=["POST"])
def upload_video():
    if "video" not in request.files:
        return jsonify({"error": "No video file provided"}), 400

    file = request.files["video"]
    if not file.filename:
        return jsonify({"error": "Empty filename"}), 400

    source_lang = request.form.get("source_lang", "auto")
    target_langs = request.form.getlist("target_langs")
    diarize = str(request.form.get("diarize", "false")).lower() in {"true", "1", "yes", "on"}

    ext = Path(file.filename).suffix.lower()
    supported = VideoProcessor.SUPPORTED_EXTENSIONS
    if ext not in supported:
        return jsonify({"error": f"Unsupported format {ext}. Supported: {', '.join(supported)}"}), 400

    save_name = f"{uuid.uuid4().hex}{ext}"
    save_path = UPLOAD_DIR / save_name
    file.save(str(save_path))
    t_req = time.time()
    _LIVE_STATS["active_requests"] += 1
    _LIVE_STATS["video_jobs"] += 1
    app.logger.info("[/video] Received %s (source_lang=%s, target_langs=%s)", file.filename, source_lang, target_langs)

    try:
        result = _process_video_file(save_path, file.filename, source_lang=source_lang, target_langs=target_langs, diarize=diarize)
        result["filename"] = file.filename
        app.logger.info("[/video] Completed %s in %.2fs", file.filename, time.time() - t_req)
        return jsonify(result)

    except Exception as e:
        app.logger.exception("[/video] Failed %s after %.2fs: %s", file.filename, time.time() - t_req, e)
        return jsonify({"error": str(e)}), 500

    finally:
        _LIVE_STATS["active_requests"] = max(0, _LIVE_STATS["active_requests"] - 1)
        try:
            save_path.unlink(missing_ok=True)
        except Exception:
            pass


@app.route("/process-url", methods=["POST"])
def process_url():
    try:
        data = request.get_json(silent=True) or {}
    except Exception:
        data = {}
    if not data or not data.get("url", "").strip():
        return jsonify({"error": "No URL provided"}), 400

    url = data["url"].strip()
    if not is_google_drive_url(url):
        return jsonify({"error": "Only Google Drive URLs are supported currently"}), 400

    save_path = None
    try:
        save_path = download_from_drive(url, UPLOAD_DIR)
        result = _process_video_file(save_path, save_path.name)
        result["source_url"] = url
        return jsonify(result)

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    finally:
        if save_path and save_path.exists():
            try:
                save_path.unlink(missing_ok=True)
            except Exception:
                pass


def _translate_languages_parallel(translator: ContentTranslator, text: str, target_langs: list[str]) -> dict[str, str]:
    """Translate text into multiple target languages concurrently."""
    if not target_langs:
        return {}

    def _one(lang_code: str) -> tuple[str, str]:
        try:
            return lang_code, translator.translate_text(text, lang_code)
        except Exception as e:
            return lang_code, f"Error: {e}"

    if len(target_langs) == 1:
        k, v = _one(target_langs[0])
        return {k: v}

    with ThreadPoolExecutor(max_workers=min(8, len(target_langs))) as pool:
        return dict(pool.map(_one, target_langs))


def _process_video_file(video_path: Path, original_filename: str, source_lang: str = "auto", target_langs: list[str] | None = None, diarize: bool = False) -> dict:
    original_stem = Path(original_filename).stem
    proc = VideoProcessor()
    t0 = time.time()
    meta, has_audio = proc.probe_media(video_path)
    file_size_mb = round(video_path.stat().st_size / (1024 * 1024), 2)
    dur_str = ""
    if meta.duration:
        total_sec = int(meta.duration.total_seconds())
        h, rem = divmod(total_sec, 3600)
        m, s = divmod(rem, 60)
        dur_str = f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
    app.logger.info("[_process_video_file] Probed %s: size=%.2fMB, duration=%s, has_audio=%s (%.2fs)", original_filename, file_size_mb, dur_str or "unknown", has_audio, time.time() - t0)

    transcription = ""
    if has_audio:
        t1 = time.time()
        if diarize:
            import tempfile
            tmp_wav = Path(tempfile.mktemp(suffix=".wav"))
            try:
                proc.extract_audio_16k_wav(video_path, tmp_wav)
                from src.core.speech_recognizer import LANG_LOCALE_MAP
                from src.core.speaker_diarizer import transcribe_speaker_turns
                loc = LANG_LOCALE_MAP.get(source_lang.lower(), "en-IN") if source_lang != "auto" else "en-IN"
                turns = transcribe_speaker_turns(tmp_wav, locale=loc)
                if turns:
                    transcription = "\n\n".join(
                        f"[{t['speaker']} ({t['start_s']}s-{t['end_s']}s)]: {t['text']}"
                        for t in turns
                    )
            finally:
                tmp_wav.unlink(missing_ok=True)
        if not transcription:
            transcription = proc.transcribe(video_path, language=source_lang)
        app.logger.info("[_process_video_file] Transcribed %s: %d chars in %.2fs", original_filename, len(transcription or ""), time.time() - t1)

    translations = {}
    if target_langs and transcription and not transcription.startswith("[") and len(transcription) > 5:
        t2 = time.time()
        try:
            translator = ContentTranslator(source_lang=source_lang)
            translations = _translate_languages_parallel(translator, transcription, target_langs)
            app.logger.info("[_process_video_file] Translated %d languages in %.2fs", len(translations), time.time() - t2)
        except Exception as e:
            app.logger.warning("[_process_video_file] Translation failed: %s", e)

    body = transcription if (transcription and not transcription.startswith("[") and len(transcription) > 10) else f"This video covers {original_stem.replace('-', ' ').replace('_', ' ')}."

    patterns: dict[str, str] = {}
    title_clean = original_stem.replace("-", " ").replace("_", " ").title()

    try:
        from src.templates.educational import EducationalScript
        patterns["educational"] = EducationalScript().render({
            "title": title_clean,
            "duration": dur_str,
            "difficulty": "All Levels",
            "hook": body.split(".")[0] + "." if "." in body else body[:100],
            "prerequisites": ["Basic understanding of the topic", "An open mind"],
            "step1_title": "Overview",
            "step1_body": body[:500] if len(body) > 500 else body,
            "step1_key": "Get familiar with the core concepts",
            "step2_title": "Deep Dive",
            "step2_body": body[500:1200] if len(body) > 1200 else body,
            "step2_key": "Understand the key details",
            "step3_title": "Summary",
            "step3_body": "Review what we covered.",
            "step3_key": "Reinforce your learning",
            "summary": body[:300] + ("..." if len(body) > 300 else ""),
            "cta": "Subscribe for more content!",
        })
    except Exception:
        patterns["educational"] = body

    try:
        from src.templates.documentary import DocumentaryScript
        sentences = [s.strip() for s in body.split(".") if s.strip()]
        patterns["documentary"] = DocumentaryScript().render({
            "title": title_clean,
            "subject": title_clean,
            "duration": dur_str,
            "narrator": "Narrator",
            "opening_scene": sentences[0] if sentences else "",
            "opening_narration": sentences[1] if len(sentences) > 1 else body[:200],
            "chapter1_intro": sentences[2] if len(sentences) > 2 else body[:300],
            "chapter1_events": [s for s in sentences[3:6]] if len(sentences) > 3 else [],
            "chapter1_expert": sentences[4] if len(sentences) > 4 else "",
            "chapter2_intro": sentences[5] if len(sentences) > 5 else "",
            "chapter2_evidence": ["Archival footage", "Expert interviews", "Data visualization"],
            "chapter3_intro": sentences[6] if len(sentences) > 6 else "",
            "statistics": ["Key data point 1", "Key data point 2", "Key data point 3"],
            "conclusion": sentences[-1] if sentences else "",
            "final_narration": "Thank you for watching.",
            "credits": "Sources referenced in this documentary.",
        })
    except Exception:
        patterns["documentary"] = body

    try:
        from src.templates.storytelling import StorytellingScript
        patterns["storytelling"] = StorytellingScript().render({
            "title": title_clean,
            "duration": dur_str,
            "tone": "Engaging",
            "hook": sentences[0] if sentences else body[:150],
            "act1_end": "1:30",
            "context": sentences[1] if len(sentences) > 1 else "",
            "character_intro": "Our subject",
            "act2_start": "1:30",
            "act2_end": "6:00",
            "rising_action": sentences[2] if len(sentences) > 2 else "",
            "challenge": sentences[3] if len(sentences) > 3 else "",
            "climax": sentences[4] if len(sentences) > 4 else "",
            "act3_start": "6:00",
            "act3_end": "7:30",
            "turning_point": sentences[5] if len(sentences) > 5 else "",
            "lessons": ["Key takeaway 1", "Key takeaway 2"],
            "resolution": sentences[-2] if len(sentences) > 1 else "",
            "final_message": sentences[-1] if sentences else "",
            "cta": "Share your thoughts below!",
        })
    except Exception:
        patterns["storytelling"] = body

    try:
        from src.templates.news import NewsScript
        patterns["news"] = NewsScript().render({
            "title": title_clean,
            "date": "Today",
            "reporter": "VideoContentStudio",
            "category": "General",
            "duration": dur_str,
            "headline": title_clean,
            "lead": sentences[0] if sentences else body[:200],
            "key_details": [s for s in sentences[1:4]] if len(sentences) > 1 else [],
            "background": sentences[4] if len(sentences) > 4 else "",
            "quote": sentences[5] if len(sentences) > 5 else body[:200],
            "quote_source": "Source",
            "impact": sentences[6] if len(sentences) > 6 else "",
            "whats_next": "Stay tuned for updates.",
            "closing_statement": "Reporting for VideoContentStudio.",
            "more_info": "Visit our website.",
        })
    except Exception:
        patterns["news"] = body

    try:
        from src.templates.content_writer import ContentWriterTemplate
        cw_gen = ContentWriterTemplate()
        cw_variations = cw_gen.generate_5_writers(title_clean, body)
        patterns.update(cw_variations)
    except Exception as e:
        patterns["content_writer"] = body
        for i in range(1, 6):
            patterns[f"content_writer_{i}"] = f"Writer {i}:\n{body}"

    try:
        from src.templates.descriptive import DescriptiveArticle
        sents = [s.strip() for s in body.split(".") if s.strip()]
        intro = ". ".join(sents[:3]) + "." if len(sents) >= 3 else body[:300]
        sec1 = ". ".join(sents[3:6]) + "." if len(sents) >= 6 else body[300:600] if len(body) > 300 else body
        sec2 = ". ".join(sents[6:9]) + "." if len(sents) >= 9 else body[600:900] if len(body) > 600 else body
        sec3 = ". ".join(sents[9:12]) + "." if len(sents) >= 12 else body[900:1200] if len(body) > 900 else body
        closing = sents[-1] + "." if sents else ""
        patterns["descriptive"] = DescriptiveArticle().render({
            "title": title_clean,
            "intro_paragraph": intro,
            "section1_heading": "Key Highlights",
            "section1_body": sec1,
            "section2_heading": "Features & Benefits",
            "section2_body": sec2,
            "section3_heading": "Additional Information",
            "section3_body": sec3,
            "closing_paragraph": closing,
            "contact_info": "For more details, visit our website or contact us.",
        })
    except Exception:
        patterns["descriptive"] = body

    first_pattern = next(iter(patterns.values()), body)

    clean_transcript = (
        transcription
        if transcription
        and not transcription.startswith("[Speech transcription")
        and not transcription.startswith("[Transcription failed")
        else ""
    )
    speaker_analysis: dict = {}
    if clean_transcript:
        try:
            from src.core.speaker_detector import analyze_speakers, merge_speaker_analysis
            from src.core.voice_splitter import split_voices_by_audio, locale_for_language
            from src.core.language_detector import LanguageDetector
            speaker_analysis = analyze_speakers(clean_transcript)
            try:
                lang_code = LanguageDetector().detect_from_text(clean_transcript).get("language_code")
                t_vs = time.time()
                voice_split = split_voices_by_audio(
                    media_path=video_path,
                    locale=locale_for_language(lang_code),
                )
                app.logger.info("[_process_video_file] Voice split %s in %.2fs", original_filename, time.time() - t_vs)
                speaker_analysis = merge_speaker_analysis(speaker_analysis, voice_split)
            except Exception as vs_err:
                app.logger.warning("[_process_video_file] Voice split failed: %s", vs_err)
        except Exception as e:
            app.logger.warning("[_process_video_file] Speaker check failed: %s", e)
    structured_aspects = {}
    if clean_transcript:
        try:
            from src.core.aspect_divider import divide_transcription_into_aspects, format_aspects_markdown
            structured_aspects = divide_transcription_into_aspects(clean_transcript)
            patterns["interview_aspects"] = format_aspects_markdown(structured_aspects)
        except Exception as e:
            app.logger.warning("[_process_video_file] Aspect division failed: %s", e)

    return {
        "title": original_stem,
        "duration": dur_str,
        "file_size": f"{file_size_mb} MB",
        "has_audio": has_audio,
        "transcription": clean_transcript,
        "speaker_analysis": speaker_analysis,
        "structured_aspects": structured_aspects,
        "translations": translations,
        "patterns": patterns,
        "generated_text": first_pattern,
    }


def _process_sheet_stream(sheet_url: str, target_langs: list[str], use_status_update: bool = True):
    """Generator that yields SSE events while processing a sheet."""
    try:
        if use_status_update:
            try:
                video_entries = fetch_sheet_with_status(sheet_url)
                video_urls = [e["url"] for e in video_entries]
                row_map = {e["url"]: e["row_index"] for e in video_entries}
            except Exception as e:
                import traceback
                app.logger.error(f"Failed to fetch sheet with status: {e}\n{traceback.format_exc()}")
                video_urls = fetch_sheet_urls(sheet_url)
                row_map = {}
        else:
            video_urls = fetch_sheet_urls(sheet_url)
            row_map = {}
    except Exception as e:
        yield f"data: {json.dumps({'step': 'error', 'status': 'failed', 'error': f'Failed to read sheet: {e}'})}\n\n"
        return

    if not video_urls:
        yield f"data: {json.dumps({'step': 'error', 'status': 'failed', 'error': 'No video URLs found in sheet'})}\n\n"
        return

    total = len(video_urls)
    yield f"data: {json.dumps({'step': 'init', 'status': 'processing', 'total': total, 'progress': 0})}\n\n"

    translator = ContentTranslator()
    humanizer = ContentHumanizer()
    results = []
    errors = []

    for idx, video_url in enumerate(video_urls):
        save_path = None
        row_index = row_map.get(video_url)
        row_columns = {}
        video_num = idx + 1
        base_progress = int((idx / total) * 80)

        yield f"data: {json.dumps({'step': 'download', 'status': 'processing', 'video': video_num, 'total': total, 'progress': base_progress, 'url': video_url})}\n\n"

        try:
            save_path = download_from_drive(video_url, UPLOAD_DIR)

            yield f"data: {json.dumps({'step': 'transcription', 'status': 'processing', 'video': video_num, 'total': total, 'progress': base_progress + 10, 'url': video_url})}\n\n"

            result = _process_video_file(save_path, save_path.name)
            result["source_url"] = video_url
            results.append(result)

            native_text = result.get("transcription", "") or result.get("generated_text", "")

            if row_index:
                row_columns["Native Transcription"] = native_text[:50000]
                row_columns["Transcript Languages"] = ", ".join(target_langs) if target_langs else "en"
                row_columns["Translation Status"] = "Pending"

            yield f"data: {json.dumps({'step': 'translation', 'status': 'processing', 'video': video_num, 'total': total, 'progress': base_progress + 30, 'url': video_url})}\n\n"

            translation_data = {}
            if target_langs and native_text:
                for lang in target_langs:
                    try:
                        translated = translator.translate_text(native_text, lang)
                        translation_data[lang] = translated
                    except Exception:
                        translation_data[lang] = ""
                if row_index:
                    row_columns["Translation Status"] = "Completed"
                    row_columns["Translation Data"] = json.dumps(translation_data, ensure_ascii=False)[:50000]
            elif row_index:
                row_columns["Translation Status"] = "N/A"

            yield f"data: {json.dumps({'step': 'humanization', 'status': 'processing', 'video': video_num, 'total': total, 'progress': base_progress + 50, 'url': video_url})}\n\n"

            if native_text:
                try:
                    humanized = humanizer.humanize(native_text[:3000])
                    if row_index:
                        row_columns["Humanize With Ai Status"] = "Completed"
                        row_columns["Humanize With Ai Data"] = humanized[:50000]
                except Exception:
                    if row_index:
                        row_columns["Humanize With Ai Status"] = "Failed"
                        row_columns["Humanize With Ai Data"] = ""
            elif row_index:
                row_columns["Humanize With Ai Status"] = "N/A"

            if row_index and row_columns:
                try:
                    update_row_columns(sheet_url, [{"row_index": row_index, "columns": row_columns}])
                except Exception as e:
                    app.logger.warning(f"Failed to update columns for row {row_index}: {e}")
                try:
                    update_sheet_statuses(sheet_url, [{"row_index": row_index, "status": "Completed"}])
                except Exception as e:
                    app.logger.warning(f"Failed to update status for row {row_index}: {e}")

            yield f"data: {json.dumps({'step': 'export', 'status': 'completed', 'video': video_num, 'total': total, 'progress': base_progress + 80, 'url': video_url})}\n\n"

        except Exception as e:
            err_entry = {"url": video_url, "error": str(e)}
            errors.append(err_entry)
            if row_index:
                try:
                    update_row_columns(sheet_url, [{"row_index": row_index, "columns": {"Translation Status": "Failed", "Humanize With Ai Status": "Failed"}}])
                except Exception as e2:
                    app.logger.warning(f"Failed to update columns for row {row_index}: {e2}")
                try:
                    update_sheet_statuses(sheet_url, [{"row_index": row_index, "status": "Failed"}])
                except Exception as e2:
                    app.logger.warning(f"Failed to update status for row {row_index}: {e2}")

            yield f"data: {json.dumps({'step': 'error', 'status': 'failed', 'video': video_num, 'total': total, 'progress': base_progress + 80, 'error': str(e), 'url': video_url})}\n\n"
        finally:
            if save_path and save_path.exists():
                try:
                    save_path.unlink(missing_ok=True)
                except Exception:
                    pass

    yield f"data: {json.dumps({'step': 'complete', 'status': 'done', 'total': total, 'processed': len(results), 'failed': len(errors), 'progress': 100, 'results': results, 'errors': errors})}\n\n"


@app.route("/process-sheet-stream", methods=["POST"])
def process_sheet_stream():
    try:
        data = request.get_json(silent=True) or {}
    except Exception:
        data = {}
    if not data or not data.get("url", "").strip():
        return jsonify({"error": "No URL provided"}), 400

    sheet_url = data["url"].strip()
    target_langs = data.get("target_langs", [])
    use_status_update = data.get("update_status", True)

    def generate():
        for event in _process_sheet_stream(sheet_url, target_langs, use_status_update):
            yield event

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.route("/process-sheet", methods=["POST"])
def process_sheet():
    try:
        data = request.get_json(silent=True) or {}
    except Exception:
        data = {}
    if not data or not data.get("url", "").strip():
        return jsonify({"error": "No URL provided"}), 400

    sheet_url = data["url"].strip()
    target_langs = data.get("target_langs", [])
    use_status_update = data.get("update_status", True)

    try:
        if use_status_update:
            try:
                video_entries = fetch_sheet_with_status(sheet_url)
                video_urls = [e["url"] for e in video_entries]
                row_map = {e["url"]: e["row_index"] for e in video_entries}
            except Exception as e:
                import traceback
                app.logger.error(f"Failed to fetch sheet with status: {e}\n{traceback.format_exc()}")
                video_urls = fetch_sheet_urls(sheet_url)
                row_map = {}
        else:
            video_urls = fetch_sheet_urls(sheet_url)
            row_map = {}
    except Exception as e:
        return jsonify({"error": f"Failed to read sheet: {e}"}), 400

    if not video_urls:
        return jsonify({"error": "No video URLs found in sheet"}), 400

    results = []
    errors = []

    translator = ContentTranslator()
    humanizer = ContentHumanizer()

    for video_url in video_urls:
        save_path = None
        row_index = row_map.get(video_url)
        row_columns = {}
        try:
            save_path = download_from_drive(video_url, UPLOAD_DIR)
            result = _process_video_file(save_path, save_path.name)
            result["source_url"] = video_url
            results.append(result)

            native_text = result.get("transcription", "") or result.get("generated_text", "")

            if row_index:
                row_columns["Native Transcription"] = native_text[:50000]
                row_columns["Transcript Languages"] = ", ".join(target_langs) if target_langs else "en"
                row_columns["Translation Status"] = "Pending"

            translation_data = {}
            if target_langs and native_text:
                for lang in target_langs:
                    try:
                        translated = translator.translate_text(native_text, lang)
                        translation_data[lang] = translated
                    except Exception:
                        translation_data[lang] = ""
                if row_index:
                    row_columns["Translation Status"] = "Completed"
                    row_columns["Translation Data"] = json.dumps(translation_data, ensure_ascii=False)[:50000]
            elif row_index:
                row_columns["Translation Status"] = "N/A"

            if native_text:
                try:
                    humanized = humanizer.humanize(native_text[:3000])
                    if row_index:
                        row_columns["Humanize With Ai Status"] = "Completed"
                        row_columns["Humanize With Ai Data"] = humanized[:50000]
                except Exception:
                    if row_index:
                        row_columns["Humanize With Ai Status"] = "Failed"
                        row_columns["Humanize With Ai Data"] = ""
            elif row_index:
                row_columns["Humanize With Ai Status"] = "N/A"

            if row_index and row_columns:
                try:
                    update_row_columns(sheet_url, [{"row_index": row_index, "columns": row_columns}])
                except Exception as e:
                    app.logger.warning(f"Failed to update columns for row {row_index}: {e}")
                try:
                    update_sheet_statuses(sheet_url, [{"row_index": row_index, "status": "Completed"}])
                except Exception as e:
                    app.logger.warning(f"Failed to update status for row {row_index}: {e}")

        except Exception as e:
            err_entry = {"url": video_url, "error": str(e)}
            errors.append(err_entry)
            if row_index:
                try:
                    update_row_columns(sheet_url, [{"row_index": row_index, "columns": {"Translation Status": "Failed", "Humanize With Ai Status": "Failed"}}])
                except Exception as e2:
                    app.logger.warning(f"Failed to update columns for row {row_index}: {e2}")
                try:
                    update_sheet_statuses(sheet_url, [{"row_index": row_index, "status": "Failed"}])
                except Exception as e2:
                    app.logger.warning(f"Failed to update status for row {row_index}: {e2}")
        finally:
            if save_path and save_path.exists():
                try:
                    save_path.unlink(missing_ok=True)
                except Exception:
                    pass

    return jsonify({
        "total": len(video_urls),
        "processed": len(results),
        "failed": len(errors),
        "results": results,
        "errors": errors,
    })


@app.route("/api/translate", methods=["POST"])
def api_translate():
    try:
        data = request.get_json(silent=True) or {}
    except Exception:
        data = {}
    if not data:
        return jsonify({"error": "No data provided"}), 400

    source_text = data.get("text", "")
    source_lang = data.get("source_lang", "auto")
    target_langs = data.get("target_langs", [])

    if not source_text.strip():
        return jsonify({"error": "No text provided"}), 400
    if not target_langs or not isinstance(target_langs, list):
        return jsonify({"error": "Please select at least one target language."}), 400

    include_humanized = bool(data.get("include_humanized", False))
    _LIVE_STATS["active_requests"] += 1
    _LIVE_STATS["translate_jobs"] += 1
    try:
        t = ContentTranslator(source_lang=source_lang)
        raw_results = _translate_languages_parallel(t, source_text, target_langs)
    finally:
        _LIVE_STATS["active_requests"] = max(0, _LIVE_STATS["active_requests"] - 1)

    from src.core.translation_validator import validate_translation
    humanizer = ContentHumanizer() if include_humanized else None

    details = {}
    for lang, text_out in raw_results.items():
        is_err = not text_out or str(text_out).startswith("Error:")
        validation = validate_translation(source_text, "" if is_err else text_out, lang)
        humanized_out = ""
        if include_humanized and not is_err and humanizer is not None:
            try:
                humanized_out = humanizer.humanize(text_out)
            except Exception:
                humanized_out = ""
        details[lang] = {
            "ok": not is_err,
            "language": LANGUAGES.get(lang, lang),
            "direct_translation": "" if is_err else text_out,
            "humanized_translation": humanized_out,
            "error": str(text_out) if is_err else "",
            "validation": validation,
        }

    return jsonify({"results": raw_results, "details": details})


@app.route("/api/extract-audio", methods=["POST"])
def api_extract_audio():
    if "video" not in request.files:
        return jsonify({"error": "No video file provided"}), 400

    file = request.files["video"]
    if not file.filename:
        return jsonify({"error": "Empty filename"}), 400

    original_stem = Path(file.filename).stem
    ext = Path(file.filename).suffix.lower()
    save_name = f"audio_{uuid.uuid4().hex}{ext}"
    save_path = UPLOAD_DIR / save_name
    file.save(str(save_path))

    audio_name = f"{original_stem}_audio.mp3"
    audio_path = UPLOAD_DIR / audio_name

    try:
        proc = VideoProcessor()
        result_path = proc.extract_audio(save_path, audio_path)
        audio_size = round(result_path.stat().st_size / (1024 * 1024), 2)

        meta, _ = proc.probe_media(save_path)
        dur = meta.duration.total_seconds() if meta.duration else 0

        h, rem = divmod(int(dur), 3600)
        m, s = divmod(rem, 60)
        dur_str = f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

        return jsonify({
            "success": True,
            "audio_file": audio_name,
            "duration": dur_str,
            "size_mb": audio_size,
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    finally:
        try:
            save_path.unlink(missing_ok=True)
        except Exception:
            pass


@app.route("/download/<filename>")
def download_file(filename: str):
    return send_from_directory(str(UPLOAD_DIR), filename, as_attachment=True)


@app.route("/favicon.ico")
def favicon():
    return "", 204


@app.route("/api/humanize", methods=["POST"])
def api_humanize():
    try:
        data = request.get_json(silent=True) or {}
    except Exception:
        data = {}
    if not data or not data.get("text", "").strip():
        return jsonify({"error": "No text provided"}), 400

    text = data["text"]
    model = data.get("model") or os.getenv("AI_MODEL", "qwen3.5:4b")
    target_langs = data.get("target_langs", [])

    try:
        humanizer = ContentHumanizer(model=model)
        result = humanizer.humanize(text)
        from src.templates.content_writer import ContentWriterTemplate
        writer_variations = ContentWriterTemplate().generate_5_writers("Humanized Copy", result)

        translations = {}
        writer_translations = {}

        if target_langs and isinstance(target_langs, list) and result:
            try:
                translator = ContentTranslator(source_lang="auto")

                def _translate_humanized_lang(code: str) -> tuple[str, str, dict[str, str]]:
                    try:
                        main_tr = translator.translate_text(result, code)
                        writer_items = [
                            (w_key, w_text)
                            for w_key, w_text in writer_variations.items()
                            if w_text and w_key.startswith("content_writer_")
                        ]
                        w_dict: dict[str, str] = {}
                        if writer_items:
                            def _tr_writer(item: tuple[str, str]) -> tuple[str, str]:
                                w_key, w_text = item
                                try:
                                    return w_key, translator.translate_text(w_text, code)
                                except Exception:
                                    return w_key, w_text

                            with ThreadPoolExecutor(max_workers=min(5, len(writer_items))) as wpool:
                                w_dict = dict(wpool.map(_tr_writer, writer_items))
                        return code, main_tr, w_dict
                    except Exception as te:
                        return code, f"Error: {te}", {}

                with ThreadPoolExecutor(max_workers=min(6, len(target_langs))) as pool:
                    for code, main_tr, w_dict in pool.map(_translate_humanized_lang, target_langs):
                        translations[code] = main_tr
                        if w_dict:
                            writer_translations[code] = w_dict
            except Exception:
                pass

        return jsonify({
            "result": result,
            "writer_variations": writer_variations,
            "translations": translations,
            "writer_translations": writer_translations,
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/languages", methods=["GET"])
def api_languages():
    return jsonify(LANGUAGES)


@app.route("/api/dashboard-stats", methods=["GET"])
def api_dashboard_stats():
    db = Database()
    with db._get_connection() as conn:
        rows = conn.execute(
            "SELECT id, status, source_language, target_language, execution_time_ms, created_at "
            "FROM translation_jobs ORDER BY created_at DESC LIMIT 100"
        ).fetchall()
    jobs = [dict(r) for r in rows]
    db_total = len(jobs)
    completed = sum(1 for j in jobs if j.get("status") == "completed")
    processing = sum(1 for j in jobs if j.get("status") == "processing") + _LIVE_STATS["active_requests"]
    failed = sum(1 for j in jobs if j.get("status") == "failed")
    total = db_total + _LIVE_STATS["video_jobs"] + _LIVE_STATS["translate_jobs"]
    completed_total = completed + _LIVE_STATS["video_jobs"] + _LIVE_STATS["translate_jobs"]
    times = [j["execution_time_ms"] for j in jobs if j.get("status") == "completed" and j.get("execution_time_ms")]
    avg_sec = round((sum(times) / len(times)) / 1000.0, 1) if times else 0.0
    success_rate = round((completed_total / total) * 100.0, 1) if total > 0 else 0.0
    return jsonify({
        "total_jobs": total,
        "completed_jobs": completed_total,
        "processing_jobs": processing,
        "failed_jobs": failed,
        "success_rate": success_rate,
        "avg_time_sec": avg_sec,
        "languages_count": len(LANGUAGES),
        "recent_jobs": jobs[:10],
    })


@app.route("/api/v1/media/translate", methods=["POST"])
def api_v1_media_translate():
    file = request.files.get("video") or request.files.get("file") or request.files.get("audio")
    if not file or not file.filename:
        return jsonify({"error": "No media file provided (field: 'video' or 'file')"}), 400

    target_language = request.form.get("target_language") or request.form.get("target_lang") or "English"
    voice_enabled_raw = request.form.get("voice_enabled", "false")
    voice_enabled = str(voice_enabled_raw).lower() in {"true", "1", "yes", "on"}

    ext = Path(file.filename).suffix.lower()
    if not VideoProcessor.is_supported(file.filename):
        return jsonify({"error": f"Unsupported media extension: {ext}"}), 400

    job_id = uuid.uuid4().hex
    save_name = f"{job_id}{ext}"
    save_path = UPLOAD_DIR / save_name
    file.save(str(save_path))

    db = Database()
    db.create_job(job_id=job_id, target_language=target_language, target_language_code=target_language[:2].lower())

    pipeline = MediaPipeline(db=db)

    def run_worker():
        pipeline.process_translation_job(
            job_id=job_id,
            media_path=save_path,
            target_language=target_language,
            voice_enabled=voice_enabled,
        )

    t = threading.Thread(target=run_worker, daemon=True)
    t.start()

    return jsonify({
        "job_id": job_id,
        "status": "processing",
    }), 202


@app.route("/api/v1/media/translate/<job_id>", methods=["GET"])
def api_v1_get_media_translate(job_id: str):
    db = Database()
    job = db.get_job(job_id)
    if not job:
        return jsonify({"error": f"Job not found: {job_id}"}), 404

    speaker_analysis = job.get("speaker_analysis")
    if not isinstance(speaker_analysis, dict) or not speaker_analysis:
        speaker_analysis = {}
        try:
            from src.core.speaker_detector import analyze_speakers
            speaker_analysis = analyze_speakers(job.get("transcript") or "")
        except Exception as e:
            app.logger.warning("[api_v1_get_media_translate] Speaker check failed: %s", e)

    return jsonify({
        "job_id": job["id"],
        "status": job["status"],
        "source_language": job.get("source_language"),
        "source_language_code": job.get("source_language_code"),
        "target_language": job.get("target_language"),
        "target_language_code": job.get("target_language_code"),
        "confidence": job.get("confidence"),
        "original_transcript": job.get("transcript"),
        "translated_transcript": job.get("translation"),
        "speaker_analysis": speaker_analysis,
        "translated_audio": job.get("audio_url"),
        "dubbed_video": job.get("video_url"),
        "stage_logs": job.get("stage_logs"),
        "error_log": job.get("error_log"),
        "execution_time_ms": job.get("execution_time_ms"),
        "created_at": job.get("created_at"),
        "updated_at": job.get("updated_at"),
    })


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)

