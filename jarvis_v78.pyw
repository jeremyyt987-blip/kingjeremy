#!python3.12
"""Hold F8, speak, release. Close the window to quit."""
import os
import json
import sys

if sys.stdout is None:  # started with no window, so write to a log file
    sys.stdout = sys.stderr = open(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis.log"),
        "w", encoding="utf-8", buffering=1)
import re
import time
import ctypes
import threading
import tkinter as tk
import winsound
import webbrowser
from urllib.parse import quote, quote_plus
from pathlib import Path

import ctypes
from ctypes import wintypes
import importlib.util
import subprocess
import urllib.request


def popup(message):
    ctypes.windll.user32.MessageBoxW(None, message, "Jarvis", 0x40000)


def first_run():
    """Install anything missing, so this one file is all you click."""
    needed = {"faster_whisper": "faster-whisper", "sounddevice": "sounddevice",
              "numpy": "numpy", "keyboard": "keyboard", "requests": "requests",
              "pyperclip": "pyperclip", "docx": "python-docx",
              "kokoro_onnx": "kokoro-onnx", "PIL": "pillow", "soundfile": "soundfile"}
    missing = [pip for name, pip in needed.items()
               if importlib.util.find_spec(name) is None]
    folder = os.path.dirname(os.path.abspath(__file__))
    release = ("https://github.com/thewh1teagle/kokoro-onnx/releases/"
               "download/model-files-v1.0/")
    files = [f for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin")
             if not os.path.exists(os.path.join(folder, f))]
    if not missing and not files:
        return
    popup("Jarvis needs to set up first. Press OK and wait for him to speak.")
    try:
        if missing:
            subprocess.run([sys.executable, "-m", "pip", "install", *missing],
                           check=True, creationflags=0x08000000)
        for name in files:
            target = os.path.join(folder, name)
            urllib.request.urlretrieve(release + name, target + ".part")
            os.replace(target + ".part", target)
    except Exception as error:
        popup(f"Setup failed: {error}")
        sys.exit()


first_run()

import base64
import difflib
import io
import keyboard
import pyperclip
import queue
import random
import shutil
from PIL import ImageGrab
from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
import numpy as np
import requests
import sounddevice as sd
import soundfile as sf
from faster_whisper import WhisperModel
from kokoro_onnx import Kokoro

HOTKEY = "f8"
MODEL = "qwen3.5:4b"
RATE = 16000
FOLDER = Path(__file__).parent
VOICE = "bm_george"
SPEED = 1.1  # higher is faster
PITCH = 0.98  # below 1 is deeper
SWING = 0.0  # how far the pitch rises and falls (0 turns it off)
PER_SECOND = 0.4  # how often it rises and falls
SYSTEM = {
    "role": "system",
    "content": "You are a voice assistant in the style of a calm, polite, "
               "formal (call the user sir), "
               "dryly witty British butler. Answer in one to three short "
               "sentences of plain spoken English, with no lists or symbols. "
               "Never claim you have opened or done something yourself. "
               "If asked to control the computer, ask them to rephrase it "
               "as a short command. Never say it is beyond your duty.",
}


# Add your own apps here: "spoken name": "program or link"
APPS = {
    "notepad": "notepad",
    "calculator": "calc",
    "file explorer": "explorer",
    "paint": "mspaint",
    "settings": "ms-settings:",
    "spotify": "spotify:",
    "downloads": str(Path.home() / "Downloads"),
}
KEYS = {
    "volume up": "volume up",
    "volume down": "volume down",
    "mute": "volume mute",
    "play or pause": "play/pause media",
    "next track": "next track",
}


def tool(name, description, argument, choices=None):
    value = {"type": "string"}
    if choices:
        value["enum"] = list(choices)
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": {argument: value},
                       "required": [argument]}}}


TOOLS = [
    tool("open_website", "Open a website in the browser", "address"),
    tool("search_amazon", "Search Amazon for a product", "query"),
    tool("search_web", "Search Google in the browser", "query"),
    tool("open_app", "Open an app or folder", "app", APPS),
    tool("media_key", "Control volume or music", "action", KEYS),
]


# Actions are offered when any sentence you say sounds like a command.
COMMAND = re.compile(
    r"(^|[.!?,]\s*)((now|and|so|then|also|hey|ok|okay|jarvis)\W+)*"
    r"((can|could|will|would) you\W+)?(please\W+)?"
    r"(open|launch|start|search|google|go to|play|pause|skip|next|mute|unmute|"
    r"volume|turn)\b", re.IGNORECASE)


# Say "open" and one of these names.
SITES = {
    "youtube": "youtube.com",
    "netflix": "netflix.com",
    "disney plus": "disneyplus.com",
    "primevideo": "primevideo.com",
    "twitch": "twitch.tv",
    "spotify web": "spotify.com",
    "soundcloud": "soundcloud.com",
    "apple music": "music.apple.com",
    "iplayer": "bbc.co.uk/iplayer",
    "itvx": "itv.com",
    "channel4": "channel4.com",
    "channel5": "channel5.com",
    "nowtv": "nowtv.com",
    "crunchyroll": "crunchyroll.com",
    "paramountplus": "paramountplus.com",
    "apple tv": "tv.apple.com",
    "plex": "plex.tv",
    "vimeo": "vimeo.com",
    "tiktok": "tiktok.com",
    "instagram": "instagram.com",
    "facebook": "facebook.com",
    "twitter": "x.com",
    "reddit": "reddit.com",
    "snapchat": "snapchat.com",
    "pinterest": "pinterest.com",
    "linkedin": "linkedin.com",
    "discord": "discord.com/app",
    "whatsapp": "web.whatsapp.com",
    "telegram": "web.telegram.org",
    "threads": "threads.com",
    "gmail": "mail.google.com",
    "outlook": "outlook.live.com",
    "calendar": "calendar.google.com",
    "google drive": "drive.google.com",
    "google docs": "docs.google.com",
    "google maps": "maps.google.com",
    "translate": "translate.google.com",
    "google photos": "photos.google.com",
    "google news": "news.google.com",
    "google": "google.com",
    "bing": "bing.com",
    "duckduckgo": "duckduckgo.com",
    "wikipedia": "wikipedia.org",
    "chatgpt": "chatgpt.com",
    "claude": "claude.ai",
    "gemini": "gemini.google.com",
    "github": "github.com",
    "stack overflow": "stackoverflow.com",
    "hugging face": "huggingface.co",
    "ollama": "ollama.com",
    "amazon": "amazon.co.uk",
    "ebay": "ebay.co.uk",
    "argos": "argos.co.uk",
    "currys": "currys.co.uk",
    "scan": "scan.co.uk",
    "overclockers": "overclockers.co.uk",
    "ebuyer": "ebuyer.com",
    "etsy": "etsy.com",
    "vinted": "vinted.co.uk",
    "gumtree": "gumtree.com",
    "tesco": "tesco.com",
    "sainsburys": "sainsburys.co.uk",
    "asda": "asda.com",
    "johnlewis": "johnlewis.com",
    "asos": "asos.com",
    "zalando": "zalando.co.uk",
    "ikea": "ikea.com",
    "temu": "temu.com",
    "aliexpress": "aliexpress.com",
    "game": "game.co.uk",
    "steam": "store.steampowered.com",
    "epic games": "store.epicgames.com",
    "gog": "gog.com",
    "xbox": "xbox.com",
    "playstation": "playstation.com",
    "nintendo": "nintendo.com",
    "roblox": "roblox.com",
    "minecraft": "minecraft.net",
    "chess": "chess.com",
    "nexus mods": "nexusmods.com",
    "bbc news": "bbc.co.uk/news",
    "bbc sport": "bbc.co.uk/sport",
    "sky sports": "skysports.com",
    "guardian": "theguardian.com",
    "weather": "metoffice.gov.uk",
    "imdb": "imdb.com",
    "rotten tomatoes": "rottentomatoes.com",
    "rightmove": "rightmove.co.uk",
    "autotrader": "autotrader.co.uk",
    "trains": "nationalrail.co.uk",
    "tfl": "tfl.gov.uk",
    "trainline": "trainline.com",
    "skyscanner": "skyscanner.net",
    "booking": "booking.com",
    "airbnb": "airbnb.co.uk",
    "just eat": "justeat.co.uk",
    "deliveroo": "deliveroo.co.uk",
    "ubereats": "ubereats.com",
    "paypal": "paypal.com",
    "duolingo": "duolingo.com",
}


