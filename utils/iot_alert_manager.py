import time
import re
import logging
from utils.telegram_bot import kirim_notif_telegram

logger = logging.getLogger("AlertManager")

class AlertManager:
    def __init__(self, mqtt_client, kota='makassar', topik_ac="rumah/ac/kamar", topik_lampu="rumah/lampu/kamar"):
        self.mqtt_client = mqtt_client
        self.kota = kota
        self.threshold_arus = 6.0
        self.threshold_suhu = 32.0
        self.aktifkan_hemat_energi = False
        self._arus_terakhir = 0
        self._suhu_terakhir = 0
        self._waktu_terakhir_aman = time.time()
        self._ac_otomatis_aktif = False
        self.TOPIK_AC = topik_ac
        self.TOPIK_LAMPU = topik_lampu

    def hemat_energi_otomatis(self):
        kirim_notif_telegram("⚠️ Mode Hemat Energi AKTIF: Arus dan suhu tinggi terdeteksi.")
        self.mqtt_client.publish(self.TOPIK_LAMPU, "mati")
        self.mqtt_client.publish(self.TOPIK_AC, "mati")
        self.aktifkan_hemat_energi = True

    def recovery_energi_otomatis(self):
        kirim_notif_telegram("✅ Mode Hemat Energi DINONAKTIFKAN: Arus dan suhu kembali normal.")
        self.aktifkan_hemat_energi = False
        if self._ac_otomatis_aktif:
            self.mqtt_client.publish(self.TOPIK_AC, "mati")
            self._ac_otomatis_aktif = False

    def handle_mqtt_message(self, topic, message):
        try:
            if topic == "rumah/listrik/arus":
                arus = float(message)
                self._arus_terakhir = arus
                if arus > self.threshold_arus:
                    kirim_notif_telegram(f"⚡ Arus tinggi: {arus}A!")

            elif topic == "rumah/sensor/suhu":
                suhu = float(message)
                self._suhu_terakhir = suhu
                if suhu > self.threshold_suhu:
                    kirim_notif_telegram(f"🌡️ Suhu tinggi: {suhu}°C")
                    if not self._ac_otomatis_aktif:
                        self._ac_otomatis_aktif = True
                        self.mqtt_client.publish(self.TOPIK_AC, "nyalakan 24")
                        kirim_notif_telegram(f"🌬️ AC otomatis dinyalakan pada suhu 24°C.")

            elif topic == "rumah/sensor/hujan":
                if message.lower() in ["hujan", "ya", "true"]:
                    kirim_notif_telegram("🌧️ Hujan terdeteksi di luar. Pastikan jendela tertutup.")

            self._cek_hemat_energi()
        except ValueError:
            logger.warning(f"❌ Pesan sensor tidak valid: {message}")

    def _cek_hemat_energi(self):
        arus = self._arus_terakhir
        suhu = self._suhu_terakhir

        if (
            arus > self.threshold_arus and
            suhu > self.threshold_suhu and
            not self.aktifkan_hemat_energi
        ):
            self.hemat_energi_otomatis()

        elif (
            self.aktifkan_hemat_energi and
            arus <= self.threshold_arus and
            suhu <= self.threshold_suhu
        ):
            if time.time() - self._waktu_terakhir_aman > 120:
                self.recovery_energi_otomatis()
        elif arus <= self.threshold_arus and suhu <= self.threshold_suhu:
            self._waktu_terakhir_aman = time.time()


def log_sensor_to_firebase(sensor, value):
    from firebase_admin import db
    ref = db.reference(f'sensor_log/{sensor}')
    ref.push({
        "value": value,
        "timestamp": time.time()
    })