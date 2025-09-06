from __future__ import annotations
import os
import re
import io
import sys
import json
import time
import math
import base64
import logging
import threading
import requests
import webbrowser
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Mapping
from datetime import datetime, timedelta
from collections import deque
from datetime import datetime, timedelta, timezone

import pyaudio

# --- Load Environment Variables ---
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    print("Warning: python-dotenv not found. Skipping .env file.")

# Optional third-party imports
try:
    from flask import Flask, request, jsonify, render_template, Blueprint
    from flask_socketio import SocketIO, emit
    from flask_jwt_extended import JWTManager, create_access_token, jwt_required
except Exception:
    Flask = None
    SocketIO = None
    JWTManager = None

try:
    import paho.mqtt.client as mqtt
    from paho.mqtt.client import CallbackAPIVersion
except Exception:
    mqtt = None
    CallbackAPIVersion = None

try:
    import telebot
    from telebot import types as tg_types
except Exception:
    telebot = None
    tg_types = None

try:
    import gspread
    from google.oauth2.service_account import Credentials
except Exception:
    gspread = None
    Credentials = None

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.svm import LinearSVC
    from sklearn.pipeline import Pipeline
    from sklearn.base import BaseEstimator, TransformerMixin
except Exception:
    TfidfVectorizer = LinearSVC = Pipeline = BaseEstimator = TransformerMixin = None

try:
    import speech_recognition as sr
except Exception:
    sr = None
try:
    from gtts import gTTS
except Exception:
    gTTS = None
try:
    import pygame
except Exception:
    pygame = None

try:
    import mss
    from PIL import Image
except Exception:
    mss = None
    Image = None

try:
    import websockets
    import asyncio
except Exception:
    websockets = None
    asyncio = None

try:
    from transformers import pipeline as hf_pipeline
except Exception:
    hf_pipeline = None

try:
    from google.oauth2.credentials import Credentials as GoogleCredentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    import spotipy
    from spotipy.oauth2 import SpotifyOAuth
except Exception:
    GoogleCredentials = InstalledAppFlow = build = None
    spotipy = SpotifyOAuth = None


# ------------------------------
# Logging & Config
# ------------------------------
logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(levelname)s: %(message)s')
log = logging.getLogger("elara")

MQTT_HOST = os.getenv('MQTT_HOST', 'localhost')
MQTT_PORT = int(os.getenv('MQTT_PORT', '1883'))
BOT_TOKEN = os.getenv('BOT_TOKEN') or os.getenv('TELEGRAM_API_KEY')
TG_ALLOWED_USER = int(os.getenv('TG_ALLOWED_USER', '0'))
GOOGLE_SHEETS_ID = os.getenv("GOOGLE_SHEETS_ID")
GOOGLE_APPLICATION_CREDENTIALS = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
SHEETS_ENABLED = os.getenv("SHEETS_ENABLED", "1") == "1"
WEATHER_API_KEY = os.getenv("WEATHER_API_KEY")
PORT = int(os.getenv("PORT", "5000"))

TOPIK_ARUS = os.getenv("TOPIK_ARUS", "rumah/listrik/arus")
TOPIK_SUHU = os.getenv("TOPIK_SUHU", "rumah/listrik/suhu")
TOPIK_SENSOR_HUJAN = os.getenv("TOPIK_SENSOR_HUJAN", "rumah/sensor/hujan")

# ------------------------------
# State
# ------------------------------
# Global states
current_arus: float = 0.0
current_suhu: float = 0.0
recent_logs: Deque[str] = deque(maxlen=200)
power_daily_series: List[float] = [0.0] * 31

# Setup logger
log = logging.getLogger(__name__)

def _push_log(msg: str) -> None:
    ts = datetime.now().strftime('%H:%M:%S')
    formatted = f"{ts} — {msg}"
    recent_logs.appendleft(formatted)
    log.info(msg)

# =======================================================
# State Manager
# =======================================================
import threading
import json
import os
import time


import os
import json
import time
import threading
from typing import Any, Dict, Optional

class StateManager:
    def __init__(self) -> None:
        self.memory: Dict[str, Dict[str, Dict[str, Any]]] = {}
        self._lock = threading.Lock()

    # -------------------------------
    # Get & Set
    # -------------------------------
    def get_state(self, key: str, user_id: str = "default") -> Optional[Any]:
        with self._lock:
            data = self.memory.get(user_id, {}).get(key)
            if not data:
                return None

            # Auto-expire by TTL
            ttl = data.get("ttl")
            if ttl and time.time() - data["timestamp"] > ttl:
                del self.memory[user_id][key]
                return None

            return data["value"]

    def set_state(
        self,
        key: str,
        value: Any,
        user_id: str = "default",
        ttl: Optional[float] = None
    ) -> None:
        with self._lock:
            if user_id not in self.memory:
                self.memory[user_id] = {}
            self.memory[user_id][key] = {
                "value": value,
                "timestamp": time.time(),
                "ttl": ttl,
            }

    # -------------------------------
    # Delete & Clear
    # -------------------------------
    def delete_state(self, key: str, user_id: str = "default") -> None:
        with self._lock:
            if user_id in self.memory:
                self.memory[user_id].pop(key, None)

    def clear_state(self, user_id: str = "default") -> None:
        with self._lock:
            if user_id in self.memory:
                self.memory[user_id].clear()

    # -------------------------------
    # Save & Load (Persistence)
    # -------------------------------
    def save_to_file(self, path: str = "state.json") -> None:
        with self._lock:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.memory, f, indent=2, ensure_ascii=False)

    def load_from_file(self, path: str = "state.json") -> None:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            with self._lock:
                self.memory = data

    # -------------------------------
    # Debug / Utility
    # -------------------------------
    def dump(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        """Return isi memory (untuk debug)."""
        with self._lock:
            if user_id:
                return dict(self.memory.get(user_id, {}))  # copy biar aman
            return dict(self.memory)  # shallow copy

# ------------------------------
# Google Sheets helpers
# ------------------------------
import os
import json
import time
from typing import Any, List, Optional, Tuple

import gspread
from google.oauth2.service_account import Credentials

# --- Konstanta & Variabel ---
LOCAL_LOG_FILE = "events_fallback.jsonl"
_GSHEET_CACHE = {"gc": None, "sh": None}  # cache koneksi

HEADERS = {
    "events": [
        "timestamp", "event", "suhu", "arus",
        "command", "intent", "confidence",
        "entities", "source", "raw"
    ],
    "command_logs": ["timestamp", "command", "intent", "entities"],
    "suggested_automations": ["command"],
}


# --- Fungsi Koneksi (cached) ---
def _get_gsheet() -> Tuple[Optional[gspread.Client], Optional[gspread.Spreadsheet]]:
    if _GSHEET_CACHE.get("sh"):
        return _GSHEET_CACHE["gc"], _GSHEET_CACHE["sh"]

    if not (
        SHEETS_ENABLED and gspread and Credentials and GOOGLE_SHEETS_ID
        and GOOGLE_APPLICATION_CREDENTIALS and os.path.exists(GOOGLE_APPLICATION_CREDENTIALS)
    ):
        return None, None

    try:
        scope = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive",
        ]
        creds = Credentials.from_service_account_file(
            GOOGLE_APPLICATION_CREDENTIALS, scopes=scope
        )
        gc = gspread.authorize(creds)
        sh = gc.open_by_key(GOOGLE_SHEETS_ID)

        _GSHEET_CACHE.update({"gc": gc, "sh": sh})
        _push_log("[SHEETS] Connection established and cached.")
        return gc, sh
    except Exception as e:
        _push_log(f"[SHEETS] connect failed: {e}")
        return None, None