def open_site(text):
    """Open a listed site straight away. Returns a reply, or None."""
    if not COMMAND.search(text):
        return None
    said = text.lower().replace("+", " plus")
    for name in sorted(SITES, key=len, reverse=True):
        if re.search(r"\b(open|launch|go to)( up)?( the| my)? "
                     + re.escape(name) + r"\b", said):
            webbrowser.open("https://" + SITES[name])
            return "Opening " + name
    return None


SEARCHES = {
    "google": "https://www.google.com/search?q=",
    "amazon": "https://www.amazon.co.uk/s?k=",
    "youtube": "https://www.youtube.com/results?search_query=",
    "ebay": "https://www.ebay.co.uk/sch/i.html?_nkw=",
}


def quick_search(text):
    """Handle 'search for ...' without the model. Returns a reply, or None."""
    match = re.search(
        r"(?:^|[.!?,]\s*|\b(?:you|please|and|now)\s+)"
        r"(?:(?:do|run) an? )?"
        r"(?:(google|amazon|youtube|ebay) search (?:for )?"
        r"|search (?:(google|amazon|youtube|ebay) )?(?:for )?"
        r"|google )(.+)", text.strip(), re.IGNORECASE)
    if not match:
        return None
    query = match.group(3).strip(" .?!")
    site = match.group(1) or match.group(2)
    ending = re.search(r" on (google|amazon|youtube|ebay)$", query, re.IGNORECASE)
    if ending:
        site, query = ending.group(1), query[:ending.start()]
    site = (site or "google").lower()
    webbrowser.open(SEARCHES[site] + quote_plus(query))
    return f"Searching {site} for {query}"


def liked_songs(text):
    """Handle 'play my liked songs'. Returns a reply, or None."""
    if not (COMMAND.search(text) and
            re.search(r"\bplay\b.*\bliked (songs|music)", text, re.IGNORECASE)):
        return None
    os.startfile("spotify:collection:tracks")
    time.sleep(5)  # give Spotify time to open; raise this if it is slow
    keyboard.send("play/pause media")
    return "Playing."


def find_music(text):
    """Handle 'play <something>'. Returns a reply, or None."""
    if not COMMAND.search(text):
        return None
    match = re.search(r"\bplay\b(.+)", text, re.IGNORECASE)
    if not match or "youtube" in text.lower():
        return None
    query = match.group(1).strip(" .?!")
    query = re.sub(r"\s+(for me|please|on spotify)\b", "", query, flags=re.IGNORECASE)
    query = re.sub(r"^((some|a bit) of )?((the )?(music|songs?) (from|by) )?(the )?",
                   "", query, flags=re.IGNORECASE)
    if query.lower() in ("", "it", "or pause", "music", "something"):
        return None
    os.startfile("spotify:search:" + quote(query))
    return f"I've searched Spotify for {query}. Press play on the one you want."


POLITE = r"^\W*((ok|okay|hey|now|jarvis)\W+)*((can|could|will) you\W+)?(please\W+)?"
EDITS = r"\b(fix|edit|rewrite|shorten|improve|correct|make|change|proofread)\b"


def generate(instruction, text=""):
    reply = post({
        "model": MODEL, "stream": False, "think": False,
        "options": {"num_gpu": 20, "num_batch": 128},
        "messages": [
            {"role": "system", "content": "Reply with the finished text only, "
             "with no introduction or comments. Use British spelling."},
            {"role": "user", "content": instruction + ("\n\n" + text if text else "")},
        ]})
    return reply.json()["message"]["content"].strip()


def all_paragraphs(document):
    """Body, tables, headers and footers, each paragraph once."""
    roots = [document.element.body]
    for section in document.sections:
        for part in (section.header, section.footer):
            if not part.is_linked_to_previous:
                roots.append(part._element)
    return [Paragraph(element, document._body)
            for root in roots for element in root.iter(qn("w:p"))]


def edit_download(request):
    files = [f for f in (Path.home() / "Downloads").iterdir()
             if f.suffix.lower() in (".docx", ".txt") and not f.name.startswith("~")]
    if not files:
        return "I couldn't find a Word or text file in Downloads."
    newest = max(files, key=lambda f: f.stat().st_mtime)
    if not re.search(EDITS, request, re.IGNORECASE):
        os.startfile(newest)
        return "Opening " + newest.stem
    print("Editing", newest.name, "- this can take a few minutes...")
    target = newest.with_name(f"{newest.stem} (edited {int(time.time())}){newest.suffix}")
    task = ("Apply this request to the passage below, changing nothing else. "
            "Request: " + request)
    if newest.suffix.lower() == ".txt":
        text = newest.read_text(encoding="utf-8")
        if len(text) > 6000:
            return "That file is too long for me."
        target.write_text(generate(task, text), encoding="utf-8")
    else:
        document = Document(newest)
        paragraphs = [p for p in all_paragraphs(document) if p.text.strip()
                      # leave pictures, links and footnotes alone
                      and not p._p.xpath(".//w:drawing|.//w:pict|.//w:hyperlink"
                                         "|.//w:fldChar|.//w:footnoteReference")]
        if len(paragraphs) > 200:
            return "That document is too long for me."
        for paragraph in paragraphs:
            new = generate(task, paragraph.text)
            if new and new != paragraph.text:
                paragraph.text = new
        document.save(target)
    os.startfile(target)
    return "Done. I've opened an edited copy. Please check it."


def documents(text):
    """Typing, writing and editing. Returns a reply, or None."""
    typing = re.search(POLITE + r"type\b[,:]?\s*(.+)", text, re.IGNORECASE)
    if typing:
        keyboard.write(typing.groups()[-1])
        return "Typed."
    if not re.search(POLITE + r"(look at|open|write|fix|make|rewrite|shorten|"
                     r"improve|correct|proofread|edit)\b", text, re.IGNORECASE):
        return None
    if re.search(r"\b(download|document|file(?! explorer))\b", text, re.IGNORECASE) \
            and not re.search(r"\bdownloads\b|\bwrite\b|\b(a|new) (document|file)\b",
                              text, re.IGNORECASE):
        return edit_download(text)
    if re.search(POLITE + r"write\b", text, re.IGNORECASE):
        keyboard.write(generate(text))
        return "Written."
    if re.search(r"\b(this|highlighted|selected|spelling|grammar)\b", text, re.IGNORECASE):
        pyperclip.copy("")
        keyboard.send("ctrl+c")
        time.sleep(0.3)
        selected = pyperclip.paste()
        if not selected:
            return "Highlight some text first."
        pyperclip.copy(generate(text, selected))
        keyboard.send("ctrl+v")
        return "Changed. Press control Z to undo."
    return None


def clean(name):
    """'Detroit: Become Human' -> 'detroit become human'."""
    name = re.sub(r"(?i)fort ?night", "fortnite", name)
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", name.lower().replace("'", "")).split())


