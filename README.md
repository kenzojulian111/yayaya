# Elara Smart Home Assistant

Elara is a **modular smart home assistant framework** that combines natural language understanding, voice control, IoT messaging (MQTT), and multiple interfaces (Web, Telegram, API).

Designed as a scalable foundation for smart home automation and AI-driven assistants.

---

## Core Features

- Natural Language Understanding (Rule-based + ML + GPT fallback)
- Context-aware command handling (state & memory)
- Smart device control via MQTT
- Voice command input & text-to-speech output
- Web dashboard (Flask + Socket.IO)
- Telegram bot integration
- Skill-based architecture (plug & play)
- Weather, calendar, and media control support
- Real-time sensor monitoring (temperature, current, rain)

---

## Architecture Overview

- **NLP Engine**  
  Rule-based → ML classifier → GPT fallback

- **Skill Manager**  
  Each capability is isolated as a skill (device control, weather, calendar, Spotify, etc.)

- **State Manager**  
  Maintains conversation context and device memory

- **IoT Layer**  
  MQTT-based communication with sensors and actuators

---

## Tech Stack

- Python
- Flask + Socket.IO
- MQTT (Paho)
- NLP (Regex, scikit-learn, spaCy)
- Speech Recognition & TTS
- Google APIs (Calendar, Sheets)
- Telegram Bot API
- WebSocket streaming

---

## Use Cases

- Smart home automation
- AI assistant research & experimentation
- Voice-controlled IoT systems
- Context-aware command processing
- Prototype for home automation platforms

---

## Disclaimer

This project is intended for **learning, experimentation, and prototyping**.  
Not production-ready without further security hardening.

---

## Author

Built as a personal AI & IoT assistant framework.