# --- Logging ke Sheet ---
def log_to_sheet(sheet_name: str, row: List[Any]) -> bool:
    gc, sh = _get_gsheet()
    if not sh:
        return False
    try:
        try:
            ws = sh.worksheet(sheet_name)
        except gspread.WorksheetNotFound:
            ws = sh.add_worksheet(title=sheet_name, rows=1000, cols=30)
            if sheet_name in HEADERS:
                ws.append_row(HEADERS[sheet_name])
        ws.append_row(row)
        return True
    except Exception as e:
        _push_log(f"[SHEETS] append failed: {e}")
        return False


# --- Logging Lokal ---
def _log_to_local(row: List[Any], sheet_name: str = "events") -> None:
    headers = HEADERS.get(sheet_name, HEADERS["events"])
    if len(row) < len(headers):
        row = row + [None] * (len(headers) - len(row))
    elif len(row) > len(headers):
        row = row[:len(headers)]
    entry = dict(zip(headers, row))
    entry["sheet"] = sheet_name
    try:
        with open(LOCAL_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            f.flush()
        _push_log(f"[FALLBACK] Log event disimpan ke {LOCAL_LOG_FILE}")
    except Exception as e:
        _push_log(f"[FALLBACK] Gagal menulis ke file lokal: {e}")


def load_local_logs(limit: int = 100, sheet_name: Optional[str] = None) -> List[dict]:
    if not os.path.exists(LOCAL_LOG_FILE):
        return []
    try:
        with open(LOCAL_LOG_FILE, "r", encoding="utf-8") as f:
            lines = f.readlines()
        logs = [json.loads(line) for line in lines[-limit:]]
        if sheet_name:
            logs = [log for log in logs if log.get("sheet") == sheet_name]
        return logs
    except Exception as e:
        _push_log(f"[FALLBACK] Gagal membaca file lokal: {e}")
        return []


# --- API Utama ---
def log_event(
    event: str,
    suhu: Optional[float] = None,
    arus: Optional[float] = None,
    command: Optional[str] = None,
    intent: Optional[str] = None,
    confidence: Optional[float] = None,
    entities: Optional[List[Any]] = None,
    source: Optional[str] = None,
    raw: Optional[str] = None,
) -> None:
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    ents_json = json.dumps(
        [{"type": getattr(e, "type", None), "value": getattr(e, "value", None)} for e in (entities or [])],
        ensure_ascii=False,
    )
    row = [ts, event, suhu, arus, command, intent, confidence, ents_json, source, raw]
    if not log_to_sheet("events", row):
        _log_to_local(row, "events")

# =======================================================
# NLP Engine - Bagian ini dirombak untuk lebih cerdas
# =======================================================
@dataclass
class Entity:
    type: str
    value: Any
    span: Tuple[int, int] | None = None

@dataclass
class NLPUnderstanding:
    intent: str
    confidence: float
    entities: List[Entity] = field(default_factory=list)
    source: str = ""
    raw_text: str = ""

NORMALIZE_MAP = {r"\bnyalain\b": "nyalakan", r"\bhidupin\b": "nyalakan", r"\bmatiin\b": "matikan", r"\bnonaktifkan\b": "matikan", r"\boff\b": "matikan", r"\bon\b": "nyalakan", r"\btemperatur\b": "suhu", r"\bderajat\b": "c", r"\bkamar tidur\b": "kamar", r"\bruang tamu\b": "ruang tamu", r"\blampu kamar\b": "lampu kamar", r"\bac\b": "ac"}

def normalize_text(s: str) -> str:
    s = (s or "").lower().strip(); s = re.sub(r"[^\w\s/]", " ", s)
    for pat, rep in NORMALIZE_MAP.items(): s = re.sub(pat, rep, s)
    return re.sub(r"\s+", " ", s).strip()

# --- PERBAIKAN: Fungsi `extract_entities` sekarang benar-benar bekerja ---
def extract_entities(text: str, state_manager: StateManager) -> List[Entity]:
    """
    Mengekstrak entitas dari teks.
    Hanya MEMBACA context dari state_manager, tidak mengupdate state.
    """
    ents: List[Entity] = []
    t = text.lower()

    def _add_unique(entity: Entity):
        if not any(e.type == entity.type and e.value == entity.value for e in ents):
            ents.append(entity)

    # --- Ekstrak device ---
    device_found = False
    all_devices = list(device_config.get("topics", {}).keys())
    if all_devices:
        device_pattern = r"\b(" + "|".join(map(re.escape, all_devices)) + r")\b"
        for match in re.finditer(device_pattern, t):
            _add_unique(Entity(type="device", value=match.group(1), span=match.span()))
            device_found = True

    # --- Ekstrak room ---
    room_found = False
    all_rooms = [room for room in device_config.get("rooms", []) if room != "umum"]
    if all_rooms:
        room_pattern = r"\b(" + "|".join(map(re.escape, all_rooms)) + r")\b"
        for match in re.finditer(room_pattern, t):
            _add_unique(Entity(type="room", value=match.group(1), span=match.span()))
            room_found = True

    # --- [MEMORY CONTEXT] Gunakan memori jika tidak ada di teks ---
    if not device_found:
        last_device = state_manager.get_state("last_known_device")
        if last_device:
            _add_unique(Entity(type="device", value=last_device))
            _push_log(f"[Context] Menggunakan device dari memori: {last_device}")

    if not room_found:
        last_room = state_manager.get_state("last_known_room")
        if last_room:
            _add_unique(Entity(type="room", value=last_room))
            _push_log(f"[Context] Menggunakan room dari memori: {last_room}")

    # --- Ekstrak angka (dengan konteks) ---
    for match in re.finditer(r"\b(\d{1,3})\b", t):
        val = int(match.group(1))
        span_start, span_end = match.span()
        context_window = t[max(0, span_start - 15):span_end + 15]

        if re.search(r"\b(c|°c|derajat|suhu)\b", context_window):
            _add_unique(Entity(type="temperature", value=val, span=match.span()))
        elif re.search(r"\b(volume|vol)\b", context_window):
            _add_unique(Entity(type="volume", value=val, span=match.span()))
        elif re.search(r"\b(channel|chanel|chnl)\b", context_window):
            _add_unique(Entity(type="channel", value=val, span=match.span()))
        else:
            # Mapping number berdasarkan device terakhir
            last_device = state_manager.get_state("last_known_device")
            if last_device == "ac":
                _add_unique(Entity(type="temperature", value=val, span=match.span()))
            elif last_device == "speaker":
                _add_unique(Entity(type="volume", value=val, span=match.span()))
            elif last_device == "tv":
                _add_unique(Entity(type="channel", value=val, span=match.span()))
            else:
                _add_unique(Entity(type="number", value=val, span=match.span()))

    # --- Lokasi (cuaca) ---
    m = re.search(r"\b(?:di|ke)\s+(?:kota\s+)?([\w\s]+)", t)
    if m:
        location = m.group(1).strip()
        if location and location not in all_rooms:
            _add_unique(Entity(type="location", value=location, span=m.span()))

    return ents

RULE_INTENTS = [
    ("turn_on_device", re.compile(r"\b(nyalakan|hidupkan)\b")),
    ("turn_off_device", re.compile(r"\b(matikan|nonaktifkan)\b")),
    ("set_device_value", re.compile(r"\b(set|atur|ubah|ganti|setel)\b")),
    ("query_status", re.compile(r"\b(status|berapa|kondisi|cek)\b")),
    ("open_device", re.compile(r"\b(buka)\b")),
    ("close_device", re.compile(r"\b(tutup)\b")),
    ("get_weather", re.compile(r"\b(cuaca)\b")),
    ("play_song", re.compile(r"\b(mainkan|putar|setel)\b.*\b(lagu|musik)\b")),
    ("pause_music", re.compile(r"\b(jeda|pause|berhenti)\b.*\b(musik|lagu)\b")),
    ("resume_music", re.compile(r"\b(lanjutkan|mainkan lagi)\b.*\b(musik|lagu)\b")),
    ("next_track", re.compile(r"\b(lagu selanjutnya|next)\b")),
    ("get_schedule", re.compile(r"\b(jadwal|acara|agenda)\b")),
]

def rule_intent(text: str, entities: List[Entity]) -> Optional[NLPUnderstanding]:
    for intent, pat in RULE_INTENTS:
        if pat.search(text):
            conf = 0.75
            # Tambah confidence jika ada entitas yang relevan
            if any(e.type in ["device", "room"] for e in entities): conf += 0.1
            if any(e.type == "number" for e in entities): conf += 0.1
            return NLPUnderstanding(intent=intent, confidence=min(0.98, conf), entities=entities, source="rule", raw_text=text)
    return None

SEED_TRAIN = [
    ("nyalakan lampu kamar", "turn_on_device"), 
    ("hidupkan ac ruang tamu", "turn_on_device"), 
    ("matikan lampu di dapur", "turn_off_device"), 
    ("tolong nonaktifkan tv", "turn_off_device"), 
    ("set suhu ac ke 24 c", "set_device_value"), 
    ("ganti channel tv 12", "set_device_value"),
    ("status listrik hari ini", "query_status"), 
    ("berapa suhu ruangan sekarang", "query_status"),
    ("cuaca di makassar", "get_weather"),
    ("putar lagu all too well", "play_song"),
    ("ada jadwal apa hari ini?", "get_schedule"),
]

ML_PIPE: Optional[Pipeline] = None
if TfidfVectorizer and LinearSVC and Pipeline:
    class TextNormalizer(BaseEstimator, TransformerMixin):
        def fit(self, X, y=None): return self
        def transform(self, X): return [normalize_text(x) for x in X]
    try:
        # --- PERUBAHAN DI SINI ---
        # Muat data dari file JSON
        with open('nlp_data.json', 'r', encoding='utf-8') as f:
            training_data = json.load(f)['intents']

        # Siapkan data untuk training
        X_train = [item['text'] for item in training_data]
        y_train = [item['intent'] for item in training_data]

        ML_PIPE = Pipeline([
            ("norm", TextNormalizer()), 
            ("tfidf", TfidfVectorizer(ngram_range=(1,2), min_df=1)), 
            ("svm", LinearSVC())
        ])
        ML_PIPE.fit(X_train, y_train) # Latih model dengan data baru
        _push_log("[NLP] ML pipeline initialized from nlp_data.json.")
    except Exception as e:
        ML_PIPE = None
        _push_log(f"[NLP] ML init failed: {e}")

def ml_intent(text: str, entities: List[Entity]) -> Optional[NLPUnderstanding]:
    if not ML_PIPE: return None
    try:
        # Dapatkan label intent yang diprediksi
        label = ML_PIPE.predict([text])[0]
        
        # Dapatkan skor mentah dari model untuk SEMUA kemungkinan intent
        scores = ML_PIPE.decision_function([text])[0]
        
        # Ubah skor menjadi probabilitas
        probabilities = softmax(scores)
        
        # Cari probabilitas tertinggi, yang sesuai dengan prediksi kita
        confidence = float(np.max(probabilities))
        
        return NLPUnderstanding(intent=label, confidence=confidence, entities=entities, source="ml", raw_text=text)
    except Exception:
        return None
    

def call_gpt(prompt: str) -> str:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key: 
        return ""
    try:
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        data = {
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": "Kamu adalah asisten rumah pintar. Jawab singkat dan aksiable."},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.2
        }
        r = requests.post(url, headers=headers, json=data, timeout=20)
        j = r.json()
        return j.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
    except Exception as e:
        _push_log(f"Error calling GPT: {e}")
        return ""


def gpt_intent(text: str, entities: List[Entity]) -> Optional[NLPUnderstanding]:
    """Fallback pakai GPT untuk tentukan intent."""
    possible_intents = [
        "turn_on_device", "turn_off_device", "set_device_value",
        "query_status", "get_weather", "play_song", "get_schedule"
    ]

    prompt = (
        f"Anda adalah asisten rumah pintar. "
        f"Berdasarkan perintah pengguna, tentukan niatnya dari daftar berikut: {possible_intents}. "
        f"Hanya kembalikan satu nama niat yang paling sesuai. Jangan jelaskan apa-apa.\n\n"
        f"Perintah Pengguna: \"{text}\"\n\n"
        f"Niat:"
    )

    try:
        intent_result = call_gpt(prompt)
        if intent_result and intent_result in possible_intents:
            return NLPUnderstanding(
                intent=intent_result,
                confidence=0.5,   # fallback → confidence lebih rendah
                entities=entities,
                source="gpt",
                raw_text=text
            )
        return None
    except Exception as e:
        _push_log(f"Error in gpt_intent: {e}")
        return None


def fuse_candidates(cands: List[NLPUnderstanding]) -> Optional[NLPUnderstanding]:
    """Ambil kandidat dengan confidence tertinggi."""
    if not cands:
        return None
    return max(cands, key=lambda c: c.confidence)


def split_multi_command(text: str) -> List[str]:
    """Pisahkan perintah majemuk seperti 'dan', 'lalu', dll."""
    return [
        p.strip()
        for p in re.split(r"\b(dan|lalu|kemudian|terus)\b", text, flags=re.I)
        if p.strip() and p.lower() not in ["dan", "lalu", "kemudian", "terus"]
    ]


class ElaraNLP:
    def __init__(self, state_manager=None, use_ml=True, use_gpt=True):
        self.state_manager = state_manager
        self.use_ml = use_ml
        self.use_gpt = use_gpt

    def understand(self, cmd: str, user_id: Optional[str] = None) -> Dict[str, Any]:
        # --- Step 0: Preprocessing ---
        cmd = cmd.strip()
        if not cmd:
            return {"intent": None, "entities": [], "confidence": 0.0, "source": "empty"}

        # --- Step 1: Extract Entities (rule + spacy + state) ---
        entities = []
        if self.state_manager:
            entities.extend(extract_entities(cmd, self.state_manager, user_id=user_id))
        entities.extend(extract_entities_spacy(cmd))
        entities = merge_entities(entities)

        # --- Step 2: Rule-based Detection ---
        rule = match_intent_rule_based(cmd)
        if rule:
            return {
                "intent": rule["intent"],
                "entities": entities,
                "confidence": rule.get("confidence", 0.85),
                "source": "rule",
            }

        # --- Step 3: ML Classifier ---
        if self.use_ml:
            ml_intent, ml_conf = predict_intent_ml(cmd)
            if ml_conf >= 0.7:  # ambang ML
                return {
                    "intent": ml_intent,
                    "entities": entities,
                    "confidence": ml_conf,
                    "source": "ml",
                }

        # --- Step 4: GPT Fallback ---
        if self.use_gpt:
            gpt_intent, gpt_entities = query_gpt_intent(cmd)
            return {
                "intent": gpt_intent,
                "entities": merge_entities(entities + gpt_entities),
                "confidence": 0.5,
                "source": "gpt",
            }

        # --- Step 5: Default (gagal semua) ---
        return {"intent": None, "entities": entities, "confidence": 0.0, "source": "unknown"}

import spacy

# Muat model sekali di awal
# nlp = spacy.load("id_core_news_sm")

def extract_entities_spacy(text: str):
    doc = nlp(text)
    entities = []
    # spaCy secara otomatis menemukan entitas
    for ent in doc.ents:
        # Contoh: GPE = Geo-Political Entity (Kota, Negara)
        if ent.label_ == "GPE":
            entities.append(Entity(type="location", value=ent.text))
    return entities

# Contoh penggunaan:
# entities = extract_entities_spacy("bagaimana cuaca di Kota Makassar besok?")
# Hasilnya akan mengenali "Kota Makassar" sebagai satu entitas lokasi.

# =======================================================
# Arsitektur Skill - Disederhanakan
# =======================================================
from typing import List, Dict, Optional

class Skill:
    """Base class untuk semua skill."""

    def get_intents(self) -> List[str]:
        """Daftar intent yang didukung skill ini."""
        return []

    def handle(self, nlu: "NLPUnderstanding") -> Optional[str]:
        """Menangani intent sesuai hasil NLU."""
        _push_log(f"[Skill] {self.__class__.__name__} belum mengimplementasikan handler.")
        return None


class SkillManager:
    def __init__(self):
        self.skills: List[Skill] = []
        self.intent_map: Dict[str, Skill] = {}
        _push_log("[SkillManager] Initialized.")

    def register(self, skill: Skill) -> None:
        """Register skill dan mapping intent-nya."""
        self.skills.append(skill)
        for intent in skill.get_intents():
            if intent in self.intent_map:
                _push_log(f"[SkillManager] Warning: intent '{intent}' sudah terdaftar, akan ditimpa.")
            self.intent_map[intent] = skill
        _push_log(f"[SkillManager] Registered {skill.__class__.__name__} untuk intents: {skill.get_intents()}")

    def unregister(self, skill: Skill) -> None:
        """Hapus skill dari manager."""
        if skill in self.skills:
            self.skills.remove(skill)
        for intent, s in list(self.intent_map.items()):
            if s is skill:
                del self.intent_map[intent]
        _push_log(f"[SkillManager] Unregistered {skill.__class__.__name__}")

    def list_intents(self) -> List[str]:
        """Kembalikan semua intent yang dikenal."""
        return list(self.intent_map.keys())

    def handle(self, nlu: "NLPUnderstanding") -> Optional[str]:
        """Dispatch ke skill sesuai intent dari NLU."""
        if not nlu or not nlu.intent:
            _push_log("[SkillManager] NLU kosong atau tidak ada intent.")
            return None

        skill_to_run = self.intent_map.get(nlu.intent)
        if skill_to_run:
            _push_log(f"[SkillManager] Dispatching ke {skill_to_run.__class__.__name__} untuk intent '{nlu.intent}'")
            return skill_to_run.handle(nlu)

        _push_log(f"[SkillManager] Tidak ada skill untuk intent '{nlu.intent}'")
        return None

# =======================================================
# Implementasi Skill - Dirombak Total
# =======================================================
def get_status_snapshot() -> Dict[str, Any]:
    day_index = datetime.now().day - 1
    kwh_today = power_daily_series[day_index] if 0 <= day_index < len(power_daily_series) else 0
    snapshot = devices.copy()
    snapshot.update({
        "suhu": current_suhu,
        "arus": current_arus,
        "kwhToday": round(kwh_today, 3),
        "rupiahToday": int(kwh_today * 1700),
        "logs": list(recent_logs),
    })
    return snapshot


def broadcast_status_update():
    if socketio:
        status_data = get_status_snapshot()
        socketio.emit('status_update', status_data)
        _push_log("[SocketIO] Broadcasting status update to all clients.")

# Helper untuk mencari entitas
def find_entity(entities: List[Entity], entity_type: str) -> Optional[Any]:
    for entity in entities:
        if entity.type == entity_type:
            return entity.value
    return None

class UniversalDeviceControlSkill(Skill):
    def __init__(self, state_manager, config=None):
        self.state_manager = state_manager
        self.config = config
        
        
    def handle(self, nlu: NLPUnderstanding, user_id="default") -> Optional[str]:
        device = find_entity(nlu.entities, "device")
        room = find_entity(nlu.entities, "room")
        number = find_entity(nlu.entities, "number")
        temp = find_entity(nlu.entities, "temperature")
        vol = find_entity(nlu.entities, "volume")
        ch = find_entity(nlu.entities, "channel")
        rel_temp = find_entity(nlu.entities, "relative_temperature")
        rel_vol = find_entity(nlu.entities, "relative_volume")

        # --- Klarifikasi kalau info kurang ---
        if not device and not room:
            return "Perangkat dan ruangan mana yang dimaksud?"
        if not device:
            self.state_manager.set_state("pending_command", {"nlu": nlu.__dict__, "timestamp": time.time()}, user_id)
            return f"Apa yang ingin dikontrol di {room}?"
        if not room:
            self.state_manager.set_state("pending_command", {"nlu": nlu.__dict__, "timestamp": time.time()}, user_id)
            return f"{device.capitalize()} di ruangan mana?"

        # --- Update memory ---
        self.state_manager.set_state("last_known_device", device, user_id)
        self.state_manager.set_state("last_known_room", room, user_id)

        # --- State validation ---
        dev_state = devices.get(device, {}).get(room, {})
        if nlu.intent in ["turn_on_device","lamp_on"] and dev_state.get("power"):
            return f"{device.capitalize()} di {room} sudah menyala."
        if nlu.intent in ["turn_off_device","lamp_off"] and not dev_state.get("power"):
            return f"{device.capitalize()} di {room} sudah mati."

        # --- Relative adjustment ---
        if rel_temp:
            dev_state["temp"] = max(16, min(30, dev_state.get("temp", 24) + rel_temp.value))
            return f"Suhu {device} di {room} diatur ke {dev_state['temp']}°C."
        if rel_vol:
            dev_state["volume"] = max(0, min(100, dev_state.get("volume", 50) + rel_vol.value))
            return f"Volume {device} di {room} diatur ke {dev_state['volume']}%."

        # --- Normal set commands ---
        if temp:
            dev_state["temp"] = temp.value
            return f"Suhu {device} di {room} diatur ke {temp.value}°C."
        if vol:
            dev_state["volume"] = vol.value
            return f"Volume {device} di {room} diatur ke {vol.value}%."
        if ch:
            dev_state["channel"] = ch.value
            return f"Channel {device} di {room} diatur ke {ch.value}."

        # --- On/Off ---
        if nlu.intent in ["turn_on_device","lamp_on"]:
            dev_state["power"] = True
            return f"{device.capitalize()} di {room} dinyalakan."
        if nlu.intent in ["turn_off_device","lamp_off"]:
            dev_state["power"] = False
            return f"{device.capitalize()} di {room} dimatikan."

        # --- Scenes ---
        if nlu.intent == "scene_sleep":
            for r in devices["lampu"]:
                devices["lampu"][r]["power"] = False
            devices["ac"]["kamar"]["temp"] = 23
            devices["pintu"]["depan"]["locked"] = True
            return "Mode tidur aktif: lampu dimatikan, AC kamar ke 23°C, pintu depan dikunci."

        if nlu.intent == "scene_energy_save":
            for r in devices["ac"]:
                devices["ac"][r]["power"] = False
            for r in devices["lampu"]:
                if r != "kamar":
                    devices["lampu"][r]["power"] = False
            return "Mode hemat energi aktif: AC mati, lampu non-kamar dimatikan."

        return None


def handle(self, nlu: NLPUnderstanding) -> Optional[str]:
    # --- Cek apakah ini adalah jawaban dari pertanyaan sebelumnya ---
    pending = self.state_manager.get_state("pending_command")
    if pending:
        # Hapus pending kalau sudah kadaluarsa
        if time.time() - pending.get("timestamp", 0) >= PENDING_COMMAND_TIMEOUT:
            self.state_manager.update_state("pending_command", None)
        else:
            room_from_text = find_entity(nlu.entities, "room")
            number_ent = find_entity(nlu.entities, "number")
            device_from_text = find_entity(nlu.entities, "device")

            # Jika user hanya menjawab nama ruangan
            if not device_from_text and room_from_text:
                original_nlu = NLPUnderstanding(**pending["nlu"])
                if not any(e.type == "room" for e in original_nlu.entities):
                    original_nlu.entities.append(Entity(type="room", value=room_from_text))
                self.state_manager.update_state("pending_command", None)  # hapus pending
                return self.handle(original_nlu)

            # Jika pending device adalah AC dan user hanya memberi angka → suhu
            if number_ent and pending.get("nlu", {}).get("intent") == "ac_set_temp":
                original_nlu = NLPUnderstanding(**pending["nlu"])
                if not any(e.type == "temperature" for e in original_nlu.entities):
                    original_nlu.entities.append(Entity(type="temperature", value=number_ent.value))
                self.state_manager.update_state("pending_command", None)
                return self.handle(original_nlu)

    # --- Ekstrak informasi dari NLU saat ini ---
    device = find_entity(nlu.entities, "device")
    room = find_entity(nlu.entities, "room")

    # --- LOGIKA KLARIFIKASI ---
    if not device and not room:
        return "Maaf, saya tidak mengerti perangkat dan ruangan mana yang dimaksud."

    if not device:
        # Ingat perintah ini sambil menunggu nama device
        self.state_manager.update_state("pending_command", {"nlu": nlu.__dict__, "timestamp": time.time()})
        return f"Apa yang ingin Anda kontrol di {room}?"

    if not room:
        # Ingat perintah ini sambil menunggu nama ruangan
        self.state_manager.update_state("pending_command", {"nlu": nlu.__dict__, "timestamp": time.time()})
        return f"{device.capitalize()} di ruangan mana yang ingin Anda kontrol?"

    # --- UPDATE CONTEXT MEMORY (HANYA JIKA SUDAH LENGKAP) ---
    self.state_manager.set_state("last_known_device", device)
    self.state_manager.set_state("last_known_room", room)
    _push_log(f"[Context] Memori diperbarui: device={device}, room={room}")

    # --- Lanjutkan ke eksekusi perintah ---
    # TODO: Publish ke MQTT atau panggil fungsi eksekusi command
    return f"Mengendalikan {device} di {room}"


class WeatherSkill(Skill):
    def get_intents(self) -> List[str]:
        return ["get_weather"]

    def handle(self, nlu: NLPUnderstanding) -> Optional[str]:
        city = find_entity(nlu.entities, "location") or "Makassar"
        try:
            info = get_weather(city)
            return f"Cuaca di {city}: {info}"
        except Exception as e:
            _push_log(f"[WeatherSkill] gagal ambil cuaca: {e}")
            return f"Maaf, cuaca untuk {city} tidak bisa diambil sekarang."


class CalendarSkill(Skill):
    def __init__(self):
        self.creds = None
        if not all([GoogleCredentials, InstalledAppFlow, build]):
            _push_log("[CalendarSkill] Google API libraries not installed. Skill disabled.")
            return
        
        SCOPES = ['https://www.googleapis.com/auth/calendar.readonly']
        if os.path.exists('token.json'):
            self.creds = GoogleCredentials.from_authorized_user_file('token.json', SCOPES)
        
        if not self.creds or not self.creds.valid:
            if self.creds and self.creds.expired and self.creds.refresh_token:
                try:
                    import google.auth.transport.requests
                    self.creds.refresh(google.auth.transport.requests.Request())
                except Exception:
                    self.run_oauth_flow(SCOPES)
            else:
                self.run_oauth_flow(SCOPES)
        
        if self.creds:
            with open('token.json', 'w') as token:
                token.write(self.creds.to_json())
            _push_log("[CalendarSkill] Ready.")

    def run_oauth_flow(self, scopes):
        _push_log("[CalendarSkill] OAuth token not found or invalid. Please authenticate in browser.")
        tg_notify("🤖 Elara Calendar: Perlu otentikasi. Silakan cek terminal server.")
        try:
            flow = InstalledAppFlow.from_client_secrets_file('credentials_oauth.json', scopes)
            self.creds = flow.run_local_server(port=0)
        except Exception as e:
            _push_log(f"[CalendarSkill] OAuth flow failed: {e}")
            self.creds = None
            
    def get_intents(self) -> List[str]:
        return ["get_schedule"]

def handle(self, nlu: NLPUnderstanding) -> Optional[str]:
    if not self.creds:
        return "Fitur kalender belum siap. Perlu otentikasi."
    
    try:
        # Gunakan zona waktu yang tepat, bukan hardcode
        local_tz = ZoneInfo("Asia/Makassar")

        service = build('calendar', 'v3', credentials=self.creds)
        now = datetime.utcnow().isoformat() + 'Z'  # 'Z' for UTC
        
        events_result = service.events().list(
            calendarId='primary', timeMin=now,
            maxResults=5, singleEvents=True, orderBy='startTime'
        ).execute()
        events = events_result.get('items', [])

        if not events:
            return "Tidak ada jadwal acara dalam waktu dekat."

        response = "Berikut 5 jadwal Anda berikutnya:\n"
        for event in events:
            summary = event.get('summary', '(Tanpa judul)')
            start_str = event['start'].get('dateTime', event['start'].get('date'))
            
            # Lewati jika event tidak punya waktu mulai
            if not start_str:
                continue
            
            # Logika untuk membedakan acara dengan waktu vs. acara seharian
            if 'T' in start_str:  # Ini adalah acara dengan waktu spesifik
                start_dt_utc = datetime.fromisoformat(start_str.replace('Z', '+00:00'))
                local_dt = start_dt_utc.astimezone(local_tz)
                time_format = local_dt.strftime('%d %b, %H:%M %Z')
            else:  # Ini adalah acara seharian
                time_format = datetime.strptime(start_str, '%Y-%m-%d').strftime('%d %b (Seharian)')
            
            response += f"\n- *{summary}* pada {time_format}"
            
        return response
    except Exception as e:
        _push_log(f"[CalendarSkill] Error fetching events: {e}")
        return "Gagal mengambil data jadwal."

class SpotifySkill(Skill):
    def __init__(self):
        self.sp = None
        if not all([spotipy, SpotifyOAuth]):
            _push_log("[SpotifySkill] Spotipy library not installed. Skill disabled.")
            return

        try:
            self.sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
                scope="user-modify-playback-state,user-read-playback-state,user-read-currently-playing",
                open_browser=False
            ))
            if not self.sp.auth_manager.get_cached_token():
                auth_url = self.sp.auth_manager.get_authorize_url()
                _push_log(f"[SpotifySkill] Please navigate to this URL to authenticate: {auth_url}")
                tg_notify(f"🤖 Elara Spotify: Perlu otentikasi. Silakan buka URL di terminal server dan paste URL callback-nya.")
            else:
                self.sp.devices()
                _push_log("[SpotifySkill] Ready.")
        except Exception as e:
            _push_log(f"[SpotifySkill] Authentication failed: {e}. Check credentials and Redirect URI.")
            self.sp = None

    def get_intents(self) -> List[str]:
        return ["play_song", "pause_music", "resume_music", "next_track"]
