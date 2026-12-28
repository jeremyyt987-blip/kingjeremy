# Jarvis: a local AI voice assistant for Windows

A Jarvis-style voice assistant that runs on your own PC, using [Ollama](https://ollama.com) for the AI model. Press a hotkey, speak, and it talks back.

## Features

- Hotkey activation and spoken replies
- Jarvis-like voice (Kokoro, `bm_lewis`)
- Opens apps, including several at once
- Launches Steam, Epic and Xbox games
- Remembers things you tell it
- Makes its best guess when it mishears you

## Requirements

- Windows
- [Python](https://www.python.org/downloads/)
- [Ollama](https://ollama.com/download)
- A microphone and speakers

Developed on a PC with an NVIDIA GTX 980 (4 GB) and 16 GB of RAM.

## Installation

1. Install Python. Tick **Add Python to PATH** in the installer.
2. Install Ollama and make sure it is running.
3. Download this project: click **Code > Download ZIP** on GitHub, then unzip it.
4. Open the unzipped folder, click the address bar, type `cmd` and press Enter.
5. Download the AI model:

   ```
   ollama pull MODEL_NAME
   ```

6. Install the Python packages:

   ```
   pip install -r requirements.txt
   ```

## Running Jarvis

```
python jarvis_v20.py
```

Once it has started, press **HOTKEY** and speak.

## Things to try

- "Open Steam and Spotify"
- "Launch [name of a game]"
- "Remember that my favourite colour is blue"

## Troubleshooting

- **No reply:** check that Ollama is running and that the model has finished downloading.
- **It can't hear you:** check your default microphone in Windows sound settings, and that apps are allowed to use it.
- **It's slow:** try a smaller Ollama model.

## Note

Jarvis can carry out actions on your PC, and it can mishear you. Use it with care.