def steam_games():
    games = {}
    main = Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)")) / "Steam"
    libraries = {main}
    index = main / "steamapps/libraryfolders.vdf"
    if index.exists():
        for found in re.findall(r'"path"\s+"([^"]+)"', index.read_text("utf-8", "ignore")):
            libraries.add(Path(found.replace("\\\\", "\\")))
    for library in libraries:
        for manifest in (library / "steamapps").glob("appmanifest_*.acf"):
            data = manifest.read_text("utf-8", "ignore")
            number = re.search(r'"appid"\s+"(\d+)"', data)
            name = re.search(r'"name"\s+"([^"]+)"', data)
            if number and name:
                games[clean(name[1])] = "steam://rungameid/" + number[1]
    return games


def epic_games():
    """Installed Epic games, from the launcher's own records."""
    games = {}
    folder = (Path(os.environ["PROGRAMDATA"])
              / "Epic/EpicGamesLauncher/Data/Manifests")
    for manifest in folder.glob("*.item"):
        try:
            data = json.loads(manifest.read_text("utf-8-sig"))
            link = "%3A".join(data[key] for key in
                              ("CatalogNamespace", "CatalogItemId", "AppName"))
            games[clean(data["DisplayName"])] = (
                "com.epicgames.launcher://apps/" + link + "?action=launch&silent=true")
        except (ValueError, KeyError, OSError):
            continue
    return games


def start_menu():
    """Steam games plus Start menu and desktop shortcuts, by name."""
    apps = steam_games()
    apps.update(epic_games())
    programs = "Microsoft/Windows/Start Menu/Programs"
    folders = [Path(os.environ["PROGRAMDATA"]) / programs,
               Path(os.environ["APPDATA"]) / programs,
               Path(os.environ["PUBLIC"]) / "Desktop",
               Path.home() / "Desktop", Path.home() / "OneDrive/Desktop"]
    for folder in folders:
        for link in folder.rglob("*"):
            if link.suffix.lower() in (".lnk", ".url") and "uninstall" not in link.stem.lower():
                apps[clean(link.stem)] = link
    apps["spotify"] = "spotify:"  # works even if a shortcut is broken
    return apps


W = r" (?:my |the |this |that |current )?(?:window|app|screen|page)"
T = r" (?:my |the |this |that |current )?tab"
M = r"(?: (?:my |the |this )?(?:music|song|video|track|it))?"
CONTROLS = [  # (what you say, keys pressed, how many times)
    (r"(?:close|shut|exit|quit)(?: down)?" + W, "alt+f4", 1),
    (r"(?:minimi[sz]e|hide)" + W, "windows+down", 2),
    (r"(?:maximi[sz]e|full ?screen)" + W, "windows+up", 1),
    (r"(?:minimi[sz]e everything|show (?:me )?(?:the |my )?desktop)", "windows+d", 1),
    (r"(?:switch|change|swap)(?: the)? windows?", "alt+tab", 1),
    (r"close" + T, "ctrl+w", 1),
    (r"(?:open )?(?:a )?new tab", "ctrl+t", 1),
    (r"(?:pause|resume|stop|unpause|play)" + M, "play/pause media", 1),
    (r"(?:next|skip)(?: (?:the |this )?(?:song|track|one))?", "next track", 1),
    (r"(?:previous|last) (?:song|track)", "previous track", 1),
    (r"(?:(?:turn )?(?:the )?volume up|turn it up|louder)", "volume up", 5),
    (r"(?:(?:turn )?(?:the )?volume down|turn it down|quieter)", "volume down", 5),
    (r"(?:turn (?:the )?(?:volume|sound) (up|down))", None, 0),
    (r"(?:un)?mute(?: (?:the )?(?:sound|volume|it))?", "volume mute", 1),
]


def controls(text):
    """Window, tab, music and volume commands, without the model."""
    said = re.sub(POLITE, "", text.lower().replace(",", "")).strip(" .?!")
    said = re.sub(r"( please| for me| now| jarvis| thanks| thank you)+$", "", said)
    for pattern, keys, times in CONTROLS:
        if keys and re.fullmatch(pattern, said):
            for _ in range(times):
                keyboard.send(keys)
                time.sleep(0.05)
            return "Done."
    return None


SCANNED = {}


def scan_apps():
    """Every installed app and game, including Microsoft Store apps."""
    apps = {}
    try:
        output = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
             "Get-StartApps | ConvertTo-Json"],
            capture_output=True, encoding="utf-8", timeout=60,
            creationflags=0x08000000).stdout
        for item in json.loads(output):
            apps[clean(item["Name"])] = "shell:AppsFolder\\" + item["AppID"]
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print("App scan failed:", error)
    apps.update(start_menu())  # Steam, Epic and shortcuts
    for name in list(apps):  # "outlook new" also answers to "outlook"
        short = re.sub(r" (new|classic|app)$", "", name)
        apps.setdefault(short, apps[name])
    SCANNED.clear()
    SCANNED.update(apps)
    print("Found", len(SCANNED), "apps and games.")


def find_app(said):
    """Best match for a spoken name, allowing for small mishearings."""
    if not SCANNED:
        scan_apps()
    name = clean(said)
    squashed = {key.replace(" ", ""): key for key in SCANNED}
    close = difflib.get_close_matches(name.replace(" ", ""), squashed, 1, 0.8)
    if name in SCANNED:
        return name
    if close:
        return squashed[close[0]]
    partial = sorted((key for key in SCANNED
                      if re.search(r"\b" + re.escape(name) + r"\b", key)), key=len)
    return partial[0] if partial and len(name) > 3 else None


def installed_app(text):
    """Open an installed app or game, ahead of any website."""
    said = re.sub(POLITE, "", text.lower().replace(",", "")).strip(" .?!")
    if re.fullmatch(r"(re)?scan( (for|my))?( new)? (apps|games|apps and games)", said):
        scan_apps()
        return f"I found {len(SCANNED)} apps and games."
    opening = re.fullmatch(r"(?:open|launch|start) (?:up )?(?:the |my )?(.+?)"
                           r"(?: app| application| game)?(?: for me| please| on my pc)*", said)
    if not opening or "web" in said:
        return None
    # A listed website only loses to an app with that very name.
    name = clean(opening[1])
    found = find_app(name)
    if found and (opening[1] not in SITES or found == name or found.endswith(" " + name)):
        os.startfile(SCANNED[found])
        return "Opening " + found
    return None


def extras(text):
    """Time, timers, screenshots, windows and installed apps."""
    said = re.sub(POLITE, "", text.lower().replace(",", "").strip()).strip(" .?!")
    if re.fullmatch(r"(what's|what is) the time|what time is it", said):
        return time.strftime("It's %H:%M.")
    if re.fullmatch(r"(what's|what is) (the date|today's date)|what day is it", said):
        return time.strftime("It's %A %d %B.")
    timer = re.search(r"timer for (\d+) (second|minute|hour)", said)
    if timer:
        number, unit = int(timer[1]), timer[2]
        seconds = number * {"second": 1, "minute": 60, "hour": 3600}[unit]
        threading.Timer(seconds, lambda: [winsound.Beep(1000, 500)
                                          for _ in range(5)]).start()
        return f"Timer set for {number} {unit}s."
    if re.fullmatch(r"(take a )?screenshot", said):
        keyboard.send("windows+print screen")
        return "Saved to your Screenshots folder."
    keys = {"minimise everything": "windows+d", "show the desktop": "windows+d",
            "close this window": "alt+f4", "switch window": "alt+tab",
            "copy that": "ctrl+c", "paste": "ctrl+v", "undo that": "ctrl+z",
            "save this": "ctrl+s"}
    if re.fullmatch(r"(minimi[sz]e|hide) (my|the|this) (window|screen)( please)?", said):
        keyboard.send("windows+down")
        keyboard.send("windows+down")
        return "Done."
    if said in keys:
        keyboard.send(keys[said])
        return "Done."
    if said in ("lock my computer", "lock the pc"):
        ctypes.windll.user32.LockWorkStation()
        return "Locked."
    return None