def extract_entities(text: str, state_manager: StateManager, user_id: str = "default") -> List[Entity]:
    ents: List[Entity] = []
    t = text.lower()

    def _add_unique(entity: Entity):
        if not any(e.type == entity.type and e.value == entity.value for e in ents):
            ents.append(entity)

    # --- Device ---
    all_devices = list(device_config.get("topics", {}).keys())
    if all_devices:
        pattern = r"\b(" + "|".join(map(re.escape, all_devices)) + r")\b"
        for m in re.finditer(pattern, t):
            _add_unique(Entity(type="device", value=m.group(1), span=m.span()))

    # --- Room ---
    all_rooms = [r for r in device_config.get("rooms", []) if r != "umum"]
    if all_rooms:
        pattern = r"\b(" + "|".join(map(re.escape, all_rooms)) + r")\b"
        for m in re.finditer(pattern, t):
            _add_unique(Entity(type="room", value=m.group(1), span=m.span()))

    # --- Memory context (read-only) ---
    if not any(e.type == "device" for e in ents):
        last_dev = state_manager.get_state("last_known_device", user_id=user_id)
        if last_dev:
            _add_unique(Entity(type="device", value=last_dev))
            _push_log(f"[Context] gunakan device dari memori: {last_dev}")

    if not any(e.type == "room" for e in ents):
        last_room = state_manager.get_state("last_known_room", user_id=user_id)
        if last_room:
            _add_unique(Entity(type="room", value=last_room))
            _push_log(f"[Context] gunakan room dari memori: {last_room}")

    # --- Numbers (absolute & relative) ---
    for m in re.finditer(r"([-+]?\d{1,3})", t):
        val = int(m.group(1))
        ctx = t[max(0, m.start()-15):m.end()+15]

        if re.search(r"(c|°c|derajat|suhu)", ctx):
            typ = "temperature"
        elif re.search(r"(volume|vol)", ctx):
            typ = "volume"
        elif re.search(r"(channel|ch|chnl)", ctx):
            typ = "channel"
        else:
            typ = "number"

        _add_unique(Entity(type=typ, value=val, span=m.span()))

    # --- Relative adjustment ---
    rel = re.search(r"(naikkan|turunkan|lebih|kurangi|tambah)\s+(\d+)", t)
    if rel:
        amt = int(rel.group(2))
        action = rel.group(1)
        last_dev = state_manager.get_state("last_known_device", user_id=user_id)
        if last_dev:
            typ = "temperature" if last_dev == "ac" else "volume" if last_dev == "speaker" else "number"
            _add_unique(Entity(type=f"relative_{typ}", value=amt if "naik" in action or "tambah" in action else -amt))

    return ents

