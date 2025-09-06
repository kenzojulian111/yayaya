# pattern untuk mengenali perintah
from langdetect import detect
from typing import Tuple
import os
import re

# === Load & Simpan Custom Pattern ===
PATTERN_FILE = "custom_patterns.txt"
custom_patterns = {}
compiled_patterns = {}  # intent -> list of compiled regex

def _compile_patterns():
    """Compile all patterns to regex for faster matching."""
    global compiled_patterns
    compiled_patterns = {}
    for intent, phrases in custom_patterns.items():
        compiled_patterns[intent] = [
            re.compile(rf"\b{re.escape(phrase)}\b", re.IGNORECASE)
            for phrase in phrases
        ]

def load_patterns():
    """Load patterns from file and compile them."""
    global custom_patterns
    custom_patterns = {}
    if os.path.exists(PATTERN_FILE):
        with open(PATTERN_FILE, encoding="utf-8") as f:
            for line in f:
                if "|" in line:
                    intent, phrase = line.strip().split("|", 1)
                    intent = intent.strip().lower()
                    phrase = phrase.strip().lower()
                    if phrase not in custom_patterns.get(intent, []):
                        custom_patterns.setdefault(intent, []).append(phrase)
    _compile_patterns()

def save_patterns():
    """Save current patterns to file."""
    with open(PATTERN_FILE, "w", encoding="utf-8") as f:
        for intent, phrases in custom_patterns.items():
            for phrase in phrases:
                f.write(f"{intent}|{phrase}\n")

def add_pattern(intent, phrase):
    """Add a new pattern if not exists."""
    intent = intent.strip().lower()
    phrase = phrase.strip().lower()
    if phrase not in custom_patterns.get(intent, []):
        custom_patterns.setdefault(intent, []).append(phrase)
        save_patterns()
        _compile_patterns()

def remove_pattern(intent, phrase):
    """Remove pattern if exists."""
    intent = intent.strip().lower()
    phrase = phrase.strip().lower()
    if intent in custom_patterns and phrase in custom_patterns[intent]:
        custom_patterns[intent].remove(phrase)
        if not custom_patterns[intent]:
            del custom_patterns[intent]
        save_patterns()
        _compile_patterns()

# === Deteksi Bahasa Otomatis ===
def detect_lang(text: str) -> str:
    try:
        return detect(text)
    except:
        return "id"  # fallback default

# === Parsing Intent & Entity ===
def parse_intent_entity(text: str, lang: str = None) -> Tuple[str, str]:
    if not lang:
        lang = detect_lang(text)

    text = text.lower()

    # 1️⃣ Cek custom patterns dengan regex precompiled
    for intent, regex_list in compiled_patterns.items():
        for regex in regex_list:
            if regex.search(text):
                # Ambil phrase asli dari match
                return intent, regex.pattern.strip("\\b")

    # 2️⃣ Cek fallback default pattern built-in
    builtins = {
        "turn_on_device": ["nyalakan", "hidupkan", "turn on"],
        "turn_off_device": ["matikan", "turn off", "shut down"],
        "open_app": ["buka", "jalankan", "open"],
        "get_weather": ["cuaca", "weather"],
        "shutdown": ["shutdown", "matikan komputer"],
    }

    for intent, triggers in builtins.items():
        for trig in triggers:
            if re.search(rf"\b{re.escape(trig)}\b", text):
                return intent, None

    return "unknown", None

# Auto load saat import
load_patterns()
