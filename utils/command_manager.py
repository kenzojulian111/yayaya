import os
import re
import webbrowser
import requests
import logging

logger = logging.getLogger("CommandManager")
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)

class CommandManager:
    def __init__(self):
        self.commands = self.load_commands()
    
    def load_commands(self):
        return {
            'buka_browser': {
                'patterns': [r'\bbuka browser\b', r'\bakses internet\b'],
                'action': self.open_browser,
                'response': 'Membuka browser.'
            }
        }
    
    def add_command(self, name, patterns, action, response):
        """Tambah command baru secara dinamis."""
        self.commands[name] = {
            'patterns': patterns,
            'action': action,
            'response': response
        }
        logger.info(f"Command '{name}' ditambahkan.")

    def open_browser(self):
        webbrowser.open("https://google.com")
    
    def match_command(self, text):
        """Cocokkan input user dengan command yang ada."""
        for config in self.commands.values():
            for pattern in config['patterns']:
                if re.search(pattern, text.lower()):
                    logger.debug(f"Match found for pattern: {pattern}")
                    return config
        return None

def get_weather(city):
    """Ambil info cuaca dari WeatherAPI."""
    api_key = os.getenv("WEATHER_API_KEY")
    if not api_key:
        logger.error("WEATHER_API_KEY tidak ditemukan di environment variable.")
        return "API key cuaca tidak diset."

    base_url = "http://api.weatherapi.com/v1/current.json"
    params = {
        "key": api_key,
        "q": city,
        "lang": "id"
    }
    
    try:
        response = requests.get(base_url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        suhu = data["current"]["temp_c"]
        deskripsi = data["current"]["condition"]["text"]
        return f"Saat ini suhu di {city} adalah {suhu}°C dengan kondisi {deskripsi}."
    except requests.exceptions.RequestException as e:
        logger.error(f"Error saat ambil data cuaca: {e}")
        return "Maaf, saya tidak bisa mengambil data cuaca saat ini."