{ pkgs ? import <nixpkgs> {} }:

let
  # Versi Python yang akan digunakan
  pythonVersion = pkgs.python311;

  # Daftar library Python yang dibutuhkan oleh Elara
  pythonLibs = ps: with ps; [
    # Core
    requests
    flask
    flask-socketio
    
    # Komunikasi
    paho-mqtt
    pytelegrambotapi
    websockets
    
    # Data & API
    gspread
    google-auth-oauthlib
    google-api-python-client
    oauth2client
    spotipy
    
    # NLP & Machine Learning
    scikit-learn
    
    # Multimedia & Voice
    SpeechRecognition # <--- INI PERBAIKANNYA (sebelumnya: speechrecognition)
    gtts
    pygame
    mss
    pillow
    
    # Lainnya
    langdetect
  ];

  # Membuat lingkungan Python yang sudah berisi semua library di atas
  pythonWithPackages = pythonVersion.withPackages pythonLibs;

in
pkgs.mkShell {
  # buildInputs adalah daftar semua program yang ingin Anda sediakan di shell
  buildInputs = [
    # Sediakan MQTT Broker
    pkgs.mosquitto
    
    # Sediakan lingkungan Python kita
    pythonWithPackages
    
    # Dependensi sistem untuk Pygame
    pkgs.SDL2
    pkgs.SDL2_image
    pkgs.SDL2_mixer
    pkgs.SDL2_ttf
  ];

  # Pesan saat memasuki shell
  shellHook = ''
    echo "======================================================"
    echo "  Elara Development Environment (Nix Shell)          "
    echo "======================================================"
    echo "Tersedia: python, pip, mosquitto"
    echo " "
    echo "Untuk memulai MQTT broker, jalankan:"
    echo "  mosquitto -v &"
    echo " "
    echo "Untuk menjalankan asisten Elara, jalankan:"
    echo "  python main.py"
    echo "======================================================"
  '';
}