# =======================================================
# execute_command (Dispatcher Utama) - DIROMBAK TOTAL
# =======================================================
def execute_command(command: str, user_id: str = "default", source: str = "unknown") -> str:
    nlu_list = NLP.understand(command, user_id=user_id)
    if not nlu_list:
        return "Maaf, saya tidak mengerti perintah Anda."

    responses = []
    for nlu in nlu_list:
        res = skill_manager.handle(nlu)
        if res:
            responses.append(res)
        else:
            # Fallback untuk perintah yang tidak bisa dieksekusi oleh skill manapun
            responses.append(f"Aksi untuk '{nlu.raw_text}' tidak dapat dilakukan.")

    # Hindari mengembalikan string kosong jika semua perintah gagal
    if not responses:
        return "Tidak ada aksi yang berhasil dijalankan dari perintah Anda."

    return " • ".join(responses)

# ------------------------------
# MQTT
# ------------------------------
mqtt_client = None
if mqtt:
    try:
        mqtt_client = mqtt.Client(CallbackAPIVersion.VERSION2)
        _mqtt_host = os.getenv("MQTT_HOST", MQTT_HOST)
        mqtt_client.connect(_mqtt_host, MQTT_PORT, 60)
        mqtt_client.loop_start()
        _push_log('[MQTT] Connected')
    except Exception as e:
        mqtt_client = None
        _push_log(f'[MQTT] Disabled: {e}')
