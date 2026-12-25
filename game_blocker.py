import os
import re
import sys
import time
import socket
import signal
import logging
import threading
from typing import Optional, List, Dict

import requests
import pygetwindow as gw
import pyautogui
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

# ===================== AYARLAR =====================

# Öğretmen bilgisayarının yerel ağ IP adresi (ipconfig ile öğren)
SERVER_BASE_URL: str = "http://127.0.0.1:8000/"

SYNC_INTERVAL: int = 30       # Sunucudan listeleri yenileme süresi (saniye)
CHECK_INTERVAL: float = 0.5   # Aktif pencere kontrol aralığı (saniye)

GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL: str = "openai/gpt-oss-120b"

BROWSERS: List[str] = [
    "Google Chrome",
    "Microsoft Edge",
    "Mozilla Firefox",
    "Opera",
    "Brave",
]

PC_NAME: str = socket.gethostname()

# ===================================================

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("OgrenciBlocker")

stop_event = threading.Event()
config_lock = threading.Lock()

state = {
    "is_active": True,
    "whitelist": [],
    "blacklist": [],
}

# Aynı bilinmeyen siteyi tekrar tekrar AI'a ve sunucuya göndermemek için önbellek
ai_cache: Dict[str, bool] = {}


def signal_handler(signum, frame):
    logger.info("Program durduruluyor...")
    stop_event.set()


signal.signal(signal.SIGINT, signal_handler)


def sync_config_from_server() -> None:
    """Öğretmen bilgisayarından aktif/pasif durumunu ve listeleri çeker."""
    url = f"{SERVER_BASE_URL}/config/"
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            with config_lock:
                state["is_active"] = data.get("is_active", True)
                state["whitelist"] = [x.lower() for x in data.get("whitelist", [])]
                state["blacklist"] = [x.lower() for x in data.get("blacklist", [])]
            logger.info(
                f"Güncellendi | Aktif: {state['is_active']} | "
                f"İzinli: {len(state['whitelist'])} | Yasaklı: {len(state['blacklist'])}"
            )
        else:
            logger.warning(f"Sunucu hatası: HTTP {resp.status_code}")
    except Exception as e:
        logger.error(f"Öğretmen PC'ye bağlanılamadı: {e}")


def sync_loop() -> None:
    while not stop_event.is_set():
        sync_config_from_server()
        stop_event.wait(SYNC_INTERVAL)


def report_suggestion_to_server(domain: str, raw_title: str, ai_is_game: bool) -> None:
    """Listede olmayan siteyi öğretmen paneline öneri olarak gönderir."""
    url = f"{SERVER_BASE_URL}/report/"
    payload = {
        "domain": domain,
        "raw_title": raw_title,
        "ai_is_game": ai_is_game,
        "pc_name": PC_NAME,
    }
    try:
        requests.post(url, json=payload, timeout=8)
        logger.info(f"Öneri gönderildi: {domain} (Oyun mu: {ai_is_game})")
    except Exception as e:
        logger.error(f"Öneri gönderilemedi: {e}")


def is_browser(title: str) -> bool:
    return any(b.lower() in title.lower() for b in BROWSERS)


def clean_title(title: str) -> str:
    clean = title
    for b in BROWSERS:
        clean = re.sub(re.escape(f" - {b}"), "", clean, flags=re.I)
        clean = re.sub(re.escape(b), "", clean, flags=re.I)
    return clean.strip()


def extract_domain(title: str) -> str:
    clean = clean_title(title)
    if not clean:
        return ""
    m = re.search(r"(?:https?://)?(?:www\.)?([a-zA-Z0-9-]+\.[a-zA-Z]{2,})", clean)
    return m.group(1).lower() if m else clean.lower()


def ask_groq_is_gaming_site(site_info: str) -> Optional[bool]:
    if not GROQ_API_KEY:
        logger.warning("GROQ_API_KEY tanımlı değil.")
        return None
    try:
        client = Groq(api_key=GROQ_API_KEY)
        completion = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Sen bir okul laboratuvarı web filtreleme asistanısın. "
                        "Verilen tarayıcı sekme başlığı veya domain bir oyun sitesine/oyuna aitse "
                        "sadece 'Evet', değilse sadece 'Hayır' yaz."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Bu bir oyun sitesi mi? Site bilgisi: {site_info}",
                },
            ],
            temperature=0.8,
            max_tokens=50,
        )
        answer = completion.choices[0].message.content.strip().lower()
        return "evet" in answer
    except Exception as e:
        logger.error(f"Groq isteği başarısız: {e}")
        return None


def close_active_tab() -> None:
    try:
        active_window = gw.getActiveWindow()
        if active_window:
            active_window.activate()
        time.sleep(0.15)
        pyautogui.hotkey("ctrl", "w")
        logger.warning("Oyun sitesi tespit edildi! Sekme kapatıldı (Ctrl + W).")
    except Exception as e:
        logger.error(f"Sekme kapatılırken hata: {e}")


def get_active_window_title() -> Optional[str]:
    try:
        win = gw.getActiveWindow()
        if win and win.title:
            return win.title
    except Exception:
        pass
    return None


def monitor_loop() -> None:
    last_title = ""
    logger.info("Tarayıcı takibi başladı...")

    while not stop_event.is_set():
        with config_lock:
            active = state["is_active"]
            whitelist = list(state["whitelist"])
            blacklist = list(state["blacklist"])

        if not active:
            time.sleep(1.0)
            continue

        title = get_active_window_title()
        if title and title != last_title:
            if is_browser(title):
                clean = clean_title(title)
                domain = extract_domain(title)

                if clean:
                    # 1. İzinli liste kontrolü
                    if any(w in domain or w in clean.lower() for w in whitelist):
                        logger.debug(f"İzinli site: {clean}")

                    # 2. Yasaklı liste kontrolü
                    elif any(b in domain or b in clean.lower() for b in blacklist):
                        logger.warning(f"Yasaklı listede tespit edildi: {clean}")
                        close_active_tab()

                    # 3. İki listede de yok -> Groq'a sor ve panele öneri gönder
                    else:
                        if domain in ai_cache:
                            is_game = ai_cache[domain]
                        else:
                            is_game = ask_groq_is_gaming_site(clean)
                            if is_game is not None:
                                ai_cache[domain] = is_game
                                threading.Thread(
                                    target=report_suggestion_to_server,
                                    args=(domain, clean, is_game),
                                    daemon=True,
                                ).start()

                        if is_game:
                            close_active_tab()

            last_title = title

        time.sleep(CHECK_INTERVAL)


def main() -> None:
    sync_config_from_server()
    threading.Thread(target=sync_loop, daemon=True).start()

    try:
        monitor_loop()
    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()
        logger.info("Program kapatıldı.")


if __name__ == "__main__":
    main()