SCREEN = re.compile(r"\b(on (my|the) screen|at my screen|point (to|at|out)|"
                    r"show me where|where do i click)\b", re.IGNORECASE)


def look_at_screen(text):
    """Screenshot, ask the model, and mark the spot. Returns a reply, or None."""
    if not SCREEN.search(text) or re.search(r"\b(download|document|file)\b", text, re.I):
        return None
    image = ImageGrab.grab()
    width, height = image.size
    image.thumbnail((1280, 1280))
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    reply = post({
        "model": MODEL, "stream": False, "think": False, "format": "json",
        "options": {"num_gpu": 20, "num_batch": 128},
        "messages": [{"role": "user",
                      "images": [base64.b64encode(buffer.getvalue()).decode()],
                      "content": "This is my screen. My request: " + text +
                      ' Reply as JSON: {"answer": "one short sentence", "found": '
                      'true or false, "x": 0-1000, "y": 0-1000, "label": "2 words"}. '
                      "x and y are the centre of the thing to point at."}]})
    data = json.loads(reply.json()["message"]["content"])
    if data.get("found"):
        SHOW["point"] = (int(float(data["x"]) / 1000 * width),
                         int(float(data["y"]) / 1000 * height),
                         str(data.get("label", "here")), time.time() + 15)
    return data.get("answer") or "I couldn't find that."


def run_tool(name, args):
    if name == "open_website":
        address = args["address"].split("://")[-1]
        webbrowser.open("https://" + address)
        return "Opening " + address
    if name == "search_amazon":
        webbrowser.open("https://www.amazon.co.uk/s?k="
                        + quote_plus(args["query"]))
        return "Searching Amazon for " + args["query"]
    if name == "search_web":
        webbrowser.open("https://www.google.com/search?q="
                        + quote_plus(args["query"]))
        return "Searching for " + args["query"]
    if name == "open_app" and args["app"] in APPS:
        os.startfile(APPS[args["app"]])
        return "Opening " + args["app"]
    if name == "media_key" and args["action"] in KEYS:
        keyboard.send(KEYS[args["action"]])
        return "Done."
    return "I can't do that one yet."


MEMORY = Path(__file__).with_name("jarvis_memory.txt")


def memories():
    return MEMORY.read_text(encoding="utf-8") if MEMORY.exists() else ""


def remember(text):
    """Save anything that starts with 'remember'. Returns a reply, or None."""
    words = text.split(maxsplit=1)
    if len(words) < 2 or words[0].strip(",.!").lower() != "remember":
        return None
    with MEMORY.open("a", encoding="utf-8") as file:
        file.write(words[1].strip() + "\n")
    return "I'll remember that."


DETAIL = re.compile(
    r"\b(my [\w ]{1,30}? (is|are)|i('m| am) (a |an |into |from )|i have (a |an |two |three )|"
    r"i (like|love|hate|prefer|play|use|own|live|work|study)\b|call me )", re.IGNORECASE)
PRIVATE = re.compile(r"\b(password|passcode|pin|card|bank|account number)\b|\d{6,}",
                     re.IGNORECASE)


def auto_remember(text):
    """Quietly save details you mention. 'Forget that' removes the last one."""
    lines = memories().splitlines()
    if re.match(r"\W*forget (that|the last (one|thing))", text, re.IGNORECASE):
        MEMORY.write_text("".join(l + "\n" for l in lines[:-1]), encoding="utf-8")
        return "Forgotten."
    for part in re.split(r"(?<=[.!?])\s+", text.strip()):
        question = part.endswith("?") or re.match(r"(?i)(can|could|do|what|how|why)\b", part)
        if (not question and DETAIL.search(part) and not PRIVATE.search(part)
                and part not in lines):
            with MEMORY.open("a", encoding="utf-8") as file:
                file.write(part + "\n")
            lines.append(part)
    return None


WAKE_WORD = True     # False: only F8 and F7
SENSITIVITY = 0.012  # raise if noise sets it off, lower if he can't hear you
WAKE = re.compile(r"^\W*((hey|hi|ok|okay)\W+)?(jarvis|jervis|jarvas|javis)\b\W*(.*)",
                  re.IGNORECASE | re.DOTALL)


def busy():
    """True while he is working or making noise, or you are using F8."""
    music = MUSIC.get("stream")
    return bool(SHOW["state"] or SHOW["audio"] is not None or not TYPED.empty()
                or keyboard.is_pressed(HOTKEY) or (music and music.active))


def wake_listener(whisper, tts):
    """Listen for his name. Sound stays on this PC and is never saved."""
    blocks = queue.Queue()
    size = RATE // 10
    recent, speech, quiet, noise, waiting = [], [], 0, 0.004, 0.0
    with sd.InputStream(samplerate=RATE, channels=1, dtype="float32", blocksize=size,
                        callback=lambda data, *_: blocks.put(data[:, 0].copy())):
        while True:
            block = blocks.get()
            if busy():
                recent, speech, quiet = [], [], 0
                continue
            level = float(np.sqrt(np.mean(block ** 2)))
            loud = level > max(SENSITIVITY, noise * 3)
            if not speech:
                recent = (recent + [block])[-5:]  # keeps the first syllable
                if loud:
                    speech, quiet = list(recent), 0
                else:
                    noise = noise * 0.95 + level * 0.05
                continue
            speech.append(block)
            quiet = 0 if loud else quiet + 1
            if quiet < 9 and len(speech) < 120:  # 0.9 s pause, 12 s maximum
                continue
            audio, speech, recent = np.concatenate(speech), [], []
            try:
                segments, _ = whisper.transcribe(audio, vad_filter=True,
                                                 condition_on_previous_text=False)
                text = " ".join(x.text.strip() for x in segments)
                match = WAKE.match(text)
                if match and match[4].strip():
                    TYPED.put(match[4].strip())
                    waiting = 0.0
                elif match:  # just his name: take the next sentence
                    speak(tts, "Yes, sir?")
                    waiting = time.time() + 8
                elif text and time.time() < waiting:
                    TYPED.put(text)
                    waiting = 0.0
                while not blocks.empty():  # drop what piled up meanwhile
                    blocks.get()
            except Exception as error:
                print("Wake word problem:", error)


OPENERS = ["Opening {}, sir.", "Right away, sir. Opening {}.", "{}, coming up.",
    "Certainly. Starting {}.", "As you wish. {} is on its way.", "Launching {} now, sir.",
    "Very good, sir. Bringing up {}.", "Consider it done. Opening {}.",
    "One moment while I fetch {}.", "{} it is, sir.", "Of course. Loading {}.",
    "An excellent choice. Opening {}."]
CLOSERS = ["Enjoy it.", "Have fun.", "Do enjoy yourself.", "I hope it treats you well.",
    "Shout if you need me.", "I'll be right here.", "Enjoy your session.",
    "May it load swiftly.", "Try not to lose track of time.", "All yours, sir.",
    "Have a good one.", "Make the most of it.", "I shall leave you to it.",
    "Good luck in there.", "Do remember to blink.", "I trust it's worth it.",
    "Relax and enjoy.", "Happy to oblige.", "Splendid.", "Enjoy, sir."]
