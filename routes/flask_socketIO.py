# routes/flask_socketIO.py (snippet top)
from flask import Blueprint
from flask_socketio import emit
from main import socketio, logger  # careful with circular imports
import pyautogui
from io import BytesIO
import base64
from utils.command_manager import CommandManager

bp = Blueprint("socketio_bp", __name__)
cm = CommandManager()

@socketio.on('connect')
def handle_connect():
    logger.info("Client connected via SocketIO.")
    emit('status', {'message': 'Connected to server'})

@socketio.on('start_screen_share')
def handle_screen_share():
    while True:
        screenshot = pyautogui.screenshot()
        img_byte_array = BytesIO()
        screenshot.save(img_byte_array, format='PNG')
        img_base64 = base64.b64encode(img_byte_array.getvalue()).decode('utf-8')
        emit('screen_data', img_base64, broadcast=True)
        socketio.sleep(0.1)

@socketio.on('send_command')
def socket_handle_command(data):
    command_text = data.get('command', '')
    if command_text:
        execute_command(command_text)  # Assuming execute_command is defined elsewhere
        emit('command_response', {'status': 'Executed'})
    else:
        emit('command_response', {'status': 'Invalid command'})

def socket_command_handler(data):
    text = data.get('text', '')
    cmd_config = cm.match_command(text)  # Assuming cm is defined elsewhere
    
    if cmd_config and 'action' in cmd_config:
        try:
            cmd_config['action']()
        except Exception as e:
            logger.error(f"Error executing command action: {e}")
            emit('response', {'status': 'error', 'message': f'Gagal menjalankan aksi: {e}'})
            return
        emit('response', {'status': 'success', 'message': cmd_config['response']})
    else:
        emit('response', {'status': 'error', 'message': 'Perintah tidak dikenal'})