else:
    _push_log('[MQTT] Library not installed; MQTT disabled')

def mqtt_publish(topic: str, payload: str):
    _push_log(f"[MQTT] Publishing to '{topic}': {payload}")
    if mqtt_client:
        try:
            mqtt_client.publish(topic, payload)
        except Exception as e:
            _push_log(f'[MQTT] publish failed: {e}')

# ------------------------------
# AlertManager (Tetap Sama)
# ------------------------------
class AlertManager:
    def __init__(self, mqtt_client, config: Dict):
        self.mqtt_client = mqtt_client
        self.config = config
        self.threshold_arus = float(os.getenv("THRESHOLD_ARUS", 6.0))
        self.threshold_suhu = float(os.getenv("THRESHOLD_SUHU", 32.0))
        self.aktifkan_hemat_energi = False
        self._arus_terakhir = 0.0
        self._suhu_terakhir = 0.0
        self._waktu_terakhir_aman = time.time()
        self._ac_otomatis_aktif = False

    def hemat_energi_otomatis(self):
        tg_notify("⚠️ Mode Hemat Energi AKTIF: Arus dan suhu tinggi terdeteksi.")
        # Matikan semua lampu dan AC di semua ruangan
        for room in self.config.get("rooms", []):
            if "lampu" in self.config.get("topics", {}):
                mqtt_publish(f"{self.config['topics']['lampu']}/{room}", "mati")
            if "ac" in self.config.get("topics", {}):
                mqtt_publish(f"{self.config['topics']['ac']}/{room}", "mati")
        self.aktifkan_hemat_energi = True

    def recovery_energi_otomatis(self):
        tg_notify("✅ Mode Hemat Energi DINONAKTIFKAN: Arus dan suhu kembali normal.")
        self.aktifkan_hemat_energi = False
        if self._ac_otomatis_aktif:
            # Matikan AC yang tadi dinyalakan otomatis
            for room in self.config.get("rooms", []):
                 if "ac" in self.config.get("topics", {}):
                    mqtt_publish(f"{self.config['topics']['ac']}/{room}", "mati")
            self._ac_otomatis_aktif = False

    def handle_mqtt_message(self, topic, message):
        try:
            if topic == TOPIK_ARUS:
                arus = float(message); self._arus_terakhir = arus
                if arus > self.threshold_arus: tg_notify(f"⚡ Arus tinggi: {arus}A!")
            elif topic == TOPIK_SUHU:
                suhu = float(message); self._suhu_terakhir = suhu
                if suhu > self.threshold_suhu:
                    tg_notify(f"🌡️ Suhu tinggi: {suhu}°C")
                    if not self._ac_otomatis_aktif:
                        self._ac_otomatis_aktif = True
                        # Nyalakan AC di semua ruangan
                        for room in self.config.get("rooms", []):
                            if "ac" in self.config.get("topics", {}):
                                temp = self.config.get("defaults", {}).get("ac_temp", 24)
                                mqtt_publish(f"{self.config['topics']['ac']}/{room}", f"nyalakan {temp}")
                        tg_notify(f"🌬️ AC otomatis dinyalakan pada suhu {temp}°C.")
            elif topic == TOPIK_SENSOR_HUJAN:
                if str(message).lower() in ["hujan","ya","true"]: tg_notify("🌧️ Hujan terdeteksi di luar. Pastikan jendela tertutup.")
            self._cek_hemat_energi()
        except ValueError: _push_log(f"Pesan sensor tidak valid: {message}")

    def _cek_hemat_energi(self):
        arus = self._arus_terakhir; suhu = self._suhu_terakhir
        if arus > self.threshold_arus and suhu > self.threshold_suhu and not self.aktifkan_hemat_energi: self.hemat_energi_otomatis()
        elif self.aktifkan_hemat_energi and arus <= self.threshold_arus and suhu <= self.threshold_suhu:
            if time.time() - self._waktu_terakhir_aman > 120: self.recovery_energi_otomatis()
        elif arus <= self.threshold_arus and suhu <= self.threshold_suhu: self._waktu_terakhir_aman = time.time()

