import sys
import time
from pathlib import Path
from datetime import datetime

import streamlit as st

_BASE = str(Path(__file__).resolve().parent)
if _BASE not in sys.path:
    sys.path.insert(0, _BASE)

from dotenv import load_dotenv
load_dotenv(dotenv_path=str(Path(_BASE) / ".env"))

from src.core.translator import ContentTranslator, LANGUAGE_MAP
from src.core.exporter import ContentExporter
from src.core.humanizer import ContentHumanizer, DEFAULT_MODEL
from src.core.content import ContentPiece
from src.templates import (
    ScriptTemplate, SocialMediaTemplate, SubtitleTemplate,
    SEOTemplate, ContentWriterTemplate,
)

st.set_page_config(
    page_title="VideoContentStudio",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded",
)

LANGUAGES = dict(sorted({
    **LANGUAGE_MAP,
    "bn": "Bengali", "te": "Telugu", "mr": "Marathi", "ta": "Tamil",
    "gu": "Gujarati", "ml": "Malayalam", "kn": "Kannada", "or": "Odia",
    "pa": "Punjabi", "as": "Assamese", "mai": "Maithili", "sa": "Sanskrit",
    "sd": "Sindhi", "gom": "Konkani", "doi": "Dogri", "bho": "Bhojpuri",
    "mni-Mtei": "Manipuri (Meiteilon)", "ks": "Kashmiri", "ne": "Nepali",
    "ur": "Urdu", "hi": "Hindi",
}.items(), key=lambda x: x[1]))

TEMPLATE_CLASSES = {
    "Script": ScriptTemplate,
    "Social Media": SocialMediaTemplate,
    "Subtitles": SubtitleTemplate,
    "SEO": SEOTemplate,
    "Content Writer": ContentWriterTemplate,
}

PAGE_DESCRIPTIONS = {
    "Dashboard": "Welcome to VideoContentStudio — generate, translate, and humanize video content.",
    "Pipeline": "Run the full content pipeline: generate a template, humanize it, translate it, and export it.",
    "Translate": "Translate text from one language to multiple target languages using Google Translate.",
    "Humanize": "Rewrite AI-generated content to sound more natural and human using local LLM (Ollama).",
    "Templates": "Preview and export different content template formats (Script, Social, Subtitles, SEO, etc.).",
}

