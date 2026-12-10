"""
Oyun Sitesi Engelleyici - Yapay Zeka Entegrasyonlu

"""

import os
import time
import sys
import signal
import logging
import threading
import re
from typing import Optional, List

import pygetwindow as gw
import pyautogui
from groq import Groq

# ===================== AYARLAR =====================

BROWSERS: List[str] = [
    "Google Chrome",
    "Microsoft Edge",
    "Mozilla Firefox",
    "Opera",
    "Brave",
]

CHECK_INTERVAL: float = 0.5

# Groq API ayarları
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY")
GROQ_MODEL: str = "openai/gpt-oss-120b"
GROQ_TEMPERATURE: float = 0.0
GROQ_MAX_TOKENS: int = 500
GROQ_TIMEOUT: int = 15

USE_FALLBACK_IF_NO_API: bool = True

# Beyaz liste (engellenmeyecek siteler)
WHITELIST: List[str] = [
    "google.com", "wikipedia.org", "ebs.gov.tr", "meb.gov.tr", "eba.gov.tr",
    "khanacademy.org", "coursera.org", "udemy.com", "edx.org", "codecademy.com",
    "github.com", "stackoverflow.com", "python.org", "w3schools.com","kahoot.it",
    "microsoft.com", "apple.com", "mozilla.org", "canva.com", "padlet.com", "quizlet.com"
]
# Yerel oyun domain listesi (fallback için)
GAMING_DOMAINS: List[str] = [
    "poki.com", "y8.com", "miniclip.com", "kizi.com", "crazygames.com",
    "roblox.com", "fortnite.com", "pubg.com", "garena.com", "leagueoflegends.com",
    "minecraft.net", "steampowered.com", "epicgames.com", "itch.io", "kongregate.com",
    "armorgames.com", "addictinggames.com", "primarygames.com", "coolmathgames.com",
    "friv.com", "gamesgames.com", "agame.com", "play.google.com", "xbox.com",
    "playstation.com", "nintendo.com", "steam.com", "origin.com", "battle.net",
    "riotgames.com", "ea.com", "ubisoft.com", "capcom.com", "bandainamcoent.com",
    "square-enix.com", "konami.com", "rockstargames.com", "bethesda.net",
    "blizzard.com", "activision.com", "electronicarts.com", "sega.com",
    "popcap.com", "king.com", "supercell.com"
]

# Yerel anahtar kelime listesi (fallback için)
GAME_KEYWORDS: List[str] = [
    "oyun", "game", "games", "oyna", "fortnite", "minecraft", "roblox",
    "pubg", "free fire", "among us", "league of legends", "lol", "dota 2",
    "cs:go", "valorant", "apex", "fall guys", "candy crush", "subway surfers",
    "temple run", "clash of clans", "clash royale", "pokemon", "zelda",
    "mario", "sonic", "gta", "call of duty", "fifa", "pes", "nba", "f1",
    "need for speed", "steam", "epic games", "origin", "battle.net",
    "riot games", "ea", "ubisoft", "nintendo", "playstation", "xbox",
    "sega", "capcom", "bandai", "square enix", "konami", "rockstar",
    "bethesda", "blizzard", "activision", "poki", "y8", "kizi", "miniclip",
    "crazygames", "friv", "armorgames", "kongregate", "itch.io"
]

LOG_FORMAT: str = "[%(asctime)s] %(levelname)s: %(message)s"
LOG_DATEFMT: str = "%H:%M:%S"

# ===================================================

logging.basicConfig(
    level=logging.INFO,
    format=LOG_FORMAT,
    datefmt=LOG_DATEFMT,
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("GameBlocker")

stop_event = threading.Event()


def signal_handler(signum, frame):
    logger.info("Durdurma sinyali alındı. Program kapanıyor...")
    stop_event.set()


signal.signal(signal.SIGINT, signal_handler)


def is_browser(title: str) -> bool:
    return any(b.lower() in title.lower() for b in BROWSERS)

def extract_domain(title: str) -> str:
    clean = clean_title(title)
    if not clean:
        return ""
    m = re.search(r"(?:https?://)?(?:www\.)?([a-zA-Z0-9-]+\.[a-zA-Z]{2,})", clean)
    return m.group(1).lower() if m else clean.lower()


def is_whitelisted(domain: str) -> bool:
    if not domain:
        return True
    d = domain.lower()
    return any(w.lower() in d for w in WHITELIST)


def ask_groq_is_gaming_site(site_info: str) -> Optional[bool]:
    """
    Groq API'ya site bilgisini gönderir ve bu bir oyun sitesi mi diye sorar.
    True: oyun sitesi, False: değil, None: hata/api anahtarı yok.
    """
    if not GROQ_API_KEY or GROQ_API_KEY == "YOUR_GROQ_API_KEY":
        return None

    try:
        
        client = Groq(api_key=GROQ_API_KEY)
        completion = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Sen bir web filtreleme asistanısın. Kullanıcı sana bir web sitesi bilgisi verir "
                        "ve bu bir oyun sitesi mi diye sorar. Sadece 'Evet' veya 'Hayır' cevap ver."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Şu web sitesi bir oyun sitesi mi? Sadece 'Evet' veya 'Hayır' olarak yanıtla. "
                        f"Site bilgisi: {site_info}"
                    ),
                },
            ],
            temperature=GROQ_TEMPERATURE,
            max_tokens=GROQ_MAX_TOKENS,
        )
        answer = completion.choices[0].message.content.strip().lower()
        return "evet" in answer
    except Exception as e:
        logger.error(f"Groq isteği başarısız: {e}")
        return None


