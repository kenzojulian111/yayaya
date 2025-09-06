import os
import logging
import telebot
import paho.mqtt.client as mqtt

# --- Logging ---
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("Elara")

# --- Telegram ---
TELEGRAM_API_KEY = "8375880744:AAEUKOuoZ4bn6kPSsDQRZ1P0YcSb5uqKzEk"
bot = telebot.TeleBot(TELEGRAM_API_KEY)

AUTHORIZED_USERS = [123456789, 987654321]


# --- MQTT ---
MQTT_BROKER = os.getenv("MQTT_BROKER", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", 1883))
mqtt_client = mqtt.Client()

def kirim_notif_telegram(pesan):
    try:
        bot.send_message(AUTHORIZED_USERS[0], pesan)  # default kirim ke user pertama
    except Exception as e:
        logger.error(f"Error kirim ke Telegram: {e}")

def notifikasi_startup():
    try:
        kirim_notif_telegram("✅ Asisten rumah pintar sudah AKTIF di server Linux.")
        mqtt_client.publish("rumah/system/status", "asisten_aktif")
        logger.info("📡 Notifikasi startup berhasil dikirim.")
    except Exception as e:
        logger.error(f"❌ Gagal kirim notifikasi startup: {e}")

# --- MQTT Callback ---
def on_connect(client, userdata, flags, rc):
    logger.info(f"MQTT terhubung ke {MQTT_BROKER}:{MQTT_PORT} (RC={rc})")
    client.subscribe("rumah/listrik/#")

def on_message(client, userdata, msg):
    pesan = msg.payload.decode()
    topik = msg.topic
    logger.info(f"[MQTT] {topik}: {pesan}")

    if topik == "rumah/listrik/arus":
        arus = float(pesan)
        kirim_notif_telegram(f"⚡ Arus sekarang {arus} A")
        if arus > 5.0:
            kirim_notif_telegram(f"⚠️ Arus tinggi: {arus}A!")

    elif topik == "rumah/listrik/daya":
        daya = float(pesan)
        kirim_notif_telegram(f"🔌 Daya sekarang {daya} watt")

# --- Jalankan MQTT ---
mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message
mqtt_client.connect(MQTT_BROKER, MQTT_PORT, 60)

# --- Telegram handler contoh ---
@bot.message_handler(commands=['start'])
def handle_start(message):
    bot.reply_to(message, "👋 Halo, sistem Elara sudah aktif!")

# --- Main ---
if __name__ == "__main__":
    notifikasi_startup()
    mqtt_client.loop_start()
    logger.info("🔥 Elara siap jalan!")
    bot.polling(none_stop=True)