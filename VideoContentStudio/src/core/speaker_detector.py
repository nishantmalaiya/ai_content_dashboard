from __future__ import annotations

import re
from typing import Any

# Label meaning:
#   Questioner Voice = the person who asks the questions (host / anchor).
#   Interviewer Voice = the person who gives the interview (guest / answers).
QUESTIONER_LABEL = "Questioner Voice"
INTERVIEWER_LABEL = "Interviewer Voice"

# Words that show the speaker is asking something.
_QUESTION_WORDS: set[str] = {
    # Hinglish (Latin)
    "kya", "kaise", "kyun", "kyon", "kaun", "kab", "kahan", "kaha", "kidhar",
    "kitna", "kitne", "kitni", "kaisa", "kaisi", "kaunse", "kis", "kinsi",
    # English
    "what", "how", "why", "who", "when", "where", "which",
    # Hindi (Devanagari)
    "क्या", "कैसे", "क्यों", "कौन", "कब", "कहाँ", "कहां", "कितना", "कितने", "कितनी", "कैसा", "कैसी", "किस", "किसने",
}

# Phrases that usually come from the person taking the interview.
_QUESTION_PHRASES: tuple[str, ...] = (
    "bataiye", "batao", "bata dijiye", "bataye", "apne baare", "apke baare", "aapke baare",
    "aapka naam", "aap kaun", "aap kahan", "aap kab", "aap kaise", "aapne kaise", "aapne kab",
    "aapne kyun", "kyun chuna", "kya aap", "swagat", "welcome", "aaj hum", "aaj ham",
    "hamare guest", "humare guest", "hamare saath", "humare saath", "hamare aaj ke",
    "hamare channel", "humare channel", "hamare show", "humare show",
    "tell us", "tell me", "can you", "do you", "would you", "could you", "please tell",
    "let me ask", "our guest", "today we",
    "बताइए", "बताओ", "आपका नाम", "आप कौन", "आप कहाँ", "आप कैसे", "स्वागत", "क्या आप",
)

# Words that show the speaker is talking about himself or herself (the guest).
_FIRST_PERSON_WORDS: set[str] = {
    "main", "mai", "mera", "meri", "mere", "mujhe", "maine", "hum", "ham", "hamara",
    "hamari", "hamare", "humne", "hamne", "humko", "mujhko",
    "my", "me", "i", "we", "our", "us", "myself",
    "मैं", "मेरा", "मेरी", "मेरे", "मुझे", "मैंने", "हम", "हमारा", "हमारी", "हमारे",
}


# Words that often start a new speaker turn in unpunctuated speech-to-text text.
# Generic question words (kyun, kaun, kaise) are left out because they also appear mid-sentence.
_TURN_START_WORDS: set[str] = _FIRST_PERSON_WORDS | {
    "aap", "aapne", "aapka", "aapki", "aapke", "aapko", "aapse",
    "tum", "tumne", "tumhara", "tumhari", "tumhare", "tumko",
    "namaste", "swagat", "welcome",
}


def _split_segments(text: str) -> list[str]:
    """Split the transcript into sentence-like pieces for speaker checks."""
    text = text.strip()
    if not text:
        return []

    parts = [p.strip() for p in re.split(r"(?<=[.!?।])\s+|\n+", text) if p.strip()]
    if len(parts) >= 3:
        segments: list[str] = []
        for part in parts:
            words = part.split()
            if len(words) <= 40:
                segments.append(part)
            else:
                for i in range(0, len(words), 25):
                    segments.append(" ".join(words[i : i + 25]))
        return segments

    # Unpunctuated speech-to-text text: start a new piece at likely turn cues.
    pieces: list[str] = []
    current: list[str] = []
    for token in text.split():
        clean = re.sub(r"[^A-Za-z\u0900-\u097F]", "", token).lower()
        if current and clean in _TURN_START_WORDS:
            pieces.append(" ".join(current))
            current = []
        current.append(token)
    if current:
        pieces.append(" ".join(current))

    # Join very short pieces to the next piece so words are not lost or split oddly.
    segments = []
    pending = ""
    for piece in pieces:
        combined = f"{pending} {piece}".strip()
        if len(combined.split()) < 3:
            pending = combined
            continue
        segments.append(combined)
        pending = ""
    if pending:
        if segments:
            segments[-1] = f"{segments[-1]} {pending}".strip()
        else:
            segments.append(pending)
    return segments


