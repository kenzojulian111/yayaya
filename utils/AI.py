# utils/AI.py

import requests
import logging

logger = logging.getLogger("AI")
if not logger.handlers:  # Biar nggak double handler kalau diimport berkali-kali
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)

def _make_ai_request(url, headers, payload, model_name):
    """Helper function to make API requests to AI models."""
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=15)
        response.raise_for_status()
        result = response.json()

        # Parsing GPT
        if model_name.startswith("gpt"):
            choices = result.get("choices", [])
            if choices and "message" in choices[0]:
                return choices[0]["message"].get("content", "").strip()
            logger.error(f"Unexpected GPT response: {result}")
            return "Failed to parse GPT response."

        # Parsing Gemini
        elif model_name.startswith("gemini"):
            candidates = result.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts:
                    return parts[0].get("text", "").strip()
            logger.error(f"Unexpected Gemini response: {result}")
            return "Failed to parse Gemini response."

        else:
            logger.error(f"Model '{model_name}' not supported in _make_ai_request.")
            return f"Model '{model_name}' tidak didukung."

    except requests.exceptions.Timeout:
        logger.error(f"{model_name} API request timed out.")
        return f"Permintaan ke {model_name} timeout."
    except requests.exceptions.RequestException as e:
        logger.error(f"Error during {model_name} API request: {e}")
        return f"Terjadi masalah komunikasi dengan {model_name}: {e}"
    except Exception as e:
        logger.error(f"Unexpected error during {model_name} API request: {e}")
        return f"Kesalahan tak terduga saat menghubungi {model_name}: {e}"

def chat_with_gpt(prompt, api_key):
    """Sends a chat request to the GPT-3.5-turbo model."""
    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"
    }
    payload = {
        "model": "gpt-3.5-turbo",
        "messages": [
            {
                "role": "system",
                "content": (
                    "Kamu adalah asisten rumah pintar bernama Elara. "
                    "Tugasmu adalah membantu menjalankan perintah seperti membuka aplikasi, "
                    "mengendalikan lampu, AC, laptop, atau memberi informasi cuaca. Jawab singkat dan jelas."
                )
            },
            {"role": "user", "content": prompt}
        ]
    }
    return _make_ai_request(url, headers, payload, "gpt-3.5-turbo")

def chat_with_gemini(prompt, api_key):
    """Sends a chat request to the Gemini-pro model."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent?key={api_key}"
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [{"text": prompt}]}]
    }
    return _make_ai_request(url, headers, payload, "gemini-pro")