alert_manager = None # Akan diinisialisasi di main()

# MQTT callbacks (Tetap Sama)
if mqtt_client:
    def _on_connect(client, userdata, flags, rc, properties=None):
        _push_log(f"[MQTT] Connected RC={rc}")
        client.subscribe([(TOPIK_ARUS, 0), (TOPIK_SUHU, 0), (TOPIK_SENSOR_HUJAN, 0)])

    def _on_message(client, userdata, msg):
        global current_arus, current_suhu, power_daily_series
        try:
            payload = msg.payload.decode('utf-8', errors='ignore')
            topic = msg.topic
            day_index = datetime.now().day - 1

            if topic == TOPIK_ARUS:
                current_arus = float(payload)
                power_watt = 220 * current_arus
                kwh_per_second = power_watt / (1000 * 3600)
                if 0 <= day_index < len(power_daily_series):
                    power_daily_series[day_index] += kwh_per_second
            elif topic == TOPIK_SUHU:
                current_suhu = float(payload)

            if alert_manager:
                alert_manager.handle_mqtt_message(topic, payload)

            log_event("mqtt_msg", suhu=current_suhu, arus=current_arus, raw=payload, source=topic)
            broadcast_status_update() # Panggil update setelah data sensor masuk
            
        except ValueError:
            _push_log(f"[MQTT] Invalid message on topic {topic}: {payload}")
        except Exception as e:
            _push_log(f"[MQTT] Error in on_message: {e}")

    mqtt_client.on_connect = _on_connect
    mqtt_client.on_message = _on_message

