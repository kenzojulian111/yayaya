# routes/flask_n8n_data.py
from flask import Blueprint, request, jsonify
import requests
import os
import logging

from utils.command_manager import match_command
from utils.executor import execute_command  # Kalau execute_command di sini

logger = logging.getLogger(__name__)
n8n_bp = Blueprint("n8n_bp", __name__)

# ====== Endpoint menerima data dari n8n ======
@n8n_bp.route("/n8n/webhook", methods=["POST"])
def n8n_webhook():
    try:
        data = request.json or {}
        logger.info(f"Data diterima dari n8n: {data}")

        # Kalau ada command
        command_text = data.get("command")
        if command_text:
            logger.info(f"Menjalankan perintah dari n8n: {command_text}")
            cmd_config = match_command(command_text)
            if cmd_config:
                cmd_config["action"]()
                response_msg = cmd_config["response"]
                return jsonify({
                    "status": "success",
                    "message": f"Command '{command_text}' dijalankan",
                    "response": response_msg
                }), 200
            else:
                return jsonify({
                    "status": "error",
                    "message": f"Perintah '{command_text}' tidak dikenali"
                }), 400

        return jsonify({"status": "success", "message": "Data diterima", "data": data}), 200

    except Exception as e:
        logger.error(f"Error memproses data dari n8n: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


# ====== Endpoint kirim data ke n8n ======
@n8n_bp.route("/n8n/send", methods=["POST"])
def n8n_send():
    try:
        payload = request.json or {}
        n8n_url = os.getenv("N8N_WEBHOOK_URL")  # Set di .env

        if not n8n_url:
            return jsonify({
                "status": "error",
                "message": "N8N_WEBHOOK_URL belum di-set"
            }), 400

        logger.info(f"Mengirim data ke n8n: {payload}")
        r = requests.post(n8n_url, json=payload)

        try:
            resp_data = r.json()
        except Exception:
            resp_data = r.text

        return jsonify({
            "status": r.status_code,
            "response": resp_data
        }), r.status_code

    except Exception as e:
        logger.error(f"Error mengirim data ke n8n: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500