CUSTOM_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
    .stApp { background: #F8FAFC; }
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0F172A 0%, #0a0f1a 100%);
    }
    section[data-testid="stSidebar"] * { color: #e2e8f0 !important; }
    section[data-testid="stSidebar"] .st-emotion-cache-1wrcr25 { background: transparent; }
    .feature-card {
        background: #ffffff; border-radius: 20px; padding: 1.5rem;
        box-shadow: 0 10px 30px rgba(0,0,0,0.06); border: 1px solid #e5e7eb;
        transition: all 0.25s; position: relative; overflow: hidden;
    }
    .feature-card:hover { transform: translateY(-3px); box-shadow: 0 20px 60px rgba(0,0,0,0.08); }
    .feature-card .emoji { font-size: 2rem; margin-bottom: 0.5rem; }
    .feature-card h3 { font-size: 1rem; font-weight: 700; color: #111827; margin: 0 0 0.25rem; }
    .feature-card p { font-size: 0.82rem; color: #6B7280; margin: 0; }
    .section-title {
        font-size: 1.55rem; font-weight: 800; color: #111827;
        letter-spacing: -0.03em; margin-bottom: 0.25rem;
    }
    .section-title span { color: #6C5CE7; }
    .section-subtitle { font-size: 0.85rem; color: #6B7280; margin-bottom: 1.5rem; }
    .stButton button {
        border-radius: 10px; font-weight: 600; font-size: 0.85rem;
        padding: 0.5rem 1.4rem; transition: all 0.2s;
    }
    .stButton button[kind="primary"] {
        background: linear-gradient(135deg, #6C5CE7, #8b7cf7);
        color: #fff; border: none; box-shadow: 0 4px 15px rgba(108,92,231,0.3);
    }
    .stButton button[kind="primary"]:hover {
        transform: translateY(-2px); box-shadow: 0 8px 30px rgba(108,92,231,0.4);
    }
    .stTextArea textarea, .stSelectbox div, .stMultiSelect div {
        border-radius: 12px !important; border: 1px solid #e5e7eb !important;
    }
    h2 { font-size: 1.2rem; font-weight: 700; color: #111827; }
    hr { margin: 1.5rem 0; border-color: #f1f5f9; }
    div[data-testid="stMetricValue"] { font-size: 2rem !important; font-weight: 800 !important; }
    div[data-testid="stMetricLabel"] { font-size: 0.78rem !important; color: #6B7280 !important; }
</style>
"""


def init_session():
    defaults = {
        "page": "Dashboard",
        "pipeline_running": False,
        "pipeline_step": 0,
        "pipeline_log": [],
        "pipeline_results": None,
        "results": {},
        "humanized": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def show_overview():
    st.markdown(f'<div class="section-title">VideoContent<span>Studio</span></div>',
                unsafe_allow_html=True)
    st.markdown('<p class="section-subtitle">Generate, translate, humanize, and export video content — all in one place.</p>',
                unsafe_allow_html=True)

    st.markdown("<h2>What You Can Do</h2>", unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    features = [
        ("🚀", "Content Pipeline", "Generate a template, humanize with AI, translate to multiple languages, and export."),
        ("🌐", "Translator", "Translate any text into 40+ languages using Google Translate."),
        ("🤖", "AI Humanizer", "Rewrite AI text to sound natural using Ollama (local LLM)."),
        ("📄", "Template Preview", "Preview and export Script, Social Media, Subtitle, SEO, and Content Writer templates."),
    ]
    for col, (emoji, title, desc) in zip([c1, c2, c3, c4], features):
        with col:
            st.markdown(f"""
            <div class="feature-card">
                <div class="emoji">{emoji}</div>
                <h3>{title}</h3>
                <p>{desc}</p>
            </div>
            """, unsafe_allow_html=True)

    st.markdown("<hr>", unsafe_allow_html=True)
    st.markdown("<h2>Quick Start</h2>", unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        st.info("**1. Go to Pipeline** → Enter a video title → Click **Run Pipeline** to process end-to-end.")
        st.info("**2. Go to Translate** → Paste text → Select target languages → Click **Translate Now**.")
    with c2:
        st.info("**3. Go to Humanize** → Paste AI content → Click **Humanize Now** for a natural rewrite.")
        st.info("**4. Go to Templates** → Pick a template → Preview and export as txt/json/csv.")

    st.markdown("<hr>", unsafe_allow_html=True)
    st.markdown("<h2>Jump To</h2>", unsafe_allow_html=True)
    ca, cb, cc, cd = st.columns(4)
    with ca:
        if st.button("🚀 Run Pipeline", use_container_width=True, type="primary"):
            st.session_state.page = "Pipeline"
            st.rerun()
    with cb:
        if st.button("🌐 Translate", use_container_width=True):
            st.session_state.page = "Translate"
            st.rerun()
    with cc:
        if st.button("🤖 Humanize", use_container_width=True):
            st.session_state.page = "Humanize"
            st.rerun()
    with cd:
        if st.button("📄 Templates", use_container_width=True):
            st.session_state.page = "Templates"
            st.rerun()


def show_pipeline():
    st.markdown(f'<div class="section-title">Content <span>Pipeline</span></div>', unsafe_allow_html=True)
    st.markdown('<p class="section-subtitle">Run the full content workflow: generate template → humanize → translate → export.</p>',
                unsafe_allow_html=True)

    input_col, config_col = st.columns([2, 1])
    with input_col:
        title_val = st.text_input("Video Title", value="My Awesome Video",
                                  placeholder="e.g. How to Create YouTube Videos",
                                  help="The title of your video content.")
        desc_val = st.text_area("Video Description", value="A comprehensive guide covering all the key concepts and techniques.",
                                placeholder="e.g. In this video, we explore...", height=100,
                                help="A short description of the video content.")
    with config_col:
        lang_src = st.selectbox("Source Language", options=list(LANGUAGES.keys()),
                                format_func=lambda x: LANGUAGES[x],
                                index=list(LANGUAGES.keys()).index("en") if "en" in LANGUAGES else 0,
                                help="Language of your input text.")
        target_langs = st.multiselect("Translate To",
                                      options=list(LANGUAGES.keys()),
                                      format_func=lambda x: LANGUAGES[x],
                                      default=["es", "fr", "de"][:3] if all(l in LANGUAGES for l in ["es", "fr", "de"]) else [],
                                      help="Target languages for translation step.")
        template_choice = st.selectbox("Content Template", options=list(TEMPLATE_CLASSES.keys()),
                                       help="The template format to generate.")

    st.markdown("<hr>", unsafe_allow_html=True)

    if st.session_state.pipeline_results:
        with st.expander("📦 Last Pipeline Results", expanded=False):
            st.json(st.session_state.pipeline_results)

    col_btn1, col_btn2 = st.columns([1, 5])
    with col_btn1:
        if st.session_state.pipeline_running:
            disabled = st.session_state.get("_pipeline_step_active", False)
            if st.button("■ Stop", use_container_width=True, disabled=disabled):
                st.session_state.pipeline_running = False
                st.session_state.pipeline_log.append(f"⏹ Pipeline stopped by user ({datetime.now().strftime('%H:%M:%S')})")
                st.rerun()
        else:
            if st.button("▶ Run Pipeline", use_container_width=True, type="primary"):
                st.session_state.pipeline_running = True
                st.session_state.pipeline_step = 0
                st.session_state.pipeline_log = []
                st.session_state.pipeline_results = None
                st.session_state.pipeline_log.append(f"🚀 Pipeline started ({datetime.now().strftime('%H:%M:%S')})")
                st.rerun()
    with col_btn2:
        if st.button("↺ Reset", use_container_width=True):
            st.session_state.pipeline_running = False
            st.session_state.pipeline_step = 0
            st.session_state.pipeline_log = []
            st.session_state.pipeline_results = None
            st.rerun()

    if st.session_state.pipeline_running and not st.session_state.get("_pipeline_step_active"):
        run_pipeline(title_val, desc_val, lang_src, target_langs, template_choice)

    if st.session_state.pipeline_log:
        st.markdown("<h2>Execution Log</h2>", unsafe_allow_html=True)
        log_container = st.container(height=300)
        with log_container:
            for entry in st.session_state.pipeline_log:
                color = "#6B7280"
                if "✅" in entry or "🎉" in entry:
                    color = "#22C55E"
                elif "🔄" in entry or "🚀" in entry:
                    color = "#6C5CE7"
                elif "❌" in entry or "⏹" in entry:
                    color = "#EF4444"
                st.markdown(
                    f"<div style='font-size:0.82rem;padding:0.15rem 0;color:{color};font-family:monospace;'>{entry}</div>",
                    unsafe_allow_html=True,
                )


def run_pipeline(title, desc, src_lang, target_langs, template_choice):
    st.session_state["_pipeline_step_active"] = True

    steps_list = [
        ("Generate Template", template_choice),
        ("Humanize Content", "ai"),
        ("Translate Text", target_langs),
        ("Export Results", "export"),
    ]

    translator = ContentTranslator(source_lang=src_lang)
    exporter = ContentExporter()
    sample_text = f"{title}: {desc}"

    step_results = {}
    pipeline_failed = False
    start_time = time.time()

    for idx, (label, action) in enumerate(steps_list):
        if not st.session_state.pipeline_running:
            break

        st.session_state.pipeline_step = idx + 1

        num_steps = len(steps_list)
        cols = st.columns(num_steps)
        for si in range(num_steps):
            with cols[si]:
                step_num = si + 1
                if step_num < st.session_state.pipeline_step:
                    st.success(f"**{steps_list[si][0]}**\n\n✅ Done")
                elif step_num == st.session_state.pipeline_step:
                    st.info(f"**{steps_list[si][0]}**\n\n⏳ Running...")
                else:
                    st.markdown(f"**{steps_list[si][0]}**\n\n⏳ Pending")

        st.markdown("---")

        try:
            with st.status(f"**{label}**", expanded=True) as status:
                st.write(f"Processing {label.lower()}...")

                if label == "Generate Template":
                    cls = TEMPLATE_CLASSES[action]
                    instance = cls()
                    sample = instance.fill_sample()
                    rendered = instance.render(sample)
                    step_results["template_type"] = action
                    step_results["raw_content"] = sample
                    step_results["rendered"] = rendered
                    st.code(rendered[:500] + ("..." if len(rendered) > 500 else ""), language="text")
                    status.update(label=f"✅ {label}", state="complete")

                elif label == "Humanize Content":
                    humanizer = ContentHumanizer()
                    st.write(f"Sending to Ollama ({humanizer.model})...")
                    humanized = humanizer.humanize(sample_text)
                    step_results["humanized"] = humanized
                    st.text_area("Humanized Output", humanized, height=150)
                    status.update(label=f"✅ {label}", state="complete")

                elif label == "Translate Text":
                    if target_langs:
                        results = {}
                        for lang in target_langs:
                            st.write(f"Translating to {LANGUAGES.get(lang, lang)}...")
                            translated = translator.translate_text(sample_text, lang)
                            results[lang] = translated
                        step_results["translations"] = results
                        for lang_code, text in results.items():
                            st.text_area(f"{LANGUAGES.get(lang_code, lang_code)}", text, height=80)
                        status.update(label=f"✅ {label} ({len(results)} languages)", state="complete")
                    else:
                        st.info("No target languages selected — skipping translation.")
                        step_results["translations"] = {}
                        status.update(label=f"✅ {label} (skipped)", state="complete")

                elif label == "Export Results":
                    piece = ContentPiece(
                        template_type=step_results.get("template_type", "script").lower().replace(" ", "_"),
                        content={
                            "title": title,
                            "body": desc,
                            "humanized": step_results.get("humanized", ""),
                            **step_results.get("raw_content", {}),
                        },
                    )
                    txt_output = exporter.export(piece, "txt")
                    json_output = exporter.export(piece, "json")
                    step_results["export_txt"] = txt_output
                    step_results["export_json"] = json_output
                    st.text_area("TXT Export", txt_output[:500] + ("..." if len(txt_output) > 500 else ""), height=100)
                    status.update(label=f"✅ {label}", state="complete")

                entry = f"✅ {label} completed"
                st.session_state.pipeline_log.append(entry)

        except Exception as e:
            st.error(f"❌ {label} failed: {e}")
            st.session_state.pipeline_log.append(f"❌ {label} failed: {str(e)[:120]}")
            pipeline_failed = True
            break

        st.markdown("---")

    total_time = time.time() - start_time
    if pipeline_failed:
        st.session_state.pipeline_log.append(f"❌ Pipeline failed after {total_time:.1f}s")
    elif st.session_state.pipeline_running:
        st.session_state.pipeline_log.append(f"🎉 Pipeline completed in {total_time:.1f}s")
        st.session_state.pipeline_results = step_results
        st.success(f"Pipeline finished in {total_time:.1f}s!")
        st.session_state.pipeline_step = len(steps_list) + 1

    st.session_state.pipeline_running = False
    st.session_state["_pipeline_step_active"] = False
    st.rerun()


def show_translator():
    st.markdown(f'<div class="section-title">AI <span>Translator</span></div>', unsafe_allow_html=True)
    st.markdown('<p class="section-subtitle">Translate text into multiple languages using Google Translate.</p>',
                unsafe_allow_html=True)

    col_t1, col_t2 = st.columns([3, 2])
    with col_t1:
        source_text = st.text_area("Source Text", height=180,
                                   placeholder="Enter text to translate...",
                                   value="Welcome to our video content studio. We help creators produce amazing content.",
                                   help="The text you want to translate.")
    with col_t2:
        src_lang = st.selectbox("Source Language",
                                options=["auto"] + list(LANGUAGES.keys()),
                                format_func=lambda x: "Auto Detect" if x == "auto" else LANGUAGES[x],
                                index=0,
                                help="Select 'Auto Detect' to let the API detect the language.")
        target_langs = st.multiselect("Target Languages",
                                      options=list(LANGUAGES.keys()),
                                      format_func=lambda x: LANGUAGES[x],
                                      default=["es", "fr", "de", "ja"][:4] if all(l in LANGUAGES for l in ["es", "fr", "de", "ja"]) else [],
                                      help="One or more languages to translate into.")
        if st.button("🌐 Translate Now", type="primary", use_container_width=True):
            if not source_text.strip():
                st.error("Please enter text to translate.")
            elif not target_langs:
                st.error("Please select at least one target language.")
            else:
                translator = ContentTranslator(source_lang=src_lang if src_lang != "auto" else "auto")
                progress_bar = st.progress(0)
                status_text = st.empty()
                results = []
                for i, lang in enumerate(target_langs):
                    status_text.text(f"Translating to {LANGUAGES.get(lang, lang)}... ({i + 1}/{len(target_langs)})")
                    try:
                        translated = translator.translate_text(source_text, lang)
                        results.append({"code": lang, "name": LANGUAGES.get(lang, lang), "text": translated})
                    except Exception as e:
                        results.append({"code": lang, "name": LANGUAGES.get(lang, lang), "text": f"⚠️ Error: {e}"})
                    progress_bar.progress((i + 1) / len(target_langs))
                status_text.text(f"✅ Translated into {len(results)} languages!")
                st.session_state.results = results

    if st.session_state.results:
        st.markdown("<hr>")
        st.markdown("<h2>Translation Results</h2>", unsafe_allow_html=True)
        cols = st.columns(2)
        for i, r in enumerate(st.session_state.results):
            with cols[i % 2]:
                st.markdown(f"""
                <div style="background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:0.8rem 1rem;margin-bottom:0.8rem;">
                    <div style="display:inline-block;background:linear-gradient(135deg,#6C5CE7,#8b7cf7);color:#fff;
                        padding:0.15rem 0.55rem;border-radius:4px;font-size:0.72rem;font-weight:600;margin-bottom:0.4rem;">
                        {r['name']}
                    </div>
                    <div style="white-space:pre-wrap;line-height:1.5;font-size:0.85rem;">{r['text']}</div>
                </div>
                """, unsafe_allow_html=True)


def show_humanizer():
    st.markdown(f'<div class="section-title">AI <span>Content Humanizer</span></div>', unsafe_allow_html=True)
    st.markdown('<p class="section-subtitle">Rewrite AI-generated content to sound warm and natural using Ollama (local LLM).</p>',
                unsafe_allow_html=True)

    st.info(f"Requires Ollama running locally with `{DEFAULT_MODEL}`. "
            "The model rewrites your text to be more conversational and emotionally engaging.")

    text = st.text_area("Content to Humanize", height=200,
                        value="This video explains the process of content creation. It covers various topics. The goal is to help viewers understand the workflow.",
                        placeholder="Enter AI-generated text to humanize...",
                        help="Paste AI-generated text here. The model will rewrite it in a more natural tone.")

    model = st.selectbox("AI Model", options=list(dict.fromkeys([DEFAULT_MODEL, "llama3:latest", "mistral:latest", "gemma:latest"])), index=0,
                         help="Ollama model to use for humanization.")

    if st.button("🤖 Humanize Now", type="primary", use_container_width=True):
        if not text.strip():
            st.error("Please enter text to humanize.")
        else:
            try:
                with st.spinner("Rewriting content with AI..."):
                    humanizer = ContentHumanizer(model=model)
                    result = humanizer.humanize(text)
                st.session_state.humanized = result
                st.success("✅ Humanization complete!")
            except Exception as e:
                st.session_state.humanized = None
                st.error(f"Humanization failed: {e}")
                st.info(f"Make sure Ollama is running (`ollama serve`) and the model is pulled (`ollama pull {DEFAULT_MODEL}`).")

    if st.session_state.get("humanized"):
        st.markdown("<hr>")
        st.markdown("<h2>Humanized Output</h2>", unsafe_allow_html=True)

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**Original**")
            st.markdown(f"> {text}")
        with col2:
            st.markdown("**Humanized**")
            st.markdown(f"""
            <div style="background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:1rem;
                border-left:4px solid #22C55E;line-height:1.6;font-size:0.9rem;">
                {st.session_state.humanized}
            </div>
            """, unsafe_allow_html=True)


def show_templates():
    st.markdown(f'<div class="section-title">Template <span>Preview</span></div>', unsafe_allow_html=True)
    st.markdown('<p class="section-subtitle">Preview and export different content templates.</p>',
                unsafe_allow_html=True)

    tmpl_name = st.selectbox("Select Template", options=list(TEMPLATE_CLASSES.keys()),
                             help="Choose a template type to preview.")
    cls = TEMPLATE_CLASSES[tmpl_name]
    instance = cls()
    sample = instance.fill_sample()
    rendered = instance.render(sample)

    st.markdown(f"<h2>{tmpl_name} Template Preview</h2>", unsafe_allow_html=True)
    st.markdown(f"""
    <div style="background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:1.25rem;
        white-space:pre-wrap;font-size:0.88rem;line-height:1.6;max-height:500px;overflow-y:auto;">
        {rendered}
    </div>
    """, unsafe_allow_html=True)

    fmt = st.selectbox("Export Format", options=["txt", "json", "csv"],
                       help="Format to export the template content.")
    if st.button("📥 Export Sample", use_container_width=True):
        exporter = ContentExporter()
        piece = ContentPiece(template_type=tmpl_name.lower().replace(" ", "_"), content=sample)
        output = exporter.export(piece, fmt)
        st.download_button(
            label=f"Download as .{fmt}",
            data=output,
            file_name=f"template_{tmpl_name.lower().replace(' ', '_')}.{fmt}",
            mime="text/plain",
        )


def main():
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
    init_session()

    with st.sidebar:
        st.markdown("""
        <div style="padding:0.5rem 0 1rem;text-align:center;">
            <div style="font-weight:700;font-size:1.05rem;color:#fff;">🎬 VideoContentStudio</div>
            <div style="font-size:0.72rem;color:#64748b;">Content Generation Dashboard</div>
        </div>
        <hr style="border-color:rgba(255,255,255,0.05);margin:0.5rem 0;">
        """, unsafe_allow_html=True)

        nav_options = {
            "Dashboard": "📊",
            "Pipeline": "🚀",
            "Translate": "🌐",
            "Humanize": "🤖",
            "Templates": "📄",
        }

        current_page = st.session_state.get("page", "Dashboard")
        for name, icon in nav_options.items():
            is_active = current_page == name
            btn_style = (
                f"background:rgba(108,92,231,0.15);color:#fff;box-shadow:inset 3px 0 0 #6C5CE7;"
                if is_active else "background:transparent;color:#94a3b8;"
            )
            if st.sidebar.button(f"{icon}  {name}", key=f"nav_{name}", use_container_width=True):
                st.session_state.page = name
                st.rerun()

        st.sidebar.markdown("<hr style='border-color:rgba(255,255,255,0.05);margin:0.5rem 0;'>", unsafe_allow_html=True)
        st.sidebar.markdown(
            f'<div style="font-size:0.72rem;color:#64748b;padding:0 0.5rem;">{PAGE_DESCRIPTIONS.get(current_page, "")}</div>',
            unsafe_allow_html=True,
        )

    page_renderers = {
        "Dashboard": show_overview,
        "Pipeline": show_pipeline,
        "Translate": show_translator,
        "Humanize": show_humanizer,
        "Templates": show_templates,
    }
    renderer = page_renderers.get(current_page, show_overview)
    renderer()


if __name__ == "__main__":
    main()
