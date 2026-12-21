from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
import time
from typing import Any
from urllib import request as urllib_request

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langchain_community.llms import Ollama

LANGUAGE_MAP = {
    "en": "English", "hi": "Hindi", "gu": "Gujarati", "mr": "Marathi",
    "pa": "Punjabi", "ta": "Tamil", "te": "Telugu", "kn": "Kannada",
    "ml": "Malayalam", "bn": "Bengali", "ur": "Urdu", "ar": "Arabic",
    "fr": "French", "de": "German", "es": "Spanish", "pt": "Portuguese",
    "it": "Italian", "ru": "Russian", "zh-CN": "Chinese", "ja": "Japanese",
    "ko": "Korean", "th": "Thai", "nl": "Dutch", "tr": "Turkish",
    "pl": "Polish", "sv": "Swedish", "da": "Danish", "fi": "Finnish",
    "cs": "Czech", "el": "Greek", "ro": "Romanian", "hu": "Hungarian",
    "vi": "Vietnamese", "id": "Indonesian", "ms": "Malay", "tl": "Filipino",
    "uk": "Ukrainian", "sa": "Sanskrit", "bho": "Bhojpuri", "mai": "Maithili",
    "doi": "Dogri", "as": "Assamese", "or": "Odia", "ne": "Nepali", "sd": "Sindhi"
}

TRANSLATION_PROMPT = """You are an expert multilingual translator. Your goal is to translate text from {source_language} to {target_language}.

STRICT RULES:
1. Preserve Meaning: Never summarize, add, or remove information. Every sentence must have the exact same meaning as the source.
2. Preserve Brand & Product Names: DO NOT translate brand names (e.g., Culture Dresses, Nike, Workmob) or product names (e.g., Palazzo, Kurti, iPhone). Transliterate them into the target language script (keep their exact sound) unless a localized name already exists.
3. Preserve Numbers: Prices, sizes, and collection numbers MUST remain unchanged (e.g., "327 Collection" -> "327 Collection").
4. Preserve Tone & Emotion: Keep the exact same style (Friendly, Professional, Luxury, Funny, etc.).
5. Natural Translation: Translate natively, avoiding literal word-by-word translation.
6. Keep Formatting: Preserve paragraphs, bullet points, headings, emojis, line breaks, and special characters.
7. Do Not Translate: Emails, Websites, URLs, Code, Variables, Hashtags, and Mentions.
8. Output Format: Return ONLY the raw translated text in {target_language}. Do not include prefixes, conversational filler, or Markdown blocks.

EXAMPLE (Demonstrating transliteration of brands/products into native scripts):
Source (Gujarati): કલ્ચર ડ્રેસિસમાં આપનું સ્વાગત છે. આજે અમે તમારા માટે અમારી નવી પ્લસ સાઇઝ ડ્રેસ વિથ પલાઝો કલેક્શન લઈને આવ્યા છીએ. રજૂ કરીએ છીએ અમારી ખાસ 327 કલેક્શન.
Translation (Hindi): कल्चर ड्रेसेज़ में आपका स्वागत है। आज हम आपके लिए हमारी नई प्लस साइज ड्रेस विद पलाज़ो कलेक्शन लेकर आए हैं। पेश है हमारी खास 327 कलेक्शन।
Translation (English): Welcome to Culture Dresses. Today we bring you our latest Plus Size Dress with Palazzo Collection. Presenting our exclusive 327 Collection.

Now, translate the following text. RETURN ONLY THE EXACT TRANSLATION.
Source ({source_language}):
{text}
"""

import re