def fallback_is_gaming_site(site_info: str) -> bool:
    """
    Groq yoksa veya başarısız olursa anahtar kelime tabanlı basit filtreleme yapar.
    """
    domain = extract_domain(site_info)
    if is_whitelisted(domain):
        return False
    d = domain.lower()
    for gd in GAMING_DOMAINS:
        if gd in d:
            return True
    clean = clean_title(site_info).lower()
    for kw in GAME_KEYWORDS:
        if kw in clean:
            return True
    return False


def clean_title(title: str) -> str:
    clean = title
    for b in BROWSERS:
        clean = re.sub(re.escape(f" - {b}"), "", clean, flags=re.I)
        clean = re.sub(re.escape(b), "", clean, flags=re.I)
    return clean.strip()
def close_active_tab() -> None:
    try:
        pyautogui.hotkey("ctrl", "w")
        logger.info("Oyun sitesi tespit edildi! Sekme kapatıldı (Ctrl + W).")
    except Exception as e:
        logger.error(f"Sekme kapatılırken hata oluştu: {e}")


def get_active_window_title() -> Optional[str]:
    try:
        active_window = gw.getActiveWindow()
        if active_window and active_window.title:
            return active_window.title
    except Exception as e:
        logger.debug(f"Pencere başlığı alınırken hata: {e}")
    return None


def monitor_loop() -> None:
    last_title = ""
    logger.info("Tarayıcı takibi başlatıldı... Çıkmak için Ctrl+C tuşlarına basın.")

    while not stop_event.is_set():
        title = get_active_window_title()

        if title and title != last_title:
            if is_browser(title):
                domain = extract_domain(title)
                clean = clean_title(title)

                logger.info(f"Tarayıcıda görüntülenen: {clean}")

                if is_whitelisted(domain):
                    logger.debug(f"Beyaz listedede, atlanıyor: {domain}")
                else:
                    is_game = ask_groq_is_gaming_site(clean)

                    if is_game is None:
                        # Groq yok veya hata -> fallback
                        is_game = fallback_is_gaming_site(clean)
                        if is_game:
                            logger.warning(f"Fallback ile oyun sitesi tespit edildi: {clean}")
                    elif is_game:
                        logger.warning(f"Groq tarafından oyun sitesi olarak belirlendi: {clean}")

                    if is_game:
                        try:
                            active_window = gw.getActiveWindow()
                            if active_window:
                                active_window.activate()
                        except Exception:
                            pass

                        time.sleep(0.2)
                        close_active_tab()

            last_title = title

        time.sleep(CHECK_INTERVAL)

    logger.info("Takip durduruldu.")


def main() -> None:
    print("=" * 60)
    print("Oyun Sitesi Engelleyici - Yapay Zeka Entegrasyonlu")
    print("=" * 60)
    print(f"Desteklenen tarayıcılar: {', '.join(BROWSERS)}")
    print(f"Kontrol aralığı: {CHECK_INTERVAL} saniye")
    print(f"Model: {GROQ_MODEL}")
    print(f"Groq API: {'Aktif' if GROQ_API_KEY and GROQ_API_KEY != 'YOUR_GROQ_API_KEY' else 'Devre dışı (fallback modu)'}")
    print(f"Beyaz liste: {', '.join(WHITELIST)}")
    print("=" * 60)
    print()

    try:
        monitor_loop()
    except KeyboardInterrupt:
        pass
    finally:
        logger.info("Program kapatıldı.")


if __name__ == "__main__":
    main()