# ------------------------------
# Voice & Remote Desktop (Tetap Sama)
# ------------------------------
recognizer = sr.Recognizer() if sr else None
def listen():
    if not recognizer or not sr: log.debug("listen skipped (speech_recognition not available)"); return ""
    with sr.Microphone() as source:
        log.info("Silakan mulai berbicara..."); recognizer.adjust_for_ambient_noise(source); audio_data = recognizer.listen(source)
        try: text = recognizer.recognize_google(audio_data, language="id-ID"); log.info(f"Anda berkata: {text}"); return text
        except sr.UnknownValueError: log.info("Maaf, tidak bisa mengenali suara Anda."); return ""
        except sr.RequestError: log.info("Maaf, terjadi kesalahan pada layanan pengenalan suara."); return ""
def ngomong(teks: str):
    if not gTTS or not pygame: _push_log("ngomong skipped (gTTS/pygame not available)"); return
    try:
        bahasa = "id"; temp_dir = os.environ.get("TEMP", "/tmp"); path = os.path.join(temp_dir, "elara_tts.mp3"); suara = gTTS(text=teks, lang=bahasa, slow=False); suara.save(path)
        try: pygame.mixer.init()
        except Exception: pass
        pygame.mixer.music.load(path); pygame.mixer.music.set_volume(1.0); pygame.mixer.music.play()
        while pygame.mixer.music.get_busy(): pygame.time.delay(100)
    except Exception as e: _push_log(f"ngomong error: {e}")
def voice_to_action():
    suara = listen()
    if not suara: return
    # The 'source' argument might not be defined in your execute_command call signature
    # I am removing it for this example, but you may need to adjust your execute_command function
    response = execute_command(suara, user_id="voice_user") 
    ngomong(response)

# VVV ADD THIS FUNCTION VVV
def start_voice_loop():
    """A continuous loop to listen for voice commands."""
    _push_log("Voice recognition loop started.")
    while True:
        voice_to_action()

async def websocket_handler(websocket, path):
    try:
        with mss.mss() as sct:
            monitor = sct.monitors[1]
            while True:
                screenshot = sct.grab(monitor)
                curr_frame = Image.frombytes("RGB", screenshot.size, screenshot.rgb)
                buf = io.BytesIO()
                curr_frame.save(buf, format="JPEG", quality=60, optimize=True)
                img_str = base64.b64encode(buf.getvalue()).decode('utf-8')
                await websocket.send(img_str)
                await asyncio.sleep(0.1)
    except Exception as e:
        _push_log(f"websocket handler error: {e}")

async def start_websocket_server_async():
    if not websockets: return
    async with websockets.serve(websocket_handler, "0.0.0.0", 8765):
        _push_log("WebSocket server running on port 8765")
        await asyncio.Future()

def start_websocket_server():
    if not websockets: _push_log("Websocket server disabled (library not installed)"); return
    threading.Thread(target=lambda: asyncio.run(start_websocket_server_async()), daemon=True).start()


# ------------------------------
# Weather & Telegram (Sedikit Disesuaikan)
# ------------------------------
def get_weather(city: str):
    if not WEATHER_API_KEY: return "API key cuaca tidak diset."
    try:
        r = requests.get(f"http://api.weatherapi.com/v1/current.json?key={WEATHER_API_KEY}&q={city}&lang=id", timeout=10)
        r.raise_for_status()
        data = r.json()
        return f"Saat ini suhu di {city} adalah {data['current']['temp_c']}°C dengan kondisi {data['current']['condition']['text']}."
    except Exception as e:
        _push_log(f"get_weather error: {e}")
        return "Maaf, saya tidak bisa mengambil data cuaca saat ini."

bot = None
_bot_thread = None
def tg_notify(text: str):
    if not telebot or not BOT_TOKEN or not TG_ALLOWED_USER:
        _push_log(f"[TG] (skip) {text}")
        return
    try:
        if bot:
            bot.send_message(TG_ALLOWED_USER, text, parse_mode='Markdown')
    except Exception as e:
        _push_log(f"[TG] send failed: {e}")

def _start_telebot():
    global bot
    if not telebot or not BOT_TOKEN: _push_log("Telegram bot disabled (no telebot/BOT_TOKEN)."); return
    try: bot = telebot.TeleBot(BOT_TOKEN); AUTHORIZED_USERS = set([int(os.getenv("TG_ALLOWED_USER", "0"))]) if os.getenv("TG_ALLOWED_USER") else set()
    except Exception as e: _push_log(f"[TG] init failed: {e}"); return
    
    @bot.message_handler(commands=['start'])
    def handle_start(message): bot.reply_to(message, "👋 Halo, Elara siap!")
    
    @bot.message_handler(func=lambda message: True)
    def handle_message(message):
        text = (message.text or "").strip()
        if not text: bot.reply_to(message, "Perintah kosong."); return
        
        bot.reply_to(message, f"Perintah '{text}' sedang diproses...")
        try:
            res = execute_command(text, source="telegram")
            bot.send_message(message.chat.id, f"{res}")
        except Exception as e: bot.reply_to(message, f"⚠️ Gagal menjalankan perintah: {e}")
    
    try: bot.infinity_polling(skip_pending=True, timeout=30)
    except Exception as e: _push_log(f"[TG] polling error: {e}")

