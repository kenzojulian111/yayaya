# utils/remote_desktop.py (snippet)

import asyncio
import base64
from io import BytesIO
from PIL import Image, ImageChops
import mss
import logging

logger = logging.getLogger("RemoteDesktop")
websocket_running = False

async def stream_screen(websocket, path):
    try:
        with mss.mss() as sct:
            monitor = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
            prev_frame = None
            while True:
                screenshot = sct.grab(monitor)
                curr_frame = Image.frombytes('RGB', screenshot.size, screenshot.rgb)

                if prev_frame:
                    delta = ImageChops.difference(curr_frame, prev_frame)
                else:
                    delta = curr_frame

                buffer = BytesIO()
                delta.save(buffer, format="JPEG", quality=50, optimize=True)
                img_str = base64.b64encode(buffer.getvalue()).decode("utf-8")
                await websocket.send(img_str)
                prev_frame = curr_frame.copy()
                await asyncio.sleep(0.1)
    except Exception as e:
        logger.error(f"stream_screen error: {e}")