def normalize_and_segment_speech(text: str) -> list[str]:
    """
    Normalizes speech recognition artifacts and breaks continuous speech into natural logical clauses.
    Preserves exact meaning, context, brand names, and numbers.
    """
    # Fix common speech recognition mishearings in Indian languages
    text = re.sub(r'स्मार्टफोन\s+स्वर', 'स्मार्टफोन्सवर', text)
    text = re.sub(r'ॲक्सेसरीज\s+ॲक्सेसरीज', 'ॲक्सेसरीज', text)
    text = re.sub(r'\bईएमआय\b', 'EMI', text)

    # Delimiters for logical speech clauses
    delimiters = r'(?<=चिंतामणी टेलिकॉम)|(?<=छताखाली)|(?<=સ્પેશિયલ ઓફર્સ)|(?<=સ્પેશિયલ ઑફર્સ)|(?<=સ્પેશિયલ ઓપન)|(?<=સ્માર્ટફોન)|(?<=विशेष ऑफर)|(?<=विशेष ऑफर्स)|(?<=विशेष समाचार)|(?<=स्पेशल ऑफर्स)'
    parts = re.split(delimiters, text)

    cleaned_parts = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if not part.endswith(('.', '!', ':', '?', '।')):
            if any(k in part for k in ['ऑफर्स', 'बातमी', 'ઓફર્સ', 'સમાચાર', 'ऑफर', 'विशेष']):
                part += '!'
            else:
                part += '.'
        cleaned_parts.append(part)

    return cleaned_parts if cleaned_parts else [text]


OLLAMA_TRANSLATE_PROMPT = """You are a translator. Translate the text from {source_language} to {target_language}.
Rules:
- Translate every sentence. Do NOT summarize. Do NOT add or remove information.
- Keep names, school names, brand names, and numbers. You may write them in {target_language} script.
- Write the whole answer in {target_language}. Do NOT mix languages.
- Return ONLY the translated text. No notes, no explanations, no Markdown.

Text:
{text}
"""


def _split_for_ollama(text: str, max_chars: int = 700) -> list[str]:
    """Split long text into small chunks for local model translation."""
    units: list[str] = []
    for sentence in re.split(r"(?<=[.!?।])\s+", text):
        sentence = sentence.strip()
        if not sentence:
            continue
        if len(sentence) <= max_chars:
            units.append(sentence)
            continue
        current = ""
        for word in sentence.split():
            candidate = f"{current} {word}".strip()
            if len(candidate) > max_chars and current:
                units.append(current)
                current = word
            else:
                current = candidate
        if current:
            units.append(current)

    chunks: list[str] = []
    current = ""
    for unit in units:
        candidate = f"{current} {unit}".strip()
        if len(candidate) > max_chars and current:
            chunks.append(current)
            current = unit
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