def start_telegram_bot_async():
    global _bot_thread
    if _bot_thread and _bot_thread.is_alive(): return
    _bot_thread = threading.Thread(target=_start_telebot, daemon=True); _bot_thread.start()

# ------------------------------
# Flask Routes (Disesuaikan)
# ------------------------------
app: Optional[Flask] = None
socketio: Optional[SocketIO] = None
jwt: Optional[JWTManager] = None

if Flask:
    app = Flask(__name__, static_folder='static', template_folder='templates')
    if SocketIO:
        socketio = SocketIO(app, cors_allowed_origins='*')
    if JWTManager:
        app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY", "super-secret-key-change-me")
        jwt = JWTManager(app)

    @app.route('/')
    def index():
        try: return render_template('index.html', status=get_status_snapshot())
        except Exception: return f"<h1>Elara Assistant</h1><pre>{json.dumps(get_status_snapshot(), indent=2)}</pre>", 200

    # --- PERBAIKAN: Tambah endpoint login ---
    @app.route('/api/login', methods=['POST'])
    def api_login():
        data = request.get_json()
        email = data.get('email', None)
        password = data.get('password', None)

        # Ganti ini dengan validasi database yang sesungguhnya
        if email != 'admin@elara.com' or password != 'admin123':
            return jsonify({"message": "Email atau password salah"}), 401

        access_token = create_access_token(identity=email)
        return jsonify(access_token=access_token)

    @app.route('/api/status')
    @jwt_required()
    def api_status(): return jsonify(get_status_snapshot())

    @app.route('/api/control', methods=['POST'])
    @jwt_required()
    def api_control():
        payload = request.get_json(force=True, silent=True) or {}; cmd = (payload.get('command') or '').strip()
        if not cmd: return jsonify({'status':'error','message':'Perintah kosong'}), 400
        response_message = execute_command(cmd, source="api"); return jsonify({'status': 'success', 'message': response_message})
    
    @app.route('/api/devices')
    @jwt_required()
    def get_devices():
        return jsonify(devices)

    if socketio:
        @socketio.on('connect')
        def handle_connect(): _push_log("Client connected via SocketIO."); emit('status', {'message': 'Connected to Elara'})
        
        @socketio.on('send_command')
        def socket_handle_command(data):
            command_text = (data or {}).get('command', ''); 
            if command_text: res = execute_command(command_text, source="socketio"); emit('command_response', {'status': 'Executed', 'message': res})
            else: emit('command_response', {'status': 'Invalid command'})
            
def notifikasi_startup():
    """Sends a notification when the application starts."""
    startup_message = f"🤖 Elara Assistant is online and ready. (Started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')})"
    _push_log(startup_message)
    tg_notify(startup_message)
# =======================================================
# Variabel Global untuk Komponen Inti
# =======================================================
NLP: Optional[ElaraNLP] = None
state_manager: Optional[StateManager] = None
skill_manager: Optional[SkillManager] = None
device_config: Dict = {}
devices: Dict = {}
alert_manager: Optional[AlertManager] = None
spotify: Optional[SpotifySkill] = None

def main():
    global NLP, state_manager, skill_manager, device_config, alert_manager, app, socketio, bot, devices, spotify

    _push_log("Starting Elara Smart Home Assistant...")
    
    # BAGIAN 1: Konfigurasi didefinisikan terlebih dahulu
    device_config = {
        "rooms": ["umum", "kamar", "ruang tamu", "dapur", "garasi", "teras", "kantor"],
        "topics": {
            "lampu": os.getenv("TOPIK_LAMPU", "rumah/lampu"),
            "ac": os.getenv("TOPIK_AC", "rumah/ac"),
            "tv": os.getenv("TOPIK_TV", "rumah/tv"),
            "speaker": os.getenv("TOPIK_SPEAKER", "rumah/speaker"),
            "pintu": os.getenv("TOPIK_PINTU", "rumah/pintu"),
            "gorden": os.getenv("TOPIK_GORDEN", "rumah/gorden"),
            "cctv": os.getenv("TOPIK_CCTV", "rumah/cctv")
        },
        "defaults": {
            "ac_temp": 24,
            "speaker_volume": 50,
            "tv_channel": 1
        }
    }
    
    # --- PERBAIKAN: Inisialisasi 'devices' dipindahkan ke sini ---
    devices = {
        "lampu": {}, "ac": {}, "tv": {}, "speaker": {}, "pintu": {}, "gorden": {}, "cctv": {}
    }
    for room in device_config["rooms"]:
        if room == "umum": continue
        devices["lampu"][room] = {"power": False, "brightness": 70}
        devices["ac"][room] = {"power": False, "temp": device_config["defaults"]["ac_temp"]}
        devices["tv"][room] = {"power": False, "channel": device_config["defaults"]["tv_channel"]}
        devices["speaker"][room] = {"power": False, "volume": device_config["defaults"]["speaker_volume"]}
        devices["pintu"][room] = {"locked": True}
        devices["gorden"][room] = {"open": False}
        devices["cctv"][room] = {"active": True}

    # BAGIAN 2: Inisialisasi Komponen Inti
    NLP = ElaraNLP()
    state_manager = StateManager()
    skill_manager = SkillManager()
    alert_manager = AlertManager(mqtt_client, config=device_config)

    # BAGIAN 3: Registrasi Semua Skill
    _push_log("Registering all skills...")
    skill_manager.register(UniversalDeviceControlSkill(state_manager, config=device_config))
    skill_manager.register(WeatherSkill())
    
    if all([GoogleCredentials, InstalledAppFlow, build]):
        skill_manager.register(CalendarSkill())
    if all([spotipy, SpotifyOAuth]):
        spotify = SpotifySkill()
        skill_manager.register(spotify)
        
    _push_log("All skills registered.")

    # BAGIAN 4: Menjalankan service background
    start_telegram_bot_async()
    start_websocket_server()
    if sr:
        threading.Thread(target=start_voice_loop, daemon=True).start()

    notifikasi_startup()

    # BAGIAN 5: Menjalankan Server Utama
    if app and socketio:
        @app.route('/callback')
        def callback():
            code = request.args.get('code')
            if code and spotify and spotify.sp and spotify.sp.auth_manager:
                spotify.sp.auth_manager.get_access_token(code, as_dict=False) 
                _push_log("[SpotifySkill] OAuth token received and cached.")
                return "Otentikasi Spotify berhasil! Anda bisa menutup tab ini."
            return "Callback diterima. Anda bisa menutup tab ini."
            
        _push_log(f"Starting Flask server on port {PORT}...")
        socketio.run(app, host="0.0.0.0", port=PORT, allow_unsafe_werkzeug=True)
    elif app:
        _push_log(f"Starting Flask server on port {PORT}...")
        app.run(host="0.0.0.0", port=PORT)
    else:
        _push_log("Flask not available. Running in console mode.")
        while True:
            cmd = input("Elara> ")
            if cmd.lower() in ["exit", "quit"]:
                break
            print(execute_command(cmd, source="console"))

if __name__ == "__main__":
    main()