# Greeting and host lines from the person who takes the interview.
_HOST_PHRASES: tuple[str, ...] = (
    "swagat", "welcome to", "hamare channel", "humare channel", "hamare show", "humare show",
    "hamare guest", "humare guest", "our guest", "today we", "aaj hum", "aaj ham",
)


def _classify_segment(segment: str) -> str:
    lower = segment.lower()
    words = re.findall(r"[A-Za-z\u0900-\u097F]+", lower)
    if not words:
        return INTERVIEWER_LABEL

    first_person = sum(1 for w in words if w in _FIRST_PERSON_WORDS)
    if any(p in lower for p in _HOST_PHRASES):
        return QUESTIONER_LABEL
    has_question_mark = segment.rstrip().endswith("?")
    has_question_phrase = any(p in lower for p in _QUESTION_PHRASES)
    head = words[:5]
    question_word_in_head = any(w in _QUESTION_WORDS for w in head)

    if first_person == 0:
        if has_question_mark or has_question_phrase:
            return QUESTIONER_LABEL
        if question_word_in_head and len(words) <= 25:
            return QUESTIONER_LABEL
    return INTERVIEWER_LABEL


def classify_text_role(segment: str) -> str:
    """Return QUESTIONER_LABEL or INTERVIEWER_LABEL for one text segment."""
    return _classify_segment(segment)


def analyze_speakers(text: str) -> dict[str, Any]:
    """
    Text-only check for two speakers (questioner and interview guest).
    This uses questions vs. answers in the words, not the audio voice.
    Labels: Questioner Voice asks the questions; Interviewer Voice gives the answers.
    Returns labels only when two speakers are found.
    """
    empty = {
        "two_speakers": False,
        "speaker_count": 0,
        "questioner_segments": 0,
        "interviewer_segments": 0,
        "labels": [QUESTIONER_LABEL, INTERVIEWER_LABEL],
        "segments": [],
        "labeled_transcript": "",
    }
    if not text or not text.strip():
        return empty

    segments = _split_segments(text)
    if len(segments) < 2:
        return empty

    labeled = [(seg, _classify_segment(seg)) for seg in segments]
    q_count = sum(1 for _, label in labeled if label == QUESTIONER_LABEL)
    a_count = len(labeled) - q_count
    # One stray question word in a monologue is not enough to say two people speak.
    q_share = q_count / len(labeled)
    two_speakers = (
        a_count >= 1
        and q_share <= 0.75
        and (q_count >= 2 or (q_count >= 1 and q_share >= 0.15))
    )

    result = dict(empty)
    result["questioner_segments"] = q_count
    result["interviewer_segments"] = a_count
    if not two_speakers:
        result["speaker_count"] = 1 if text.strip() else 0
        return result

    # Merge adjacent pieces that have the same speaker.
    turns: list[tuple[str, list[str]]] = []
    for seg, label in labeled:
        if turns and turns[-1][0] == label:
            turns[-1][1].append(seg)
        else:
            turns.append((label, [seg]))

    lines = [f"{label}: {' '.join(parts)}" for label, parts in turns]
    result["two_speakers"] = True
    result["speaker_count"] = 2
    result["segments"] = [{"speaker": label, "text": seg} for seg, label in labeled]
    result["labeled_transcript"] = "\n".join(lines)
    return result


def merge_speaker_analysis(text_analysis: dict[str, Any], voice_split: dict[str, Any] | None) -> dict[str, Any]:
    """
    Use the real audio split as the main result, and keep the text-only check as a fallback.
    If the audio split worked, it decides the voice count and the labeled transcript.
    """
    combined = dict(text_analysis or {})
    combined["source"] = "text"
    if not voice_split:
        return combined
    combined["audio_split"] = voice_split
    if not voice_split.get("ok"):
        return combined

    combined["source"] = "audio"
    combined["voice_count"] = voice_split.get("voice_count", 0)
    if voice_split.get("two_speakers"):
        combined["two_speakers"] = True
        combined["speaker_count"] = 2
        combined["labels"] = [QUESTIONER_LABEL, INTERVIEWER_LABEL]
        combined["labeled_transcript"] = voice_split.get("labeled_transcript", "")
        combined["segments"] = [
            {
                "speaker": seg.get("label") or seg.get("voice", ""),
                "text": seg.get("text", ""),
                "start": seg.get("start"),
                "end": seg.get("end"),
            }
            for seg in voice_split.get("turns", [])
            if seg.get("text")
        ]
    else:
        combined["two_speakers"] = False
        combined["speaker_count"] = 1 if combined.get("speaker_count", 0) else 0
        combined["labeled_transcript"] = ""
        combined["segments"] = []
    return combined
