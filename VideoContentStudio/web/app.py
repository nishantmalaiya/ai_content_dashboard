from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path

_BASE = str(Path(__file__).resolve().parent.parent)
if _BASE not in sys.path:
    sys.path.insert(0, _BASE)

from flask import Flask, render_template, request, jsonify, send_from_directory

from src.core.translator import ContentTranslator, LANGUAGE_MAP
from src.core.video_processor import VideoProcessor
from src.core.humanizer import ContentHumanizer
from src.utils.drive_downloader import (
    is_google_drive_url,
    download_from_drive,
    fetch_sheet_urls,
    fetch_sheet_with_status,
    update_sheet_statuses,
    update_row_columns,
)

app = Flask(__name__)
app.secret_key = uuid.uuid4().hex
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024

UPLOAD_DIR = Path(_BASE) / "data" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@app.errorhandler(400)
def bad_request(e):
    return jsonify({"error": "Bad request"}), 400


@app.errorhandler(413)
def too_large(e):
    return jsonify({"error": "File too large (max 500MB)"}), 413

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


@app.route("/video", methods=["POST"])
def upload_video():
    if "video" not in request.files:
        return jsonify({"error": "No video file provided"}), 400

    file = request.files["video"]
    if not file.filename:
        return jsonify({"error": "Empty filename"}), 400

    ext = Path(file.filename).suffix.lower()
    supported = VideoProcessor.SUPPORTED_EXTENSIONS
    if ext not in supported:
        return jsonify({"error": f"Unsupported format {ext}. Supported: {', '.join(supported)}"}), 400

    save_name = f"{uuid.uuid4().hex}{ext}"
    save_path = UPLOAD_DIR / save_name
    file.save(str(save_path))

    try:
        result = _process_video_file(save_path, file.filename)
        result["filename"] = file.filename
        return jsonify(result)

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    finally:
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


def _process_video_file(video_path: Path, original_filename: str) -> dict:
    original_stem = Path(original_filename).stem
    proc = VideoProcessor()
    meta = proc.extract_metadata(video_path)
    has_audio = proc.has_audio(video_path)
    file_size_mb = round(video_path.stat().st_size / (1024 * 1024), 2)
    dur_str = ""
    if meta.duration:
        total_sec = int(meta.duration.total_seconds())
        h, rem = divmod(total_sec, 3600)
        m, s = divmod(rem, 60)
        dur_str = f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

    transcription = ""
    if has_audio:
        transcription = proc.transcribe(video_path)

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
        sents = [s.strip() for s in body.split(".") if s.strip()]
        patterns["content_writer"] = ContentWriterTemplate().render({
            "business_id": title_clean,
            "tagline_1": sents[0] + "." if sents else body[:200],
            "tagline_2": sents[1] + "." if len(sents) > 1 else "",
            "section1_heading": "Key Highlights",
            "section1_body": ". ".join(sents[2:5]) + "." if len(sents) >= 5 else body[400:800] if len(body) > 400 else body,
            "section2_heading": "Features & Benefits",
            "section2_body": ". ".join(sents[5:8]) + "." if len(sents) >= 8 else body[800:1200] if len(body) > 800 else body,
            "section3_heading": "Services",
            "section3_body": ". ".join(sents[8:11]) + "." if len(sents) >= 11 else body[1200:1600] if len(body) > 1200 else body,
            "section4_heading": "Additional Info",
            "section4_body": sents[-1] + "." if sents else "",
            "footer": "",
        })
    except Exception:
        patterns["content_writer"] = body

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

    return {
        "title": original_stem,
        "duration": dur_str,
        "file_size": f"{file_size_mb} MB",
        "has_audio": has_audio,
        "transcription": transcription if transcription and not transcription.startswith("[") else "",
        "patterns": patterns,
        "generated_text": first_pattern,
    }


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
            except Exception:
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
    status_updates = []
    column_updates = []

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

            if row_index:
                status_updates.append({
                    "row_index": row_index,
                    "status": "Completed",
                })
                column_updates.append({
                    "row_index": row_index,
                    "columns": row_columns,
                })

        except Exception as e:
            err_entry = {"url": video_url, "error": str(e)}
            errors.append(err_entry)
            if row_index:
                status_updates.append({
                    "row_index": row_index,
                    "status": "Failed",
                })
                column_updates.append({
                    "row_index": row_index,
                    "columns": {
                        "Translation Status": "Failed",
                        "Humanize With Ai Status": "Failed",
                    },
                })
        finally:
            if save_path and save_path.exists():
                try:
                    save_path.unlink(missing_ok=True)
                except Exception:
                    pass

    if column_updates:
        try:
            update_row_columns(sheet_url, column_updates)
        except Exception as e:
            app.logger.warning(f"Failed to update sheet columns: {e}")

    if status_updates:
        try:
            update_sheet_statuses(sheet_url, status_updates)
        except Exception as e:
            app.logger.warning(f"Failed to update sheet statuses: {e}")

    return jsonify({
        "total": len(video_urls),
        "processed": len(results),
        "failed": len(errors),
        "results": results,
        "errors": errors,
        "status_updated": len(status_updates),
        "columns_updated": len(column_updates),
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

    t = ContentTranslator(source_lang=source_lang)
    results = {}
    for lang in target_langs:
        try:
            results[lang] = t.translate_text(source_text, lang)
        except Exception as e:
            results[lang] = f"Error: {e}"

    return jsonify({"results": results})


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

        from moviepy import VideoFileClip
        with VideoFileClip(str(save_path)) as clip:
            dur = clip.duration or 0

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
    model = data.get("model", "llama3:latest")

    try:
        humanizer = ContentHumanizer(model=model)
        result = humanizer.humanize(text)
        return jsonify({"result": result})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/languages", methods=["GET"])
def api_languages():
    return jsonify(LANGUAGES)


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
