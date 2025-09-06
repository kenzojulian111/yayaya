cm = CommandManager()

def process_command(text):
    """Memproses perintah berbasis pola dari dictionary commands."""
    commands = {
        "buka browser": {
            "action": lambda: webbrowser.open("https://google.com"),
            "response": "Membuka browser."
        },
        "volume": {
            "regex": r"volume ke (\d+)%",
            "action": lambda level: set_volume(int(level)),
            "response": "Mengatur volume ke {}%." 
        },
        "buka youtube" : {
            "action": lambda: webbrowser.open("https://www.youtube.com"),
            "response": "Membuka youtube."
            
        }
    }

    for key, config in commands.items():
        if key in text.lower():
            if 'regex' in config:
                match = re.search(config['regex'], text)
                if match:
                    args = match.groups()
                    config['action'](*args)
                    return config['response'].format(*args)
            else:
                config['action']()
                return config['response']
    return "Perintah tidak dikenali."

def execute_command(text):
    lang = detect_lang(text)
    intent, entity = parse_intent_entity(text, lang)

    print(f"[NLP] lang={lang}, intent={intent}, entity={entity}")
    if isinstance(text, str):
        command_text = text.lower()
    else:
        command_text = text.text.lower()

    if "close window" in command_text:
        pyautogui.hotkey('alt', 'f4')
        ngomong("Menutup jendela.")
    elif "ubah volume" in command_text:
        parts = command_text.split("ubah volume ke ")
        if len(parts) > 1:
            try:
                volume_level = int(parts[1].split()[0])
                if set_volume(volume_level):
                    ngomong("Mengubah volume.")
            except ValueError:
                ngomong("Tolong masukkan volume yang valid.")
        else:
            ngomong("Perintah tidak lengkap. Harap gunakan format: 'ubah volume ke [angka]'.")
    elif "buka aplikasi spotify" in command_text:
        spotify_path = r"spotify.com/login"
        os.system(f'start "" "{spotify_path}"')
        ngomong("Membuka Spotify.")
    elif "cuaca di" in command_text:
        city = command_text.split("cuaca di")[-1].strip()
        weather_info = get_weather(city)
        ngomong(weather_info)
    elif "buka youtube" in command_text:
        webbrowser.open("https://www.youtube.com")
        ngomong("Membuka YouTube.")
    elif "shutdown laptop" in command_text:
        os.system("shutdown /s /t 60")
        ngomong("Komputer akan dimatikan dalam 1 menit.")
    elif "sleep laptop" in command_text:
        os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
        ngomong("Komputer akan masuk ke mode tidur.")
    elif "buka browser" in command_text:
        os.system("start chrome")
        ngomong("Membuka browser Google Chrome.")
    elif "tutup browser" in command_text:
        os.system("taskkill /im chrome.exe /f")
        ngomong("Menutup browser Google Chrome.")
    elif "buka file explorer" in command_text:
        os.system("start explorer")
        ngomong("Membuka File Explorer.")
    elif "buka notepad" in command_text:
        os.system("start notepad")
        ngomong("Membuka Notepad.")
    elif "restart laptop" in command_text:
        os.system("shutdown /r /t 0")
        ngomong("Komputer akan direstart sekarang.")
    elif "buka task manager" in command_text:
        os.system("taskmgr")
        ngomong("Membuka Task Manager.")
    elif "buka kalkulator" in command_text:
        os.system("start calc")
        ngomong("Membuka Kalkulator.")
    elif "buka cmd" in command_text:
        os.system("start cmd")
        ngomong("Membuka Command Prompt.")
    elif "buka control panel" in command_text:
        os.system("start control")
        ngomong("Membuka Control Panel.")
    elif "buka settings" in command_text:
        os.system("start ms-settings:")
        ngomong("Membuka Settings.")
    elif "buka microsoft word" in command_text:
        os.system("start winword")
        ngomong("Membuka Microsoft Word.")
    elif "buka microsoft excel" in command_text:
        os.system("start excel")
        ngomong("Membuka Microsoft Excel.")
    elif "buka microsoft powerpoint" in command_text:
        os.system("start powerpnt")
        ngomong("Membuka Microsoft PowerPoint.")
    elif "buka valorant" in command_text:
        os.system("start valorant")
        ngomong("Membuka Valorant.")
    elif "buka steam" in command_text:
        os.system("start steam")
        ngomong("Membuka Steam.")
    elif "buka discord" in command_text:
        os.system("start discord")
        ngomong("Membuka Discord.")
    elif "buka whatsapp" in command_text:
        os.system("start whatsapp")
        ngomong("Membuka WhatsApp.")
    elif "lock laptop" in command_text:
        os.system("rundll32.exe user32.dll,LockWorkStation")
        ngomong("Komputer terkunci.")
    elif "mulai remote desktop" in command_text:
        start_websocket_server()
        ngomong("Memulai remote desktop.")
    elif "nyalakan lampu kamar" in command_text:
        mqtt_client.publish(TOPIK_LAMPU, "nyala")
        ngomong("Lampu kamar dinyalakan.")
    elif "matikan lampu kamar" in command_text:
        mqtt_client.publish(TOPIK_LAMPU, "mati")
        ngomong("Lampu kamar dimatikan.")

    elif "nyalakan ac" in command_text:
        mqtt_client.publish(TOPIK_AC, "nyalakan 24")  # 24 derajat
        ngomong("AC dinyalakan dengan suhu 24 derajat.")

    elif "matikan ac" in command_text:
        mqtt_client.publish(TOPIK_AC, "mati")
        ngomong("AC dimatikan.")

    elif "aktifkan cctv" in command_text:
        mqtt_client.publish(TOPIK_CCTV, "on")
        ngomong("CCTV diaktifkan.")

    elif "matikan cctv" in command_text:
        mqtt_client.publish(TOPIK_CCTV, "off")
        ngomong("CCTV dimatikan.")

    elif "hentikan remote desktop" in command_text:
        ngomong("Menutup remote desktop.")
    else:
        cmd_config = cm.match_command(command_text)
        if cmd_config:
            cmd_config['action']()
            ngomong(cmd_config['response'])
        else:
            ngomong("Maaf, perintah tidak dikenali.")