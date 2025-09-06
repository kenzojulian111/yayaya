nlp = spacy.load("en_core_web_sm")
recognizer = sr.Recognizer()
pygame.mixer.init()

# Inisialisasi Spotipy (Spotify API)
sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
    client_id=os.getenv("SPOTIFY_CLIENT_ID", "YOUR_CLIENT_ID"),
    client_secret=os.getenv("SPOTIFY_CLIENT_SECRET", "YOUR_CLIENT_SECRET"),
    redirect_uri=os.getenv("SPOTIFY_REDIRECT_URI", "YOUR_REDIRECT_URI"),
    scope='user-library-read'
))

user_name = "Tuan"
frequently_used_commands = ["buka browser", "buka notepad", "buka file explorer"]

def save_frequently_used_commands():
    with open('frequently_used_commands.txt', 'w') as file:
        for command in frequently_used_commands:
            file.write(command + '\n')

def add_command_to_frequently_used(command):
    global frequently_used_commands
    frequently_used_commands.append(command)
    save_frequently_used_commands()

def set_volume(volume_level):
    try:
        ctypes.windll.WINMM.waveOutSetVolume(0, volume_level)
        return True
    except Exception as e:
        logger.error(f"Gagal mengubah volume: {e}")
        return False

def ngomong(teks):
    """Fungsi untuk mengubah teks ke suara menggunakan gTTS dan pygame."""
    bahasa = 'id'
    temp_dir = os.environ.get('TEMP', '/tmp')
    namafile = os.path.join(temp_dir, 'output.mp3')
    try:
        suara = gTTS(text=teks, lang=bahasa, slow=True)
        suara.save(namafile)
        pygame.mixer.music.load(namafile)
        pygame.mixer.music.set_volume(1.0)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            pygame.time.delay(100)
    except Exception as e:
        logger.error(f"Error saat menjalankan fungsi ngomong: {e}")

def listen():
    """Mendengarkan suara dan mengembalikan teks hasil pengenalan."""
    with sr.Microphone() as source:
        print("Silakan mulai berbicara...")
        recognizer.adjust_for_ambient_noise(source)
        audio_data = recognizer.listen(source)

        try:
            text = recognizer.recognize_google(audio_data, language='id-ID')
            print("Anda berkata:", text)
            return text
        except sr.UnknownValueError:
            print("Maaf, tidak bisa mengenali suara Anda.")
            return ""
        except sr.RequestError:
            print("Maaf, terjadi kesalahan pada layanan pengenalan suara.")
            return ""

@lru_cache(maxsize=100)
def generate_speech(text):
    """Menghasilkan audio speech untuk teks tertentu dan menyimpannya ke buffer."""
    tts = gTTS(text=text, lang='id')
    fp = BytesIO()
    tts.write_to_fp(fp)
    fp.seek(0)
    return fp

def recognize_text(prompt):
    """Menggunakan spacy untuk menganalisis teks."""
    doc = nlp(prompt)
    return doc