FOUND = ["Searching {}, sir.", "Right away. Looking up {}.", "Let's see. Searching {}.",
    "On the hunt. Searching {}.", "Certainly, searching {}.", "Consulting {}."]
FOUND_END = ["I hope you find it.", "Happy browsing.", "Take your pick.",
    "Let me know if that helps.", "There should be something there.", "Enjoy the results."]
DONE = ["Done, sir.", "All sorted.", "Consider it handled.", "As you wish.",
    "Very good, sir.", "There we are.", "Right away. Done.", "Of course, sir."]


def flavour(answer):
    """Turn a plain confirmation into something with a bit of character."""
    opening = re.fullmatch(r"Opening (.+?)\.?", answer)
    if opening:
        name = opening[1]
        return (random.choice(OPENERS).format(name[0].upper() + name[1:])
                + " " + random.choice(CLOSERS))
    search = re.fullmatch(r"Searching (.+?)\.?", answer)
    if search:
        return random.choice(FOUND).format(search[1]) + " " + random.choice(FOUND_END)
    return random.choice(DONE) if answer == "Done." else answer


def find_play_button(image):
    """Centre of a wide, solid green button in a picture, or None."""
    a = np.asarray(image.convert("RGB")).astype(int)
    red, green, blue = a[..., 0], a[..., 1], a[..., 2]
    mask = (green > 90) & (green < 190) & (red < 90) & (blue < 100) & (green - red > 50)
    width = 100  # a button row has at least this many green pixels in a line
    totals = np.cumsum(np.pad(mask, ((0, 0), (1, 0))), axis=1)
    wide = (totals[:, width:] - totals[:, :-width]) >= width * 0.85
    top = None
    for y, found in enumerate(list(wide.any(axis=1)) + [False]):
        if found and top is None:
            top = y
        elif not found and top is not None:
            if 25 <= y - top <= 120:  # button height, not a whole landscape
                middle = (top + y) // 2
                xs = np.flatnonzero(wide[(top + middle) // 2]) + width // 2
                return int(np.median(xs)), middle
            top = None
    return None


def click_play():
    user32 = ctypes.windll.user32
    last = None
    for _ in range(60):  # give the launcher up to a minute
        time.sleep(1)
        window = user32.FindWindowW(None, "Minecraft Launcher")
        if not window:
            continue
        user32.SetForegroundWindow(window)
        box = wintypes.RECT()
        user32.GetWindowRect(window, ctypes.byref(box))
        if box.right - box.left < 500 or user32.GetForegroundWindow() != window:
            continue
        spot = find_play_button(ImageGrab.grab(
            (box.left, box.top, box.right, box.bottom), all_screens=True))
        if spot and spot == last:  # same place twice, so it has finished loading
            user32.SetCursorPos(box.left + spot[0], box.top + spot[1])
            user32.mouse_event(2, 0, 0, 0, 0)  # press
            user32.mouse_event(4, 0, 0, 0, 0)  # release
            return
        last = spot
    print("Couldn't find the Minecraft Play button.")
    winsound.Beep(300, 600)


def minecraft(text):
    """Open the launcher and press Play."""
    if not (COMMAND.search(text) and re.search(
            r"\b(open|launch|start|play)\b( up)?( the)? mine ?craft\b", text, re.I)):
        return None
    found = find_app("minecraft launcher")
    if not found or "launcher" not in found:
        return "I couldn't find the Minecraft Launcher, sir."
    os.startfile(SCANNED[found])
    threading.Thread(target=click_play, daemon=True).start()
    return "Opening the Minecraft Launcher, sir. I'll press play."


JOKES = ["I would tell you a UDP joke, sir, but you might not get it.",
    "Why did the computer go to the doctor? It had a virus.",
    "I'd tell you about RAM, sir, but I forgot.",
    "There are ten kinds of people: those who read binary and those who don't.",
    "Why was the keyboard tired? It had two shifts.",
    "Why did the gamer bring a broom? To sweep the competition."]
SETTINGS = {"wifi": "network-wifi", "wi-fi": "network-wifi", "bluetooth": "bluetooth",
    "sound": "sound", "display": "display", "update": "windowsupdate",
    "storage": "storagesense", "mouse": "mousetouchpad"}
HELP = ("I can open apps and sites, control music and windows, do sums, keep notes "
        "and to do lists, set reminders, check the weather and your PC, and point "
        "at things on your screen, sir.")


def calculate(said):
    sum_ = re.sub(r"^(what's|what is|calculate|work out) ", "", said)
    for words, sign in (("multiplied by", "*"), ("times", "*"), ("divided by", "/"),
                        ("plus", "+"), ("minus", "-"), ("percent of", "/100*"),
                        ("% of", "/100*"), (" x ", "*"), (",", "")):
        sum_ = sum_.replace(words, sign)
    sum_ = re.sub(r"square root of (\d+(\.\d+)?)", r"(\1**0.5)", sum_)
    plain = sum_.replace("**0.5", "")
    if not re.fullmatch(r"[\d\s.+\-*/()]+", plain) or "**" in plain \
            or not re.search(r"\d\s*[+\-*/]|\*\*", sum_):
        return None
    try:
        return f"That's {round(eval(sum_, {'__builtins__': {}}), 4):.12g}, sir."
    except (SyntaxError, ZeroDivisionError, OverflowError, TypeError):
        return None


def jot(name, line=None, clear=False):
    """A simple list kept in a text file next to this script."""
    file = Path(__file__).with_name(name)
    lines = file.read_text("utf-8").splitlines() if file.exists() else []
    if line or clear:
        lines = [] if clear else lines + [line]
        file.write_text("\n".join(lines), "utf-8")
    return lines


def remind(message):
    winsound.Beep(1000, 700)
    ctypes.windll.user32.MessageBoxW(None, message, "Jarvis reminder", 0x40000)


def addons(text):
    said = re.sub(POLITE, "", text.lower().strip()).strip(" .?!")
    last = SHOW["feed"][-1][0].replace("Jarvis: ", "") if SHOW["feed"] else ""
    if said in ("what can you do", "help"):
        return HELP
    if said in ("repeat that", "say that again"):
        return last or "I haven't said anything yet, sir."
    if "joke" in said and said.startswith(("tell", "give", "another")):
        return random.choice(JOKES)
    if said in ("flip a coin", "toss a coin"):
        return random.choice(["Heads, sir.", "Tails, sir."])
    if said in ("roll a dice", "roll a die", "roll the dice"):
        return f"You rolled a {random.randint(1, 6)}."
    pick = re.fullmatch(r"(?:pick|choose) a number (?:between|from) (\d+) (?:and|to) (\d+)", said)
    if pick:
        return f"{random.randint(*sorted(map(int, pick.groups())))}, sir."
    note = re.fullmatch(r"(?:take a note|make a note|note down)[,:]? (.+)", said)
    if note:
        jot("jarvis_notes.txt", note[1])
        return "Noted, sir."
    todo = re.fullmatch(r"add (.+) to (?:my )?(?:to[- ]?do|todo) list", said)
    if todo:
        jot("jarvis_todo.txt", todo[1])
        return "Added to your list."
    for word, file in (("notes", "jarvis_notes.txt"), ("to do list", "jarvis_todo.txt")):
        heard = said.replace("-", " ").replace("todo", "to do")
        if re.fullmatch(rf"(read|what's on|what are) (me )?(my )?{word}", heard):
            return ". ".join(jot(file)) or f"Your {word} is empty, sir."
        if re.fullmatch(rf"(clear|wipe) (my )?{word}", heard):
            jot(file, clear=True)
            return "Cleared."
    later = re.fullmatch(r"remind me in (\d+) (second|minute|hour)s? (?:to )?(.+)", said)
    if later:
        delay = int(later[1]) * {"second": 1, "minute": 60, "hour": 3600}[later[2]]
        threading.Timer(delay, remind, [later[3]]).start()
        return f"I'll remind you in {later[1]} {later[2]}s, sir."
    if said == "read my clipboard":
        return pyperclip.paste()[:600] or "Your clipboard is empty."
    if re.search(r"\b(pc|computer|disk|storage) (status|space)\b", said):
        disk = shutil.disk_usage(Path.home().anchor)
        return f"You have {disk.free / 1e9:.0f} gigabytes free, sir."
    if re.fullmatch(r"(what's|what is|how's|how is) the weather( like)?( today)?", said):
        try:
            now = requests.get("https://api.open-meteo.com/v1/forecast", timeout=5, params={
                "latitude": LATITUDE, "longitude": LONGITUDE,
                "current": "temperature_2m,precipitation,wind_speed_10m"}).json()["current"]
        except (requests.RequestException, KeyError, ValueError):
            return "I can't reach the weather service, sir."
        wet = "with rain about" if now["precipitation"] else "and dry"
        return f"{now['temperature_2m']:.0f} degrees {wet}, sir."
    page = re.fullmatch(r"open (?:the |my )?(.+?) settings", said)
    if page and page[1] in SETTINGS:
        os.startfile("ms-settings:" + SETTINGS[page[1]])
        return f"Opening {page[1]} settings"
    folder = re.fullmatch(r"open (?:the |my )?(documents|pictures|videos|music) folder", said)
    if folder:
        os.startfile(Path.home() / folder[1].title())
        return f"Opening your {folder[1]} folder"
    return calculate(said)


def record():
    chunks = []
    with sd.InputStream(samplerate=RATE, channels=1, dtype="float32",
                        callback=lambda data, *_: (
                            chunks.append(data.copy()),
                            SHOW.update(mic=float(np.abs(data).mean())))):
        while keyboard.is_pressed(HOTKEY):
            time.sleep(0.05)
    return np.concatenate(chunks)[:, 0] if chunks else np.zeros(0, "float32")


def post(body, stream=False):
    """Send to Ollama. If the graphics card fails, retry using less of it."""
    url = "http://localhost:11434/api/chat"
    try:
        reply = requests.post(url, json=body, timeout=600, stream=stream)
        if reply.status_code == 500:
            body["options"]["num_gpu"] = 10
            reply = requests.post(url, json=body, timeout=600, stream=stream)
    except requests.ConnectionError:
        raise RuntimeError("Ollama isn't running. Open it from the Start menu.")
    reply.raise_for_status()
    return reply


def ask(history):
    reply = post({
            "model": MODEL,
            "messages": [{"role": "system", "content": SYSTEM["content"]
                          + "\nThings the user asked you to remember:\n"
                          + memories()}] + history,
            "tools": TOOLS if COMMAND.search(history[-1]["content"]) else [],
            "stream": False,
            "think": False,
            "keep_alive": "30m",
            "options": {"num_gpu": 20, "num_batch": 128},
    })
    message = reply.json()["message"]
    if message.get("tool_calls"):
        return " ".join(run_tool(c["function"]["name"],
                                 c["function"]["arguments"])
                        for c in message["tool_calls"])
    return message.get("content", "").strip()


# What the overlay shows. speak() fills it in, the overlay thread reads it.
SHOW = {"audio": None, "started": 0.0, "feed": [], "state": "", "mic": 0.0,
        "point": None}


def rounded(canvas, x1, y1, x2, y2, radius, **style):
    points = [x1 + radius, y1, x2 - radius, y1, x2, y1, x2, y1 + radius,
              x2, y2 - radius, x2, y2, x2 - radius, y2, x1 + radius, y2,
              x1, y2, x1, y2 - radius, x1, y1 + radius, x1, y1]
    return canvas.create_polygon(points, smooth=True, **style)


def click_through(window):
    """Let clicks pass through, and never take focus."""
    window.update_idletasks()
    user32 = ctypes.windll.user32
    handle = user32.GetParent(window.winfo_id())
    style = user32.GetWindowLongW(handle, -20)
    user32.SetWindowLongW(handle, -20, style | 0x80000 | 0x20 | 0x80 | 0x8000000)


TYPED = queue.Queue()  # messages typed into the F7 box
BOX = {"toggle": False}


def chat_box(root):
    """The type-to-Jarvis box in the top right. Returns a function to run often."""
    user32 = ctypes.windll.user32
    box = tk.Toplevel(root)
    box.withdraw()
    box.overrideredirect(True)
    box.attributes("-topmost", True, "-alpha", 0.95)
    box.geometry(f"340x210-10+10")
    box.configure(bg="#06121f", highlightthickness=2, highlightbackground="#155e75")
    tk.Label(box, text="J.A.R.V.I.S.   (F7 to close)", bg="#06121f", fg="#a5f3fc",
             font=("Segoe UI Semibold", -14)).pack(anchor="w", padx=10, pady=6)
    history = tk.Label(box, bg="#06121f", fg="#e2e8f0", justify="left", anchor="sw",
                       wraplength=312, font=("Segoe UI", -12))
    history.pack(fill="both", expand=True, padx=10)
    entry = tk.Entry(box, bg="#0e2438", fg="white", insertbackground="white",
                     relief="flat", font=("Segoe UI", -14))
    entry.pack(fill="x", padx=10, pady=10, ipady=5)
    previous = {"window": None}

    def send(_):
        text = entry.get().strip()
        if text:
            entry.delete(0, "end")
            # go back to your app, so "type" or "close window" act on it
            user32.SetForegroundWindow(previous["window"])
            TYPED.put(text)

    def click(_):
        previous["window"] = user32.GetForegroundWindow()
        entry.focus_force()

    entry.bind("<Return>", send)
    entry.bind("<Button-1>", click)

    def update():
        if BOX["toggle"]:
            BOX["toggle"] = False
            if box.state() == "withdrawn":
                previous["window"] = user32.GetForegroundWindow()
                box.deiconify()
                box.update_idletasks()
                keyboard.send("alt")  # lets Windows give the box focus
                user32.SetForegroundWindow(user32.GetParent(box.winfo_id()))
                entry.focus_force()
            else:
                box.withdraw()
                user32.SetForegroundWindow(previous["window"])
        history.config(text="\n".join(line for line, _ in SHOW["feed"][-4:]))

    return update


def overlay():
    clear = "#010203"  # this colour is see-through
    root = tk.Tk()
    root.overrideredirect(True)
    root.geometry("330x270+10+10")
    root.attributes("-topmost", True, "-alpha", 0.0, "-transparentcolor", clear)
    canvas = tk.Canvas(root, width=330, height=270, bg=clear, highlightthickness=0)
    canvas.pack()
    root.update_idletasks()
    click_through(root)
    marker = tk.Toplevel(root)
    marker.overrideredirect(True)
    marker.attributes("-topmost", True, "-alpha", 0.0, "-transparentcolor", clear)
    spot = tk.Canvas(marker, width=220, height=110, bg=clear, highlightthickness=0)
    spot.pack()
    click_through(marker)

    def draw_marker():
        point = SHOW["point"]
        if not point or time.time() > point[3]:
            marker.attributes("-alpha", 0.0)
            return
        x, y, label, _ = point
        marker.geometry(f"220x110+{x - 110}+{y - 40}")
        spot.delete("all")
        size = 18 + 8 * abs(np.sin(time.time() * 5))
        spot.create_oval(110 - size, 40 - size, 110 + size, 40 + size,
                         outline="#22d3ee", width=4)
        spot.create_oval(105, 35, 115, 45, fill="#a5f3fc", outline="")
        rounded(spot, 20, 74, 200, 104, 12, fill="#06121f", outline="#22d3ee")
        spot.create_text(110, 89, text=label[:26], fill="#e2e8f0",
                         font=("Segoe UI", -13))
        marker.attributes("-alpha", 0.95)

    state = {"level": 0.0, "fade": 0.0}

    def ring(radius, start, extent, colour, width):
        canvas.create_arc(60 - radius, 60 - radius, 60 + radius, 60 + radius,
                          start=start, extent=extent, style="arc",
                          outline=colour, width=width)

    update_box = chat_box(root)

    def draw():
        update_box()
        draw_marker()
        audio, mode = SHOW["audio"], SHOW["state"]
        active = audio is not None or mode
        state["fade"] = min(0.92, state["fade"] + 0.15) if active else max(0, state["fade"] - 0.1)
        root.attributes("-alpha", state["fade"])
        if active:
            t = time.time()
            if audio:
                samples, rate = audio
                now = int((t - SHOW["started"]) * rate)
                chunk = samples[now:now + int(rate * 0.05)]
                target = min(1.0, float(np.abs(chunk).mean()) * 8) if len(chunk) else 0.0
            elif mode == "LISTENING":
                target = min(1.0, SHOW["mic"] * 20)
            else:  # thinking: a slow pulse
                target = 0.25 + 0.2 * np.sin(t * 4)
            level = state["level"] = state["level"] * 0.5 + target * 0.5
            canvas.delete("all")
            # the glowing reactor
            canvas.create_oval(4, 4, 116, 116, fill="#06121f", outline="#0e3a52", width=2)
            for i in range(48):
                angle = i / 48 * 2 * np.pi
                length = 2 + 13 * level * abs(np.sin(i * 1.7 + t * 8))
                dx, dy = np.cos(angle), np.sin(angle)
                canvas.create_line(60 + 34 * dx, 60 + 34 * dy,
                                   60 + (34 + length) * dx, 60 + (34 + length) * dy,
                                   fill="#67e8f9", width=2)
            for k in range(3):
                ring(52, t * 60 + k * 120, 70, "#22d3ee", 3)
                ring(29, -t * 110 + k * 120, 80, "#0ea5e9", 2)
            core = 11 + 11 * level
            for extra, colour in ((7, "#0c4a6e"), (3, "#0891b2"), (0, "#a5f3fc")):
                size = core + extra
                canvas.create_oval(60 - size, 60 - size, 60 + size, 60 + size,
                                   fill=colour, outline="")
            canvas.create_text(130, 48, anchor="w", text="J.A.R.V.I.S.",
                               fill="#a5f3fc", font=("Segoe UI Semibold", -20))
            canvas.create_line(130, 66, 315, 66, fill="#0e7490")
            canvas.create_text(130, 78, anchor="w", text="SPEAKING" if audio else mode,
                               fill="#22d3ee", font=("Consolas", -11))
            # the chat feed, on a rounded panel
            y = 134
            for line, colour in SHOW["feed"][-4:]:
                item = canvas.create_text(18, y, text=line, fill=colour, anchor="nw",
                                          width=292, font=("Segoe UI", -11))
                y = canvas.bbox(item)[3] + 3
            if SHOW["feed"]:
                panel = rounded(canvas, 4, 124, 326, y + 8, 18, fill="#06121f",
                                outline="#155e75", width=2)
                canvas.tag_lower(panel)
        root.after(33, draw)

    draw()
    root.mainloop()


def log(you, reply):
    short = lambda t: t if len(t) <= 80 else t[:77] + "..."
    SHOW["feed"] = (SHOW["feed"] + [("You: " + short(you), "#94a3b8"),
                                    ("Jarvis: " + short(reply), "#e2e8f0")])[-4:]


def sentences(history):
    """Yield the answer a sentence at a time, while it is still being written."""
    reply = post({
        "model": MODEL, "stream": True, "think": False, "keep_alive": "2h",
        "options": {"num_gpu": 20, "num_batch": 128, "temperature": 0.3},
        "messages": [{"role": "system", "content": SYSTEM["content"]
                      + "\nThings the user asked you to remember:\n"
                      + memories()}] + history}, stream=True)
    waiting = ""
    with reply:
        for line in reply.iter_lines():
            if not line:
                continue
            data = json.loads(line)
            if "error" in data:
                raise RuntimeError(data["error"])
            waiting += data.get("message", {}).get("content", "")
            *done, waiting = re.split(r"(?<=[.!?])\s+", waiting)
            yield from done
    if waiting.strip():
        yield waiting.strip()


def speak(tts, text):
    samples, rate = tts.create(text, voice=VOICE, speed=SPEED / PITCH,
                               lang="en-gb")
    length = int(len(samples) / (PITCH * (1 - SWING))) + 1
    seconds = np.arange(length) / rate
    wave = PITCH * (1 + SWING * np.sin(2 * np.pi * PER_SECOND * seconds))
    positions = np.cumsum(wave)
    positions = positions[positions < len(samples)]
    changed = np.interp(positions, np.arange(len(samples)), samples)
    # A little silence on the end stops the last word being clipped.
    changed = np.concatenate([changed, np.zeros(int(rate * 0.6))])
    # A faint, short echo for a polished AI sound. Set the numbers to 0 to remove.
    dry = changed.copy()
    for delay, strength in ((0.018, 0.18), (0.037, 0.10)):
        gap = int(rate * delay)
        changed[gap:] += dry[:-gap] * strength
    changed = changed / max(1.0, float(np.abs(changed).max()))
    SHOW["started"] = time.time()
    SHOW["audio"] = (changed, rate)
    sd.play(changed.astype("float32"), rate)
    while sd.get_stream().active:
        if keyboard.is_pressed(HOTKEY):  # interrupt him
            sd.stop()
            SHOW["audio"] = None
            return True  # interrupted
        time.sleep(0.02)
    SHOW["audio"] = None
    return False


# Where the weather is checked for (change if you move)
LATITUDE, LONGITUDE = 51.58, 0.18

INTROS = {
    "morning": ["Good morning, sir. Systems online and ready for what you have in store.",
        "Morning, sir. I have booted without complaint, for once.",
        "Good morning. All systems are awake, which I hope you are too.",
        "Rise and shine, sir. Your digital staff has reported for duty.",
        "Good morning, sir. Where shall we begin?"],
    "afternoon": ["Good afternoon, sir. Systems online and standing by.",
        "Afternoon, sir. I trust the day is behaving itself.",
        "Back in service, sir. What is the plan this afternoon?",
        "Good afternoon. Everything is running, remarkably.",
        "Online, sir. There is still time to be productive."],
    "evening": ["Good evening, sir. All systems are at your disposal.",
        "Evening, sir. Work, play, or a bit of both?",
        "Systems online. A fine evening to get something done.",
        "Good evening. I have been expecting you, in a manner of speaking.",
        "Welcome back, sir. The evening is yours."],
    "night": ["Burning the midnight oil, sir? Systems online.",
        "Online, sir. Sleep is apparently optional tonight.",
        "Good evening, or very early morning. I shan't judge.",
        "Night mode engaged in spirit, sir. What do you need?",
        "Systems ready. Do try to get some rest at some point."],
    "clear": ["Clear skies outside, sir. A pity to waste them indoors.",
        "The weather is clear, and so are my circuits.",
        "Not a cloud worth mentioning, sir. Systems online.",
        "Conditions outside are pleasingly clear. Ready when you are.",
        "Skies are clear, sir. All systems go."],
    "cloudy": ["Rather grey outside, sir. Fortunately I am bright enough.",
        "Cloud cover reported. Very British. Systems online.",
        "An overcast sort of day, sir. Let us liven it up.",
        "Grey skies, green lights. All systems are working.",
        "Cloudy outside, sir, but your computer is in good spirits."],
    "rain": ["It is raining, sir. An excellent excuse to stay in.",
        "Rain detected outside. I remain perfectly dry.",
        "Wet weather, sir. I recommend the indoors, and me.",
        "Systems online. Take an umbrella if you must leave.",
        "Pouring or merely drizzling, I am ready either way."],
    "snow": ["Snow is about, sir. Do wrap up.",
        "It is snowing. I shall keep the processor warm.",
        "Wintry conditions outside, sir. Systems online.",
        "Snow reported. A hot drink would be a sensible first task.",
        "Cold and white out there, sir. All is well in here."],
}


def greeting():
    hour = time.localtime().tm_hour
    part = ("morning" if 5 <= hour < 12 else "afternoon" if 12 <= hour < 17
            else "evening" if 17 <= hour < 22 else "night")
    lines = list(INTROS[part])
    try:
        code = requests.get("https://api.open-meteo.com/v1/forecast", timeout=5, params={
            "latitude": LATITUDE, "longitude": LONGITUDE,
            "current": "weather_code"}).json()["current"]["weather_code"]
        sky = ("clear" if code <= 1 else "snow" if 71 <= code <= 77 or code in (85, 86)
               else "rain" if code >= 51 else "cloudy")
        lines += INTROS[sky]
    except (requests.RequestException, KeyError, ValueError):
        pass  # no internet: use the time of day only
    used = Path(__file__).with_name("jarvis_intros.txt")
    recent = used.read_text("utf-8").splitlines() if used.exists() else []
    choice = random.choice([l for l in lines if l not in recent[-8:]])
    used.write_text("\n".join(recent[-7:] + [choice]), "utf-8")
    return choice


SONG_START = 5.85   # seconds skipped: the count-in before the guitar
FADE_SECONDS = 15   # fade-out time after he stops talking
MUSIC = {"volume": 0.6, "fade": False}


def startup_music():
    """Start the song in the background, so he can talk over it."""
    folder = Path(__file__).parent
    songs = [f for f in folder.glob("*.mp3") if "black" in f.stem.lower()]
    if not songs:
        print("No startup song found in", folder)
        return
    try:
        audio, rate = sf.read(songs[0], dtype="float32", always_2d=True)
        clip = audio[int(rate * SONG_START):]
        position = {"at": 0, "volume": MUSIC["volume"], "faded": 0}
        length = int(rate * FADE_SECONDS)

        def fill(out, frames, *_):
            chunk = clip[position["at"]:position["at"] + frames]
            position["at"] += frames
            # glide to the new volume, so it doesn't click
            target = MUSIC["volume"]
            ramp = np.linspace(position["volume"], target, len(chunk))[:, None]
            position["volume"] = target
            out[:] = 0
            if MUSIC["fade"]:  # slide smoothly down to silence
                steps = position["faded"] + np.arange(len(chunk))
                ramp = ramp * np.clip(1 - steps / length, 0, 1)[:, None]
                position["faded"] += len(chunk)
            out[:len(chunk)] = chunk * ramp
            if len(chunk) < frames or position["faded"] >= length:
                raise sd.CallbackStop

        MUSIC["stream"] = sd.OutputStream(samplerate=rate, channels=clip.shape[1],
                                          dtype="float32", callback=fill)
        MUSIC["stream"].start()
        time.sleep(2)
        MUSIC["volume"] = 0.15  # quieter while he talks
    except Exception as error:
        print("Could not play the song:", error)


def start_ollama():
    try:
        requests.get("http://localhost:11434", timeout=2)
    except requests.RequestException:
        app = Path(os.environ["LOCALAPPDATA"]) / "Programs/Ollama/ollama app.exe"
        if app.exists():
            os.startfile(app)


def main():
    ctypes.windll.user32.SetProcessDPIAware()  # so the point lands correctly
    ctypes.windll.kernel32.CreateMutexW(None, False, "JarvisAssistant")
    if ctypes.windll.kernel32.GetLastError() == 183:
        return  # already running
    start_ollama()
    print("Loading speech recognition (first run downloads it)...")
    # Runs on the processor so the graphics card is left for the chat model.
    whisper = WhisperModel("base.en", device="cpu", compute_type="int8")
    tts = Kokoro(str(FOLDER / "kokoro-v1.0.onnx"),
                 str(FOLDER / "voices-v1.0.bin"))
    history = []
    keyboard.add_hotkey("f7", lambda: BOX.update(toggle=True))
    threading.Thread(target=overlay, daemon=True).start()
    print(f"Ready. Hold {HOTKEY.upper()} and talk.")
    try:
        post({"model": MODEL, "messages": [], "keep_alive": "2h",
              "options": {"num_gpu": 20, "num_batch": 128}})
    except Exception as error:
        print("Could not preload the model:", error)
    scan_apps()
    games = ", ".join(list(steam_games()) + list(epic_games()))[:400]
    intro = greeting()  # fetch the weather before the music starts
    startup_music()
    speak(tts, intro)
    MUSIC["volume"], MUSIC["fade"] = 0.6, True
    if WAKE_WORD:
        threading.Thread(target=wake_listener, args=(whisper, tts), daemon=True).start()

    while True:
        while not keyboard.is_pressed(HOTKEY) and TYPED.empty():
            time.sleep(0.02)
        typed = None if TYPED.empty() else TYPED.get()
        SHOW["state"], SHOW["point"] = "THINKING" if typed else "LISTENING", None
        try:
            if typed:
                text = typed
            else:
                print("Listening...")
                audio = record()
                SHOW["state"] = "THINKING"
                if len(audio) < RATE // 2:
                    print("Too short. Hold the key while you speak.")
                    continue
                segments, _ = whisper.transcribe(
                    audio, vad_filter=True, beam_size=5, condition_on_previous_text=False,
                    initial_prompt="Jarvis, open Fortnite, Spotify, Steam, Discord, "
                                   "Outlook, Netflix, YouTube, GTX 980, " + games)
                text = " ".join(s.text.strip() for s in segments)
                if not text:
                    print("Didn't catch that.")
                    continue
            print("You:", text)
            history.append({"role": "user", "content": text})
            if re.search(r"\b(go to sleep|quit jarvis|shut yourself down)\b",
                         text, re.IGNORECASE):
                speak(tts, "Goodbye.")
                sys.exit()
            answer = (auto_remember(text) or remember(text) or addons(text) or controls(text) or look_at_screen(text)
                      or documents(text) or minecraft(text) or liked_songs(text) or find_music(text)
                      or installed_app(text) or open_site(text) or extras(text)
                      or quick_search(text))
            if not answer and COMMAND.search(text):
                answer = ask(history)
            if answer:
                answer = flavour(answer)
                log(text, answer)
                speak(tts, answer)
            else:  # ordinary chat: talk as the answer arrives
                answer, feed = "", list(SHOW["feed"])
                for part in sentences(history):
                    answer = (answer + " " + part).strip()
                    SHOW["feed"] = list(feed)
                    log(text, answer)
                    if speak(tts, part):
                        break
            history.append({"role": "assistant", "content": answer})
            history = history[-10:]
            print("AI:", answer)
        except Exception as error:
            print("Something went wrong:", error)
            winsound.Beep(300, 600)  # low beep means something failed
        finally:
            SHOW["state"] = ""


if __name__ == "__main__":
    main()