def _translate_with_ollama(text: str, source_language: str, target_language: str) -> str | None:
    """Translate text with the local Ollama model. Return None on any error."""
    host = os.getenv("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    model = os.getenv("AI_MODEL", "qwen3.5:4b")
    timeout = int(os.getenv("OLLAMA_TIMEOUT", "180"))
    num_ctx = int(os.getenv("OLLAMA_NUM_CTX", "16384"))

    translated: list[str] = []
    for chunk in _split_for_ollama(text):
        prompt = (OLLAMA_TRANSLATE_PROMPT
                  .replace("{source_language}", source_language)
                  .replace("{target_language}", target_language)
                  .replace("{text}", chunk))
        payload = json.dumps({
            "model": model,
            "prompt": prompt,
            "stream": False,
            "think": False,
            "options": {"temperature": 0.1, "num_ctx": num_ctx},
        }).encode("utf-8")
        req = urllib_request.Request(
            f"{host}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib_request.urlopen(req, timeout=timeout) as resp:
                result = json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            print(f"[ContentTranslator] Ollama translation error: {e}")
            return None
        part = re.sub(r"<think>.*?</think>", "", result.get("response") or "", flags=re.S).strip()
        if not part:
            print("[ContentTranslator] Ollama translation returned no text")
            return None
        translated.append(part)

    return " ".join(translated) if translated else None


def _translate_clause_google(clause: str, target_code: str, attempts: int = 3) -> str:
    """Translate one clause with Google, retrying with a growing delay on errors."""
    from deep_translator import GoogleTranslator

    last_err: Exception | None = None
    for attempt in range(attempts):
        try:
            tr = GoogleTranslator(source="auto", target=target_code).translate(clause)
            if tr and tr.strip():
                return tr.strip()
        except Exception as e:
            last_err = e
        if attempt < attempts - 1:
            time.sleep(1.5 * (attempt + 1))
    if last_err is not None:
        raise last_err
    return ""


def translate_text(text: str, source_language: str, target_language: str) -> str:
    """
    Translate transcript while preserving exact meaning, tone, and brand context.
    Avoids literal word-for-word stringing.
    """
    if not text.strip():
        return text

    target_code = target_language.lower()
    if target_code not in LANGUAGE_MAP:
        for k, v in LANGUAGE_MAP.items():
            if v.lower() == target_language.lower():
                target_code = k
                break

    if os.getenv("OPENAI_API_KEY"):
        try:
            llm = ChatOpenAI(model="gpt-4o", temperature=0)
            prompt = ChatPromptTemplate.from_template(TRANSLATION_PROMPT)
            chain = prompt | llm
            response = chain.invoke({
                "source_language": source_language,
                "target_language": target_language,
                "text": text
            })
            return response.content.strip()
        except Exception as e:
            print(f"[ContentTranslator] OpenAI translation error: {e}")

    # Contextual Meaning-Preserving Translation Engine (Google with retries)
    try:
        clauses = normalize_and_segment_speech(text)

        if len(clauses) <= 1:
            translated_clauses = [c for c in (_translate_clause_google(clauses[0], target_code),) if c] if clauses else []
        else:
            with ThreadPoolExecutor(max_workers=min(2, len(clauses))) as pool:
                translated_clauses = [c for c in pool.map(lambda c: _translate_clause_google(c, target_code), clauses) if c]

        if translated_clauses and len(translated_clauses) == len(clauses):
            return " ".join(translated_clauses)
        print("[ContentTranslator] Google translation incomplete; trying local Ollama model")
    except Exception as gt_err:
        print(f"[ContentTranslator] GoogleTranslator error: {gt_err}")

    # Local Ollama fallback (works without OpenAI key and without Google access)
    try:
        ollama_result = _translate_with_ollama(text, source_language, target_language)
        if ollama_result:
            return ollama_result
    except Exception as ollama_err:
        print(f"[ContentTranslator] Ollama translation error: {ollama_err}")

    return text

class ContentTranslator:
    SUPPORTED_LANGUAGES: dict[str, str] = LANGUAGE_MAP

    def __init__(self, source_lang: str = "auto") -> None:
        self.source_lang = LANGUAGE_MAP.get(source_lang, source_lang)

    def translate_text(self, text: str, target_lang: str) -> str:
        source_full = self.source_lang if self.source_lang != "auto" else "Auto-detect"
        target_full = LANGUAGE_MAP.get(target_lang, target_lang)
        return translate_text(text, source_full, target_full)

    def translate_content(self, content: dict[str, Any], target_lang: str) -> dict[str, Any]:
        translated: dict[str, Any] = {}
        for key, value in content.items():
            if isinstance(value, str):
                translated[key] = self.translate_text(value, target_lang)
            elif isinstance(value, list):
                translated[key] = [
                    self.translate_text(item, target_lang) if isinstance(item, str) else item
                    for item in value
                ]
            else:
                translated[key] = value
        return translated

    def translate_subtitle_block(self, blocks: list[dict[str, Any]], target_lang: str) -> list[dict[str, Any]]:
        translated_blocks = []
        for block in blocks:
            new_block = dict(block)
            if "text" in new_block:
                new_block["text"] = self.translate_text(new_block["text"], target_lang)
            translated_blocks.append(new_block)
        return translated_blocks

    def list_supported_languages(self) -> dict[str, str]:
        return self.SUPPORTED_LANGUAGES
