import os
import re
import sys
import time
import json
import threading
import datetime
import tkinter as tk
import urllib.request
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
import mss

IS_WIN = sys.platform == "win32"
if IS_WIN:
    import ctypes
    import winsound
    import winreg
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

MAX_LEN = 280
COLS = 112
ROWS = 8
ROW0_DATA_CELLS = 106
ROW_N_DATA_CELLS = 111

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG_PATH = os.path.join(BASE_DIR, "overlay_config.json")
CACHE_PATH = os.path.join(BASE_DIR, "translation_cache.json")
GLOSSARY_PATH = os.path.join(BASE_DIR, "glossary.json")
RUN_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_REG_NAME = "WoWChatUA"

THEMES = {
    "classic": {
        "name": "Classic Gold",
        "bg": "#0E0C0A", "header": "#1D1710", "tab_idle": "#16120D",
        "tab_act": "#382A16", "input": "#18130D", "border": "#8A6B38",
        "border_lock": "#2E2417", "gold": "#FFD100", "muted": "#8C7F6B",
        "qbtn": "#241D14", "mention": "#2B2110",
    },
    "horde": {
        "name": "Horde Red",
        "bg": "#110909", "header": "#261010", "tab_idle": "#1A0B0B",
        "tab_act": "#4A1818", "input": "#1F0E0E", "border": "#A82B2B",
        "border_lock": "#3D1212", "gold": "#FF5C5C", "muted": "#9E7878",
        "qbtn": "#2B1111", "mention": "#331414",
    },
    "minimal": {
        "name": "Minimalist Dark",
        "bg": "#0A0A0C", "header": "#141418", "tab_idle": "#101014",
        "tab_act": "#262630", "input": "#16161C", "border": "#2E2E3A",
        "border_lock": "#0A0A0C", "gold": "#E2E8F0", "muted": "#71717A",
        "qbtn": "#18181F", "mention": "#1E1E2B",
    },
    "neon": {
        "name": "Neon Cyber",
        "bg": "#090814", "header": "#15122B", "tab_idle": "#100D22",
        "tab_act": "#2A1E5C", "input": "#141029", "border": "#00E5FF",
        "border_lock": "#3A1C71", "gold": "#00F0FF", "muted": "#8B80B0",
        "qbtn": "#1C163B", "mention": "#261645",
    },
}

CHANNEL_META = {
    0: ("І",  "#4CC96A"),
    1: ("П",  "#F7F3E8"),
    2: ("К",  "#FF4B4B"),
    3: ("Гр", "#A8B2FF"),
    4: ("Г",  "#46F05C"),
    5: ("Ш",  "#FF86F4"),
    6: ("З",  "#F5C6A5"),
    7: ("Р",  "#FF881A"),
}

CLASS_COLORS = {
    "WA": "#C79C6E", "PA": "#F58CBA", "HU": "#ABD473", "RO": "#FFF569",
    "PR": "#FFFFFF", "SH": "#0070DE", "MA": "#69CCF0", "WL": "#9482C9",
    "DR": "#FF7D0A", "DK": "#C41F3B", "MO": "#00FF96", "DH": "#A330C9",
}

CHAT_TABS = [
    ("all",     "Усе",   None,   "",   "#FFD100"),
    ("party",   "Гр",    {3, 7}, "/p", "#A8B2FF"),
    ("guild",   "Гільд", {4},    "/g", "#46F05C"),
    ("whisper", "Шеп",   {5},    "/r", "#FF86F4"),
    ("local",   "Пор",   {1, 2}, "/s", "#F7F3E8"),
    ("general", "Заг",   {6},    "/1", "#F5C6A5"),
    ("loot",    "Лут",   {0},    "",   "#4CC96A"),
]

QUICK_CHANNELS = [
    ("Поруч", "/s",  "#F7F3E8"),
    ("Крик",  "/y",  "#FF4B4B"),
    ("Група", "/p",  "#A8B2FF"),
    ("Гільд", "/g",  "#46F05C"),
    ("Шепіт", "/r",  "#FF86F4"),
    ("Заг",   "/1",  "#F5C6A5"),
    ("Торг",  "/2",  "#FFC0CB"),
    ("Рейд",  "/ra", "#FF881A"),
]

RARITY_COLORS = {
    "0": "#9D9D9D", "1": "#FFFFFF", "2": "#1EFF00", "3": "#3FA7FF",
    "4": "#C36BFF", "5": "#FF8000", "6": "#E6CC80", "7": "#00CCFF", "q": "#FFD100",
}

PEEK_KEYS = {
    "tilde": (0xC0, "~ (Тильда зліва від 1)"),
    "lalt":  (0xA4, "Лівий Alt"),
    "xbtn1": (0x05, "Бічна кнопка миші"),
}

DEFAULT_SETTINGS = {
    "font_size": 10,
    "alpha": 0.94,
    "filter_mode": "all",
    "sound_ping": True,
    "idle_fade": False,
    "bilingual": False,
    "hide_from_capture": True,
    "autostart": True,
    "peek_key": "tilde",
    "spam_words": "boost, wts boost, layer, summon, gold selling",
    "theme": "classic",
    "show_loot_in_all": False,
    "quick_bar_open": True,
}

DEFAULT_GLOSSARY = {
    "direct_icase": [
        [r"\bWC\b", "Печери Стогонів (WC)"],
        [r"\bRFC\b", "Вогняна Прірва (RFC)"],
        [r"\bRFK\b", "Лабіринти Іглошкурих (RFK)"],
        [r"\bRFD\b", "Кургани Іглошкурих (RFD)"],
        [r"\bSFK\b", "Фортеця Темного Ікла (SFK)"],
        [r"\bBFD\b", "Непроглядна Безодня (BFD)"],
        [r"\bZF\b", "Зул'Фаррак (ZF)"],
        [r"\bBRD\b", "Глибини Чорної Гори (BRD)"],
        [r"\bUlda\b", "Ульдаман"],
        [r"\bGnomer\b", "Гномреган"],
        [r"\bMara\b", "Мародон"],
        [r"\bStrat\b", "Стратхольм"],
        [r"\bScholo\b", "Некроситет (Scholo)"],
        [r"\bUBRS\b", "Верхня Чорна Гора (UBRS)"],
        [r"\bLBRS\b", "Нижня Чорна Гора (LBRS)"],
        [r"\bBWL\b", "Лігво Чорнокрила (BWL)"],
        [r"\bZG\b", "Зул'Гуруб (ZG)"],
        [r"\bAQ\b", "Ан'Кіраж (AQ)"],
        [r"\bTB\b", "Тандер Блаф (TB)"],
        [r"\bUC\b", "Андерсіті (UC)"],
        [r"\bOrg\b", "Оргріммар"],
        [r"\bBiS\b", "БіС-шмот (BiS)"],
        [r"\bAoE\b", "АоЕ"],
        [r"\bGCD\b", "ГКД"],
        [r"\bLoS\b", "лінія видимості (LoS)"],
        [r"\brDPS\b", "РДД"],
        [r"\bmDPS\b", "МДД"],
        [r"\bDPS\b", "ДД"],
    ],
    "direct_exact": [
        [r"\bSM\b", "Монастир Багряного Ордену (SM)"],
        [r"\bDM\b", "Мертві Копальні (DM)"],
        [r"\bST\b", "Затонулий Храм (ST)"],
        [r"\bMC\b", "Вогняні Надра (MC)"],
        [r"\bSW\b", "Штормград (SW)"],
        [r"\bIF\b", "Айронфордж (IF)"],
        [r"\bCD\b", "КД"],
        [r"\bCC\b", "контроль (CC)"],
    ],
    "slang": [
        [r"\bLF(\d+)M\b", r"Looking for \1 more"],
        [r"\bLFM\b", "Looking for more"],
        [r"\bLFG\b", "Looking for group"],
        [r"\bLF\b", "Looking for"],
        [r"\bWTB\b", "Want to buy"],
        [r"\bWTS\b", "Want to sell"],
        [r"\bWTT\b", "Want to trade"],
        [r"\bPST\b", "whisper me"],
        [r"\bOOM\b", "out of mana"],
        [r"\bomw\b", "on my way"],
        [r"\binc\b", "incoming enemies"],
        [r"\bpat\b", "patrol"],
        [r"\bmb\b", "my bad"],
        [r"\bsry\b", "sorry"],
        [r"\btyvm\b|\bty\b|\bthx\b", "thank you"],
        [r"\bnp\b", "no problem"],
        [r"\byw\b", "you are welcome"],
        [r"\bgg\b", "good game"],
        [r"\bwp\b", "well played"],
        [r"\bgl\b", "good luck"],
        [r"\bhf\b", "have fun"],
        [r"\bgz\b|\bgrats\b", "congratulations"],
        [r"\bdc\b", "disconnected"],
        [r"\bnvm\b", "never mind"],
        [r"\bidk\b", "I don't know"],
        [r"\bimo\b", "in my opinion"],
        [r"\btbh\b", "to be honest"],
        [r"\brn\b", "right now"],
        [r"\bfyi\b", "for your information"],
        [r"\bw8\b", "wait"],
        [r"\bsec\b", "second"],
        [r"\bpls\b|\bplz\b", "please"],
        [r"\brdy\b", "ready"],
        [r"\binv\b", "invite"],
        [r"\bafk\b", "away from keyboard"],
        [r"\bbrb\b", "be right back"],
        [r"\by'?all\b", "you all"],
        [r"\bdung\b", "dungeon"],
        [r"\bwarr\b", "warrior"],
        [r"\bsham\b", "shaman"],
        [r"\block\b", "warlock"],
        [r"\bpala\b|\bpally\b", "paladin"],
        [r"\bhunt\b", "hunter"],
        [r"\brez\b|\bres\b", "resurrect"],
        [r"\bdisp\b", "dispel"],
        [r"\bsumm\b", "summon"],
        [r"\bport\b", "portal"],
        [r"\bpoly\b|\bsheep\b", "polymorph"],
        [r"\bwipe\b", "group wipe"],
        [r"\baggro\b", "threat aggro"],
    ],
    "uk_to_en": [
        [r"\bлабіринти іглошкурих\b|\bрфк\b", "RFK"],
        [r"\bкургани іглошкурих\b|\bрфд\b", "RFD"],
        [r"\bвогняна прірва\b|\bрфц\b", "RFC"],
        [r"\bпечери стогонів\b|\bвц\b", "WC"],
        [r"\bсфк\b", "SFK"],
        [r"\bбфд\b", "BFD"],
        [r"\bзф\b", "ZF"],
        [r"\bбрд\b", "BRD"],
        [r"\bв пп\b|\bу пп\b|\bв приват\b|\bу приват\b", "pst"],
        [r"\bдд\b", "dps"],
        [r"\bхіла\b|\bхілер\b|\bхіл\b", "healer"],
        [r"\bтанка\b|\bтанк\b", "tank"],
        [r"\bнемає мани\b|\bнема мани\b", "OOM"],
        [r"\bданж\b|\bінст\b", "dungeon"],
    ],
}

LINK_RE = re.compile(r"(?:~([0-7q]))?\[([^\[\]]{1,80})\]")
PLAIN_BRACKET_RE = re.compile(r"\[([^\[\]]{1,100})\]")
WOW_MARKUP_RE = re.compile(r"\|cn[^:]+:|\|c[0-9a-fA-F]{8}|\|r|\|T[^|]*\|t|\|A[^|]*\|a")
MONEY_LOOT_RE = re.compile(r"^(You loot|Your share of the loot is)\s+(.+?)\.?$", re.IGNORECASE)
REPEAT_SUFFIX_RE = re.compile(r"\s*\(x(\d+)\)$")
CYRILLIC_RE = re.compile(r"[\u0400-\u04FF]")
UKR_SPECIFIC_RE = re.compile(r"[іІїЇєЄґҐ]")
NON_UKR_CYR_RE = re.compile(r"[\u044b\u042b\u044d\u042d\u044a\u042a\u0451\u0401]")
LATIN_RE = re.compile(r"[A-Za-z]{2,}")
CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffd]")
VALID_CHAR_RE = re.compile(r"[\x20-\x7e\u0400-\u04FF«»—–’…№\n\r\t]")
CLASS_AUTHOR_RE = re.compile(r"^\^([A-Z]{2})\^(.+)$")
DUP_INFO_RE = re.compile(
    r"^(?:~[0-7q])?\[(?:\d+\.|Party|Party Leader|Guild|Officer|Raid|Raid Leader|Raid Warning|Instance|Whisper|Група|Лідер групи|Гільдія|Рейд|Шепіт)"
    r"|^(?:~[0-7q])?\[[^\[\]]{1,40}\]\s+(?:says|yells|whispers|каже|кричить|шепоче):",
    re.IGNORECASE,
)

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WDA_NONE = 0x00000000
WDA_EXCLUDEFROMCAPTURE = 0x00000011
VK_PRIOR = 0x21
VK_NEXT = 0x22
VK_END = 0x23
VK_F7 = 0x76
VK_F8 = 0x77
VK_F9 = 0x78
VK_F10 = 0x79
IDLE_FADE_SECONDS = 22.0
ERROR_ALREADY_EXISTS = 183


def atomic_write_json(path, data, indent=None):
    tmp_path = path + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=indent)
        os.replace(tmp_path, path)
    except Exception:
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass


def load_glossary():
    if not os.path.exists(GLOSSARY_PATH):
        atomic_write_json(GLOSSARY_PATH, DEFAULT_GLOSSARY, indent=2)
        return DEFAULT_GLOSSARY
    try:
        with open(GLOSSARY_PATH, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            out = {}
            for k, default_val in DEFAULT_GLOSSARY.items():
                val = loaded.get(k)
                out[k] = val if isinstance(val, list) else default_val
            return out
    except Exception:
        pass
    return DEFAULT_GLOSSARY


GLOSSARY = load_glossary()


def acquire_single_instance_mutex():
    if not IS_WIN:
        return True
    try:
        mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "WoWChatUA_SingleInstance_Mutex")
        if ctypes.windll.kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
            return False
        acquire_single_instance_mutex._handle = mutex
    except Exception:
        pass
    return True


def set_windows_autostart(enable):
    if not IS_WIN:
        return
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_SET_VALUE)
        if enable:
            if getattr(sys, "frozen", False):
                cmd = f'"{os.path.abspath(sys.executable)}" --autostart'
            else:
                pyw = sys.executable.replace("python.exe", "pythonw.exe")
                if not os.path.exists(pyw):
                    pyw = sys.executable
                cmd = f'"{pyw}" "{os.path.abspath(__file__)}" --autostart'
            winreg.SetValueEx(key, RUN_REG_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, RUN_REG_NAME)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
    except Exception:
        pass


def get_tk_hwnd(tk_root):
    tk_root.update_idletasks()
    return ctypes.windll.user32.GetParent(tk_root.winfo_id()) or tk_root.winfo_id()


def set_click_through(tk_root, enable):
    if not IS_WIN:
        return
    hwnd = get_tk_hwnd(tk_root)
    style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    if enable:
        style |= WS_EX_LAYERED | WS_EX_TRANSPARENT
    else:
        style &= ~WS_EX_TRANSPARENT
    ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)


def set_exclude_from_capture(tk_root, enable):
    if not IS_WIN:
        return
    try:
        hwnd = get_tk_hwnd(tk_root)
        affinity = WDA_EXCLUDEFROMCAPTURE if enable else WDA_NONE
        ctypes.windll.user32.SetWindowDisplayAffinity(hwnd, affinity)
    except Exception:
        pass


def get_foreground_hwnd():
    return ctypes.windll.user32.GetForegroundWindow() if IS_WIN else 0


def get_window_title(hwnd):
    if not IS_WIN or not hwnd:
        return ""
    length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(length + 1)
    ctypes.windll.user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def force_focus_hwnd(target_hwnd):
    if not IS_WIN or not target_hwnd:
        return
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        fg_hwnd = user32.GetForegroundWindow()
        fg_tid = user32.GetWindowThreadProcessId(fg_hwnd, None) if fg_hwnd else 0
        cur_tid = kernel32.GetCurrentThreadId()
        attached = False
        if fg_tid and fg_tid != cur_tid:
            attached = bool(user32.AttachThreadInput(fg_tid, cur_tid, True))
        user32.BringWindowToTop(target_hwnd)
        user32.SetForegroundWindow(target_hwnd)
        user32.SetFocus(target_hwnd)
        if attached:
            user32.AttachThreadInput(fg_tid, cur_tid, False)
    except Exception:
        pass


def is_garbled_packet(text):
    if not text or CTRL_CHARS_RE.search(text):
        return True
    valid = len(VALID_CHAR_RE.findall(text))
    return (valid / max(1, len(text))) < 0.85


def is_already_ukrainian(text):
    clean = LINK_RE.sub("", text)
    if NON_UKR_CYR_RE.search(clean):
        return False
    if UKR_SPECIFIC_RE.search(clean) and not LATIN_RE.search(clean):
        return True
    return False


def try_fast_uk_loot(text):
    m = MONEY_LOOT_RE.match(text.strip())
    if not m:
        return None
    prefix_en, amount = m.group(1).lower(), m.group(2)
    if not re.search(r"\b(Gold|Silver|Copper)\b", amount, flags=re.IGNORECASE):
        return None
    uk_amount = re.sub(r"\bGold\b", "золота", amount, flags=re.IGNORECASE)
    uk_amount = re.sub(r"\bSilver\b", "срібла", uk_amount, flags=re.IGNORECASE)
    uk_amount = re.sub(r"\bCopper\b", "міді", uk_amount, flags=re.IGNORECASE)
    if "share" in prefix_en:
        return f"Ваша частка здобичі: {uk_amount}"
    return f"Ви підібрали {uk_amount}"


def preprocess_wow_text(text):
    rarities = []
    placeholders = {}

    def strip_rarity(m):
        rarities.append(m.group(1) or "q")
        return f"[{m.group(2)}]"

    cleaned = LINK_RE.sub(strip_rarity, text)

    def store(val):
        key = f"ZXQ{len(placeholders)}ZXQ"
        placeholders[key] = val
        return key

    for pattern, ukr_name in GLOSSARY.get("direct_exact", []):
        cleaned = re.sub(pattern, lambda m, u=ukr_name: store(u), cleaned)

    for pattern, ukr_name in GLOSSARY.get("direct_icase", []):
        cleaned = re.sub(pattern, lambda m, u=ukr_name: store(u), cleaned, flags=re.IGNORECASE)

    for pattern, replacement in GLOSSARY.get("slang", []):
        cleaned = re.sub(pattern, replacement, cleaned, flags=re.IGNORECASE)

    return cleaned, placeholders, rarities


def restore_wow_tokens(translated, placeholders, rarities):
    result = translated
    for key, original_val in placeholders.items():
        result = re.sub(re.escape(key), lambda _: original_val, result, flags=re.IGNORECASE)

    idx = [0]

    def attach_rarity(m):
        if idx[0] < len(rarities):
            code = rarities[idx[0]]
            idx[0] += 1
            return f"~{code}[{m.group(1)}]"
        return m.group(0)

    return PLAIN_BRACKET_RE.sub(attach_rarity, result)


def preprocess_uk_reply(text):
    placeholders = {}

    def store(val):
        key = f"ZXQ{len(placeholders)}ZXQ"
        placeholders[key] = val
        return key

    prepped = text.strip()
    for pattern, en_term in GLOSSARY.get("uk_to_en", []):
        prepped = re.sub(pattern, lambda m, e=en_term: store(e), prepped, flags=re.IGNORECASE)
    return prepped, placeholders


def restore_reply_tokens(translated, placeholders):
    result = translated
    for key, original_val in placeholders.items():
        result = re.sub(re.escape(key), lambda _: original_val, result, flags=re.IGNORECASE)
    return result.strip()


def http_translate(prepped, src_lang, dst_lang):
    encoded = urllib.parse.quote(prepped)
    g_url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl={src_lang}&tl={dst_lang}&dt=t&q={encoded}"
    for attempt in range(2):
        try:
            req = urllib.request.Request(g_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                out = "".join(part[0] for part in data[0] if part[0])
                if out:
                    return out
        except Exception:
            if attempt == 0:
                time.sleep(0.3)

    mm_src = "en" if src_lang == "auto" and dst_lang == "uk" else ("uk" if src_lang == "auto" else src_lang)
    mm_url = f"https://api.mymemory.translated.net/get?q={encoded}&langpair={mm_src}|{dst_lang}"
    req = urllib.request.Request(mm_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=4.0) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        out = data.get("responseData", {}).get("translatedText", "")
        if out:
            return out
    raise RuntimeError("Translation API unavailable")


class TranslationCache:
    def __init__(self, path, max_items=2000):
        self.path = path
        self.max_items = max_items
        self.lock = threading.Lock()
        self.data = {}
        self._dirty_count = 0
        self._load()

    def _load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    self.data = loaded
            except Exception:
                self.data = {}

    def get(self, key):
        with self.lock:
            return self.data.get(key)

    def put(self, key, value):
        with self.lock:
            if len(self.data) >= self.max_items:
                for k in list(self.data.keys())[:200]:
                    self.data.pop(k, None)
            self.data[key] = value
            self._dirty_count += 1
            if self._dirty_count >= 10:
                self._dirty_count = 0
                self._save_unlocked()

    def save(self):
        with self.lock:
            self._save_unlocked()

    def _save_unlocked(self):
        atomic_write_json(self.path, self.data)


class WoWChatOverlay:
    def __init__(self, silent_start=False):
        self.root = tk.Tk()
        self.root.title("WoW Chat UA Overlay")
        self.root.attributes("-topmost", True)
        self.root.overrideredirect(True)

        self.settings = dict(DEFAULT_SETTINGS)
        self.geom_cfg = None
        self.load_config()
        set_windows_autostart(bool(self.settings.get("autostart", True)))

        self.cache = TranslationCache(CACHE_PATH)
        self.executor = ThreadPoolExecutor(max_workers=3)
        self.reply_history = []
        self.history_idx = -1

        self.messages = []
        self.msg_seq = 0
        self.active_tab = "all"
        self.unread_tabs = set()
        self.author_tags = {}
        self.last_whisper_author = ""

        self.locked = False
        self.manual_hidden = False
        self.alt_tab_hidden = False
        self.peek_hidden = False
        self.wow_active = False
        self.auto_scroll = True
        self.has_unread_below = False
        self._scroll_job = None

        self.reply_win = None
        self.reply_entry = None
        self.reply_prefix = ""
        self.settings_win = None
        self._wow_hwnd = 0
        self.last_translated_raw = ""
        self.last_translated_time = 0.0
        self.last_msg_time = time.time()
        self.player_name = ""
        self.player_first_word = ""
        self._drag_x = 0
        self._drag_y = 0
        self._resize_start = None

        t = self._theme()
        self.root.configure(bg=t["border"])
        self.root.geometry(self.get_initial_geometry())
        self.root.attributes("-alpha", float(self.settings["alpha"]))

        self.frame = tk.Frame(self.root, bg=t["bg"])
        self.frame.pack(expand=True, fill=tk.BOTH, padx=1, pady=1)

        self.header = tk.Frame(self.frame, bg=t["header"], height=26)
        self.header.pack(fill=tk.X)

        self.close_btn = tk.Button(
            self.header, text="✕", command=self.on_close,
            bg=t["header"], fg="#FF6B6B", activebackground="#331E18",
            bd=0, font=("Segoe UI", 10, "bold"), padx=6, cursor="hand2"
        )
        self.close_btn.pack(side=tk.RIGHT)

        self.settings_btn = tk.Button(
            self.header, text="⚙", command=self.open_settings,
            bg=t["header"], fg=t["gold"], activebackground=t["tab_act"],
            bd=0, font=("Segoe UI", 10), padx=5, cursor="hand2"
        )
        self.settings_btn.pack(side=tk.RIGHT, padx=2)

        self.lock_btn = tk.Button(
            self.header, text="🔒 Закріпити (F9)", command=self.toggle_lock,
            bg=t["tab_act"], fg=t["gold"], activebackground=t["qbtn"],
            bd=0, font=("Georgia", 8, "bold"), padx=7, pady=2, cursor="hand2"
        )
        self.lock_btn.pack(side=tk.RIGHT, padx=3, pady=2)

        self.title_label = tk.Label(
            self.header, text=" ⚔ WoW Чат UA",
            fg=t["gold"], bg=t["header"], font=("Georgia", 9, "bold")
        )
        self.title_label.pack(side=tk.LEFT, padx=5)

        for widget in (self.header, self.title_label):
            widget.bind("<Button-1>", self.start_move)
            widget.bind("<B1-Motion>", self.do_move)
            widget.bind("<ButtonRelease-1>", lambda e: self.save_config())

        self.body = tk.Frame(self.frame, bg=t["bg"])
        self.body.pack(expand=True, fill=tk.BOTH)

        self.text_area = tk.Text(
            self.body, bg=t["bg"], fg="#F7F3E8",
            font=("Trebuchet MS", int(self.settings["font_size"])),
            wrap=tk.WORD, bd=0, padx=9, pady=6, state=tk.DISABLED,
            cursor="arrow", spacing1=1, spacing3=2, highlightthickness=0
        )
        self.text_area.pack(expand=True, fill=tk.BOTH)
        self.text_area.bind("<MouseWheel>", self._on_tk_wheel)

        self._configure_tags()

        self.grip = tk.Label(
            self.frame, text="◢", fg=t["border"], bg=t["bg"],
            font=("Segoe UI", 9), cursor="size_nw_se"
        )
        self.grip.place(relx=1.0, rely=1.0, anchor="se")
        self.grip.bind("<Button-1>", self.start_resize)
        self.grip.bind("<B1-Motion>", self.do_resize)
        self.grip.bind("<ButtonRelease-1>", lambda e: self.save_config())

        self.tab_buttons = {}
        self.quick_buttons = []
        self._build_tab_bar()

        set_exclude_from_capture(self.root, bool(self.settings["hide_from_capture"]))
        set_exclude_from_capture(self.tab_win, bool(self.settings["hide_from_capture"]))

        self._init_bottom_padding()
        self.add_status("info", "WoWChatUA v2.0 запущено — прокрутка: ↑/↓/⤓, колесо по верхній панелі або PgUp/PgDn.")

        if silent_start:
            self.toggle_lock()
            self.alt_tab_hidden = True
            self.root.withdraw()
            self.tab_win.withdraw()

        threading.Thread(target=self.watch_pixels, daemon=True).start()
        if IS_WIN:
            threading.Thread(target=self.watch_hotkeys, daemon=True).start()
            self.root.after(300, self.check_window_state)

        self.root.mainloop()

    def _theme(self):
        return THEMES.get(self.settings.get("theme", "classic"), THEMES["classic"])

    def _apply_theme(self):
        t = self._theme()
        self.root.configure(bg=t["border_lock"] if self.locked else t["border"])
        self.frame.configure(bg=t["bg"])
        self.header.configure(bg=t["header"])
        self.close_btn.configure(bg=t["header"])
        self.settings_btn.configure(bg=t["header"], fg=t["gold"], activebackground=t["tab_act"])
        self.lock_btn.configure(bg=t["tab_act"], fg=t["gold"], activebackground=t["qbtn"])
        self.title_label.configure(bg=t["header"], fg=t["gold"])
        self.body.configure(bg=t["bg"])
        self.text_area.configure(bg=t["bg"])
        self.grip.configure(bg=t["bg"], fg=t["border"])
        self.tab_win.configure(bg=t["border"])
        self.tab_outer.configure(bg=t["header"])
        self.quick_row.configure(bg=t["bg"])
        self.tab_row.configure(bg=t["header"])
        for qb in self.quick_buttons:
            qb.configure(bg=t["qbtn"], activebackground=t["tab_act"])
        for sb in (self.scroll_up_btn, self.scroll_dn_btn, self.scroll_end_btn, self.toggle_q_btn):
            sb.configure(bg=t["tab_idle"], fg=t["gold"], activebackground=t["tab_act"])
        self._configure_tags()
        self._refresh_tab_styles()
        self._refresh_scroll_indicator()

    def _build_tab_bar(self):
        t = self._theme()
        tw = tk.Toplevel(self.root)
        tw.title("WoW Chat UA Tabs")
        tw.attributes("-topmost", True)
        tw.attributes("-alpha", 0.94)
        tw.overrideredirect(True)
        tw.configure(bg=t["border"])
        self.tab_win = tw

        self.tab_outer = tk.Frame(tw, bg=t["header"])
        self.tab_outer.pack(expand=True, fill=tk.BOTH, padx=1, pady=1)

        self.quick_row = tk.Frame(self.tab_outer, bg=t["bg"])
        for label, prefix, color in QUICK_CHANNELS:
            qbtn = tk.Button(
                self.quick_row, text=label,
                command=lambda p=prefix, l=label: self._open_quick_channel(p, l),
                bg=t["qbtn"], fg=color, activebackground=t["tab_act"], activeforeground=color,
                bd=0, font=("Trebuchet MS", 8, "bold"), padx=3, pady=1, cursor="hand2"
            )
            qbtn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 1))
            qbtn.bind("<MouseWheel>", self._on_tk_wheel)
            self.quick_buttons.append(qbtn)

        if self.settings.get("quick_bar_open", True):
            self.quick_row.pack(fill=tk.X, pady=(0, 1))

        self.tab_row = tk.Frame(self.tab_outer, bg=t["header"])
        self.tab_row.pack(fill=tk.X)

        for key, label, _, _, color in CHAT_TABS:
            btn = tk.Button(
                self.tab_row, text=label,
                command=lambda k=key: self.select_tab(k),
                bg=t["tab_act"] if key == self.active_tab else t["tab_idle"],
                fg=color, activebackground=t["tab_act"], activeforeground=color,
                bd=0, font=("Trebuchet MS", 8, "bold"), padx=4, pady=2, cursor="hand2"
            )
            btn.pack(side=tk.LEFT, padx=(0, 1))
            btn.bind("<MouseWheel>", self._on_tk_wheel)
            self.tab_buttons[key] = (btn, label, color)

        self.write_btn = tk.Button(
            self.tab_row, text="✉",
            command=self.open_reply_for_active_tab,
            bg="#2E4A24", fg="#D9FFD0", activebackground="#3E6330",
            bd=0, font=("Segoe UI", 8, "bold"), padx=5, pady=1, cursor="hand2"
        )
        self.write_btn.pack(side=tk.RIGHT, padx=(1, 0))

        self.toggle_q_btn = tk.Button(
            self.tab_row, text="▼" if self.settings.get("quick_bar_open", True) else "▲",
            command=self.toggle_quick_bar,
            bg=t["tab_idle"], fg=t["gold"], activebackground=t["tab_act"],
            bd=0, font=("Segoe UI", 7, "bold"), padx=3, pady=2, cursor="hand2"
        )
        self.toggle_q_btn.pack(side=tk.RIGHT, padx=(1, 0))

        self.scroll_end_btn = tk.Button(
            self.tab_row, text="⤓", command=self.scroll_to_bottom,
            bg=t["tab_idle"], fg=t["gold"], activebackground=t["tab_act"],
            bd=0, font=("Segoe UI", 8, "bold"), padx=3, pady=1, cursor="hand2"
        )
        self.scroll_end_btn.pack(side=tk.RIGHT, padx=(1, 0))

        self.scroll_dn_btn = tk.Button(
            self.tab_row, text="↓",
            bg=t["tab_idle"], fg=t["gold"], activebackground=t["tab_act"],
            bd=0, font=("Segoe UI", 8, "bold"), padx=3, pady=1, cursor="hand2"
        )
        self.scroll_dn_btn.pack(side=tk.RIGHT, padx=(1, 0))
        self.scroll_dn_btn.bind("<ButtonPress-1>", lambda e: self._start_hold_scroll(2))
        self.scroll_dn_btn.bind("<ButtonRelease-1>", self._stop_hold_scroll)

        self.scroll_up_btn = tk.Button(
            self.tab_row, text="↑",
            bg=t["tab_idle"], fg=t["gold"], activebackground=t["tab_act"],
            bd=0, font=("Segoe UI", 8, "bold"), padx=3, pady=1, cursor="hand2"
        )
        self.scroll_up_btn.pack(side=tk.RIGHT, padx=(1, 0))
        self.scroll_up_btn.bind("<ButtonPress-1>", lambda e: self._start_hold_scroll(-2))
        self.scroll_up_btn.bind("<ButtonRelease-1>", self._stop_hold_scroll)

        for w in (tw, self.tab_outer, self.quick_row, self.tab_row,
                  self.scroll_up_btn, self.scroll_dn_btn, self.scroll_end_btn,
                  self.toggle_q_btn, self.write_btn):
            w.bind("<MouseWheel>", self._on_tk_wheel)

        self._sync_tab_bar_position()

    def _open_quick_channel(self, prefix, label):
        if prefix == "/r" and self.last_whisper_author:
            self.open_reply_popup(whisper_target=self.last_whisper_author)
        else:
            self.open_reply_popup(channel_prefix=prefix, channel_label=label)

    def toggle_quick_bar(self):
        is_open = not bool(self.settings.get("quick_bar_open", True))
        self.settings["quick_bar_open"] = is_open
        if is_open:
            self.quick_row.pack(fill=tk.X, pady=(0, 1), before=self.tab_row)
            self.toggle_q_btn.configure(text="▼")
        else:
            self.quick_row.pack_forget()
            self.toggle_q_btn.configure(text="▲")
        self._sync_tab_bar_position()
        self.save_config()
        if self._wow_hwnd:
            force_focus_hwnd(self._wow_hwnd)

    def _sync_tab_bar_position(self):
        if not hasattr(self, "tab_win"):
            return
        self.root.update_idletasks()
        x = self.root.winfo_x()
        y = self.root.winfo_y()
        w = max(380, self.root.winfo_width())
        bar_h = 48 if self.settings.get("quick_bar_open", True) else 24
        self.tab_win.geometry(f"{w}x{bar_h}+{x}+{max(0, y - bar_h - 1)}")

    def _refresh_scroll_indicator(self):
        t = self._theme()
        if self.has_unread_below and not self.auto_scroll:
            self.scroll_end_btn.configure(text="⤓•", bg=t["tab_act"], fg="#FFD100")
        else:
            self.scroll_end_btn.configure(text="⤓", bg=t["tab_idle"], fg=t["gold"])

    def _on_tk_wheel(self, event):
        lines = -3 if event.delta > 0 else 3
        self.scroll_chat(lines)
        return "break"

    def scroll_chat(self, lines):
        self.text_area.yview_scroll(lines, "units")
        _, bottom = self.text_area.yview()
        self.auto_scroll = (bottom >= 0.99)
        if self.auto_scroll:
            self.has_unread_below = False
        self._refresh_scroll_indicator()

    def scroll_to_bottom(self):
        self.auto_scroll = True
        self.has_unread_below = False
        self.text_area.see(tk.END)
        self._refresh_scroll_indicator()
        if self._wow_hwnd:
            force_focus_hwnd(self._wow_hwnd)

    def _start_hold_scroll(self, lines):
        self._stop_hold_scroll()
        self.scroll_chat(lines)
        self._scroll_job = self.root.after(70, lambda: self._hold_scroll_tick(lines))

    def _hold_scroll_tick(self, lines):
        self.scroll_chat(lines)
        self._scroll_job = self.root.after(55, lambda: self._hold_scroll_tick(lines))

    def _stop_hold_scroll(self, event=None):
        if self._scroll_job is not None:
            try:
                self.root.after_cancel(self._scroll_job)
            except Exception:
                pass
            self._scroll_job = None
        if self._wow_hwnd:
            force_focus_hwnd(self._wow_hwnd)

    def select_tab(self, tab_key):
        self.active_tab = tab_key
        self.unread_tabs.discard(tab_key)
        self.auto_scroll = True
        self.has_unread_below = False
        self._refresh_tab_styles()
        self._refresh_scroll_indicator()
        self._rerender_chat()
        if self._wow_hwnd:
            force_focus_hwnd(self._wow_hwnd)

    def _refresh_tab_styles(self):
        t = self._theme()
        for key, (btn, base_label, color) in self.tab_buttons.items():
            is_act = (key == self.active_tab)
            has_unread = (key in self.unread_tabs) and (not is_act)
            btn.configure(
                text=(f"{base_label}•" if has_unread else base_label),
                bg=t["tab_act"] if is_act else t["tab_idle"],
                fg=t["gold"] if has_unread else color,
            )

    def _get_tab_meta(self, tab_key):
        for item in CHAT_TABS:
            if item[0] == tab_key:
                return item
        return CHAT_TABS[0]

    def _msg_matches_tab(self, ch_id, tab_key):
        if tab_key == "all":
            if ch_id == 0 and not self.settings.get("show_loot_in_all", False):
                return False
            return True
        _, _, allowed, _, _ = self._get_tab_meta(tab_key)
        return (allowed is None) or (ch_id in allowed)

    def open_reply_for_active_tab(self):
        _, label, _, prefix, _ = self._get_tab_meta(self.active_tab)
        self._open_quick_channel(prefix, label)

    def _configure_tags(self):
        t = self._theme()
        fs = int(self.settings["font_size"])
        self.text_area.configure(font=("Trebuchet MS", fs))
        self.text_area.tag_config("time", foreground=t["muted"], font=("Trebuchet MS", max(8, fs - 1)))
        self.text_area.tag_config("info", foreground=t["gold"], font=("Georgia", max(8, fs - 1), "italic"))
        self.text_area.tag_config("copied", foreground="#6EE7B7", font=("Trebuchet MS", max(8, fs - 1), "bold"))
        self.text_area.tag_config("orig", foreground="#7B7366", font=("Trebuchet MS", max(8, fs - 2), "italic"))
        self.text_area.tag_config("err", foreground="#FF7B7B", font=("Trebuchet MS", max(8, fs - 1)))
        self.text_area.tag_config("mention_bg", background=t["mention"])

        for ch_id, (_, color) in CHANNEL_META.items():
            self.text_area.tag_config(f"ch_{ch_id}", foreground=color)
            self.text_area.tag_config(f"ch_{ch_id}_badge", foreground=color, font=("Georgia", max(8, fs - 1), "bold"))
            self.text_area.tag_config(f"ch_{ch_id}_author", foreground=color, font=("Georgia", fs, "bold"))

        for ccode, ccolor in CLASS_COLORS.items():
            self.text_area.tag_config(f"cls_{ccode}", foreground=ccolor, font=("Georgia", fs, "bold"))

        for code, color in RARITY_COLORS.items():
            tag_name = f"rarity_{code}"
            self.text_area.tag_config(tag_name, foreground=color, font=("Trebuchet MS", fs, "bold"))
            self.text_area.tag_raise(tag_name)

    def _init_bottom_padding(self):
        self.text_area.configure(state=tk.NORMAL)
        self.text_area.insert("1.0", "\n" * 18)
        self.text_area.see(tk.END)
        self.text_area.configure(state=tk.DISABLED)

    def clear_status_lines(self, tags=("info", "err")):
        self.text_area.configure(state=tk.NORMAL)
        for tag in tags:
            ranges = self.text_area.tag_ranges(tag)
            for i in range(len(ranges) - 2, -1, -2):
                start = self.text_area.index(f"{ranges[i]} linestart")
                end = self.text_area.index(f"{ranges[i + 1]} lineend + 1c")
                self.text_area.delete(start, end)
        if self.auto_scroll:
            self.text_area.see(tk.END)
        self.text_area.configure(state=tk.DISABLED)

    def load_config(self):
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                if all(k in cfg for k in ("w", "h", "x", "y")):
                    self.geom_cfg = cfg
                for k, v in DEFAULT_SETTINGS.items():
                    if k in cfg:
                        self.settings[k] = cfg[k]
            except Exception:
                pass

    def get_initial_geometry(self):
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        if self.geom_cfg:
            c = self.geom_cfg
            w = max(380, min(int(c["w"]), sw))
            h = max(120, min(int(c["h"]), sh - 60))
            x = max(0, min(int(c["x"]), sw - 120))
            y = max(55, min(int(c["y"]), sh - 80))
            return f"{w}x{h}+{x}+{y}"
        return f"480x230+14+{max(60, sh - 260)}"

    def save_config(self):
        try:
            cfg = dict(self.settings)
            cfg.update({
                "w": self.root.winfo_width(),
                "h": self.root.winfo_height(),
                "x": self.root.winfo_x(),
                "y": self.root.winfo_y(),
            })
            atomic_write_json(CONFIG_PATH, cfg, indent=2)
        except Exception:
            pass

    def on_close(self):
        self.save_config()
        self.cache.save()
        try:
            self.executor.shutdown(wait=False)
        except Exception:
            pass
        self.root.destroy()

    def start_move(self, event):
        self._drag_x = event.x
        self._drag_y = event.y

    def do_move(self, event):
        if self.locked:
            return
        x = self.root.winfo_x() + (event.x - self._drag_x)
        y = self.root.winfo_y() + (event.y - self._drag_y)
        self.root.geometry(f"+{x}+{y}")
        self._sync_tab_bar_position()

    def start_resize(self, event):
        self._resize_start = (event.x_root, event.y_root, self.root.winfo_width(), self.root.winfo_height())

    def do_resize(self, event):
        if self.locked or not self._resize_start:
            return
        sx, sy, sw, sh = self._resize_start
        nw = max(380, sw + (event.x_root - sx))
        nh = max(120, sh + (event.y_root - sy))
        self.root.geometry(f"{nw}x{nh}+{self.root.winfo_x()}+{self.root.winfo_y()}")
        self._sync_tab_bar_position()

    def toggle_lock(self):
        t = self._theme()
        self.locked = not self.locked
        if self.locked:
            self.save_config()
            self.header.pack_forget()
            self.grip.place_forget()
            self.root.configure(bg=t["border_lock"])
            self.root.attributes("-alpha", float(self.settings["alpha"]))
            set_click_through(self.root, True)
        else:
            set_click_through(self.root, False)
            self.header.pack(fill=tk.X, before=self.body)
            self.grip.place(relx=1.0, rely=1.0, anchor="se")
            self.root.configure(bg=t["border"])
            self.root.attributes("-alpha", float(self.settings["alpha"]))
        set_exclude_from_capture(self.root, bool(self.settings["hide_from_capture"]))
        set_exclude_from_capture(self.tab_win, bool(self.settings["hide_from_capture"]))
        self._sync_tab_bar_position()

    def toggle_manual_hide(self):
        self.manual_hidden = not self.manual_hidden
        self._apply_visibility()

    def set_peek_state(self, active):
        if active != self.peek_hidden:
            self.peek_hidden = active
            self._apply_visibility()

    def open_settings(self):
        if self.settings_win is not None and self.settings_win.winfo_exists():
            self.settings_win.lift()
            return

        t = self._theme()
        win = tk.Toplevel(self.root)
        win.title("⚙ Налаштування WoW Чат UA")
        win.attributes("-topmost", True)
        if IS_WIN:
            win.attributes("-toolwindow", True)
        win.configure(bg=t["bg"])
        win.resizable(False, False)
        self.settings_win = win

        def lbl(txt):
            return tk.Label(win, text=txt, fg=t["gold"], bg=t["bg"], font=("Georgia", 9, "bold"), anchor="w")

        lbl("Тема оформлення:").pack(fill=tk.X, padx=14, pady=(10, 2))
        theme_var = tk.StringVar(value=self.settings.get("theme", "classic"))
        t_frame = tk.Frame(win, bg=t["bg"])
        t_frame.pack(fill=tk.X, padx=14)
        for tkey, tdata in THEMES.items():
            tk.Radiobutton(
                t_frame, text=tdata["name"].split()[0], value=tkey, variable=theme_var,
                bg=t["bg"], fg="#F7F3E8", selectcolor=t["header"], activebackground=t["bg"],
                font=("Trebuchet MS", 9),
                command=lambda: self._apply_live_settings(theme=theme_var.get())
            ).pack(side=tk.LEFT, padx=3)

        lbl("Розмір шрифту:").pack(fill=tk.X, padx=14, pady=(6, 0))
        font_var = tk.IntVar(value=int(self.settings["font_size"]))
        tk.Scale(
            win, from_=9, to=14, orient=tk.HORIZONTAL, variable=font_var,
            bg=t["bg"], fg="#FFFFFF", troughcolor=t["header"], highlightthickness=0,
            command=lambda _: self._apply_live_settings(font_size=font_var.get())
        ).pack(fill=tk.X, padx=14)

        lbl("Непрозорість фону:").pack(fill=tk.X, padx=14, pady=(4, 0))
        alpha_var = tk.DoubleVar(value=float(self.settings["alpha"]))
        tk.Scale(
            win, from_=0.60, to=1.00, resolution=0.02, orient=tk.HORIZONTAL, variable=alpha_var,
            bg=t["bg"], fg="#FFFFFF", troughcolor=t["header"], highlightthickness=0,
            command=lambda _: self._apply_live_settings(alpha=alpha_var.get())
        ).pack(fill=tk.X, padx=14)

        lbl("Клавіша «підгляду» під чат (тримати):").pack(fill=tk.X, padx=14, pady=(6, 2))
        peek_var = tk.StringVar(value=self.settings.get("peek_key", "tilde"))
        p_frame = tk.Frame(win, bg=t["bg"])
        p_frame.pack(fill=tk.X, padx=14)
        for pkey, (_, plabel) in PEEK_KEYS.items():
            short = plabel.split(" (")[0]
            tk.Radiobutton(
                p_frame, text=short, value=pkey, variable=peek_var,
                bg=t["bg"], fg="#F7F3E8", selectcolor=t["header"], activebackground=t["bg"],
                font=("Trebuchet MS", 9),
                command=lambda: self._apply_live_settings(peek_key=peek_var.get())
            ).pack(side=tk.LEFT, padx=3)

        checks = [
            ("autostart", "Запускати разом із Windows (автоматично для WoW)"),
            ("show_loot_in_all", "Показувати лут і системні у вкладці «Усе»"),
            ("sound_ping", "Звуковий пінг на шепіт / згадку ніка"),
            ("idle_fade", "М'яке затухання фону в тиші"),
            ("bilingual", "Двомовний режим (оригінал під перекладом)"),
            ("hide_from_capture", "Прихована сітка під чатом (WDA)"),
        ]
        for key, text in checks:
            var = tk.BooleanVar(value=bool(self.settings.get(key, False)))
            tk.Checkbutton(
                win, text=text, variable=var, bg=t["bg"], fg="#F7F3E8",
                selectcolor=t["header"], activebackground=t["bg"], anchor="w",
                font=("Trebuchet MS", 9),
                command=lambda k=key, v=var: self._apply_live_settings(**{k: v.get()})
            ).pack(fill=tk.X, padx=14, pady=1)

        lbl("Антиспам (слова через кому):").pack(fill=tk.X, padx=14, pady=(6, 2))
        spam_entry = tk.Entry(
            win, bg=t["input"], fg="#FFFFFF", insertbackground=t["gold"],
            font=("Trebuchet MS", 9), bd=0, highlightbackground=t["border"], highlightthickness=1
        )
        spam_entry.insert(0, str(self.settings["spam_words"]))
        spam_entry.pack(fill=tk.X, padx=14, pady=(0, 10), ipady=4)

        def save_and_close():
            self.settings["spam_words"] = spam_entry.get().strip()
            self.save_config()
            win.destroy()

        tk.Button(
            win, text="Зберегти і закрити", command=save_and_close,
            bg=t["tab_act"], fg=t["gold"], activebackground=t["qbtn"],
            font=("Georgia", 9, "bold"), bd=0, pady=6, cursor="hand2"
        ).pack(fill=tk.X, padx=14, pady=(0, 12))

        win.update_idletasks()
        req_w = max(380, win.winfo_reqwidth() + 12)
        req_h = win.winfo_reqheight() + 8
        rx = self.root.winfo_x() + 20
        ry = max(30, self.root.winfo_y() - req_h - 55)
        win.geometry(f"{req_w}x{req_h}+{rx}+{ry}")

    def _apply_live_settings(self, **kwargs):
        self.settings.update(kwargs)
        if "theme" in kwargs:
            self._apply_theme()
        if "font_size" in kwargs:
            self._configure_tags()
        if "alpha" in kwargs:
            self.root.attributes("-alpha", float(self.settings["alpha"]))
        if "hide_from_capture" in kwargs:
            set_exclude_from_capture(self.root, bool(self.settings["hide_from_capture"]))
            set_exclude_from_capture(self.tab_win, bool(self.settings["hide_from_capture"]))
        if "autostart" in kwargs:
            set_windows_autostart(bool(self.settings["autostart"]))
        if "bilingual" in kwargs or "show_loot_in_all" in kwargs:
            self._rerender_chat()
        self.save_config()

    def open_reply_popup(self, whisper_target=None, channel_prefix="", channel_label=""):
        if self.reply_win is not None and self.reply_win.winfo_exists():
            self.close_reply_popup()
            if whisper_target is None and not channel_prefix:
                return

        fg = get_foreground_hwnd()
        if "world of warcraft" in get_window_title(fg).lower():
            self._wow_hwnd = fg

        if whisper_target:
            self.reply_prefix = f"/w {whisper_target}"
            title_txt = f"⚔ Шепіт для {whisper_target} (Enter — скопіювати)"
            prompt_txt = f" /w {whisper_target}: "
        elif channel_prefix:
            self.reply_prefix = channel_prefix
            title_txt = f"⚔ Написати у «{channel_label}» ({channel_prefix}) — Enter: копіювати"
            prompt_txt = f" {channel_label} ({channel_prefix}): "
        else:
            self.reply_prefix = ""
            title_txt = "⚔ Відповідь UA → EN (Enter — скопіювати, ↑/↓ — історія)"
            prompt_txt = " UA→EN: "

        self.last_msg_time = time.time()
        self.manual_hidden = False
        self.alt_tab_hidden = False
        self.peek_hidden = False
        self.history_idx = len(self.reply_history)
        self.root.deiconify()
        self.tab_win.deiconify()
        self.root.attributes("-alpha", float(self.settings["alpha"]))

        t = self._theme()
        w = max(380, self.root.winfo_width())
        rx = self.root.winfo_x()
        bar_h = 48 if self.settings.get("quick_bar_open", True) else 24
        ry = max(20, self.root.winfo_y() - bar_h - 38)

        win = tk.Toplevel(self.root)
        win.title(title_txt)
        win.attributes("-topmost", True)
        if IS_WIN:
            win.attributes("-toolwindow", True)
        win.configure(bg=t["header"])
        win.resizable(False, False)
        win.geometry(f"{w}x34+{rx}+{ry}")
        win.protocol("WM_DELETE_WINDOW", self.close_reply_popup)

        lbl = tk.Label(win, text=prompt_txt, fg=t["gold"], bg=t["header"], font=("Georgia", 9, "bold"))
        lbl.pack(side=tk.LEFT)

        entry = tk.Entry(
            win, bg=t["input"], fg="#FFFFFF", insertbackground=t["gold"],
            font=("Trebuchet MS", 10), bd=0, relief=tk.FLAT
        )
        entry.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=6, pady=5)
        entry.bind("<Return>", self.submit_reply)
        entry.bind("<Escape>", self.close_reply_popup)
        entry.bind("<Up>", self.history_prev)
        entry.bind("<Down>", self.history_next)

        self.reply_win = win
        self.reply_entry = entry

        win.update_idletasks()
        if IS_WIN:
            force_focus_hwnd(get_tk_hwnd(win))
        win.lift()
        entry.focus_force()

    def history_prev(self, event=None):
        if not self.reply_history or not self.reply_entry:
            return "break"
        self.history_idx = max(0, self.history_idx - 1)
        self.reply_entry.delete(0, tk.END)
        self.reply_entry.insert(0, self.reply_history[self.history_idx])
        return "break"

    def history_next(self, event=None):
        if not self.reply_history or not self.reply_entry:
            return "break"
        self.history_idx = min(len(self.reply_history), self.history_idx + 1)
        self.reply_entry.delete(0, tk.END)
        if self.history_idx < len(self.reply_history):
            self.reply_entry.insert(0, self.reply_history[self.history_idx])
        return "break"

    def close_reply_popup(self, event=None):
        if self.reply_win is not None:
            try:
                self.reply_win.destroy()
            except Exception:
                pass
            self.reply_win = None
            self.reply_entry = None
        if self._wow_hwnd:
            force_focus_hwnd(self._wow_hwnd)

    def submit_reply(self, event=None):
        uk_text = self.reply_entry.get().strip() if self.reply_entry else ""
        prefix = self.reply_prefix
        self.reply_prefix = ""
        self.close_reply_popup()
        if not uk_text:
            return
        if not self.reply_history or self.reply_history[-1] != uk_text:
            self.reply_history.append(uk_text)
            if len(self.reply_history) > 25:
                self.reply_history.pop(0)
        self.executor.submit(self._translate_reply_worker, uk_text, prefix)

    def _translate_reply_worker(self, uk_text, prefix):
        try:
            en_text = self.translate_uk_to_en(uk_text)
            if en_text:
                final_text = f"{prefix} {en_text}".strip() if prefix else en_text
                self.root.after(0, self._copy_and_notify, final_text)
        except Exception as e:
            self.root.after(0, self.add_status, "err", f"[Помилка перекладу відповіді]: {e}")

    def _copy_and_notify(self, en_text):
        self.root.clipboard_clear()
        self.root.clipboard_append(en_text)
        self.root.update()
        self.last_msg_time = time.time()
        self.add_status("copied", f"📋 В буфері (Enter → Ctrl+V → Enter): {en_text}")
        self.root.after(4500, lambda: self.clear_status_lines(("copied",)))

    def _apply_visibility(self):
        reply_open = self.reply_win is not None and self.reply_win.winfo_exists()
        settings_open = self.settings_win is not None and self.settings_win.winfo_exists()
        should_hide = (self.manual_hidden or self.alt_tab_hidden or self.peek_hidden) and (not reply_open) and (not settings_open)
        if should_hide:
            self.root.withdraw()
            self.tab_win.withdraw()
        else:
            self.root.deiconify()
            self.tab_win.deiconify()
            self._sync_tab_bar_position()
            if self.locked:
                set_click_through(self.root, True)
            set_exclude_from_capture(self.root, bool(self.settings["hide_from_capture"]))
            set_exclude_from_capture(self.tab_win, bool(self.settings["hide_from_capture"]))

    def check_window_state(self):
        try:
            reply_open = self.reply_win is not None and self.reply_win.winfo_exists()
            settings_open = self.settings_win is not None and self.settings_win.winfo_exists()
            fg = get_foreground_hwnd()
            fg_title = get_window_title(fg).lower()
            is_wow_fg = "world of warcraft" in fg_title
            if is_wow_fg:
                self._wow_hwnd = fg
            in_wow = (
                is_wow_fg
                or ("wow chat ua" in fg_title)
                or ("відповідь ua" in fg_title)
                or ("написати у" in fg_title)
                or ("шепіт для" in fg_title)
                or ("налаштування wow" in fg_title)
            )
            self.wow_active = in_wow
            new_alt_hide = self.locked and (not reply_open) and (not settings_open) and (not in_wow)
            if new_alt_hide != self.alt_tab_hidden:
                self.alt_tab_hidden = new_alt_hide
                self._apply_visibility()

            if self.locked and not reply_open and not settings_open and not self.manual_hidden and not self.alt_tab_hidden and not self.peek_hidden:
                idle = time.time() - self.last_msg_time
                base_alpha = float(self.settings["alpha"])
                target_alpha = min(base_alpha, 0.56) if (self.settings["idle_fade"] and idle > IDLE_FADE_SECONDS) else base_alpha
                if abs(self.root.attributes("-alpha") - target_alpha) > 0.02:
                    self.root.attributes("-alpha", target_alpha)
                    self.tab_win.attributes("-alpha", max(0.75, target_alpha))
        except Exception:
            pass
        self.root.after(280, self.check_window_state)

    def watch_hotkeys(self):
        f7_down = f8_down = f9_down = f10_down = end_down = False
        peek_was_down = False
        scroll_tick = 0
        while True:
            if not self.wow_active and self.locked:
                time.sleep(0.25)
                continue

            cur_f9 = bool(ctypes.windll.user32.GetAsyncKeyState(VK_F9) & 0x8000)
            if cur_f9 and not f9_down:
                self.root.after(0, self.toggle_lock)
            f9_down = cur_f9

            cur_f8 = bool(ctypes.windll.user32.GetAsyncKeyState(VK_F8) & 0x8000)
            if cur_f8 and not f8_down:
                self.root.after(0, self.toggle_manual_hide)
            f8_down = cur_f8

            cur_f7 = bool(ctypes.windll.user32.GetAsyncKeyState(VK_F7) & 0x8000)
            if cur_f7 and not f7_down:
                self.root.after(0, self.open_reply_for_active_tab)
            f7_down = cur_f7

            cur_f10 = bool(ctypes.windll.user32.GetAsyncKeyState(VK_F10) & 0x8000)
            if cur_f10 and not f10_down:
                self.root.after(0, self.open_reply_for_active_tab)
            f10_down = cur_f10

            cur_pgup = bool(ctypes.windll.user32.GetAsyncKeyState(VK_PRIOR) & 0x8000)
            cur_pgdn = bool(ctypes.windll.user32.GetAsyncKeyState(VK_NEXT) & 0x8000)
            if cur_pgup or cur_pgdn:
                if scroll_tick == 0:
                    self.root.after(0, self.scroll_chat, -3 if cur_pgup else 3)
                scroll_tick = (scroll_tick + 1) % 3
            else:
                scroll_tick = 0

            cur_end = bool(ctypes.windll.user32.GetAsyncKeyState(VK_END) & 0x8000)
            if cur_end and not end_down:
                self.root.after(0, self.scroll_to_bottom)
            end_down = cur_end

            pkey = self.settings.get("peek_key", "tilde")
            vk_peek = PEEK_KEYS.get(pkey, PEEK_KEYS["tilde"])[0]
            cur_peek = bool(ctypes.windll.user32.GetAsyncKeyState(vk_peek) & 0x8000)
            if cur_peek != peek_was_down:
                peek_was_down = cur_peek
                self.root.after(0, self.set_peek_state, cur_peek)

            time.sleep(0.04)

    def add_status(self, tag, text):
        self.text_area.configure(state=tk.NORMAL)
        self.text_area.insert(tk.END, text + "\n", tag)
        if self.auto_scroll:
            self.text_area.see(tk.END)
        self.text_area.configure(state=tk.DISABLED)

    def _insert_styled_text(self, index, text, base_tags):
        pos = 0
        for m in LINK_RE.finditer(text):
            if m.start() > pos:
                chunk = text[pos:m.start()]
                self.text_area.insert(index, chunk, base_tags)
                index = self.text_area.index(f"{index} + {len(chunk)}c")
            rarity_code = m.group(1) or "q"
            display_link = f"[{m.group(2)}]"
            rarity_tag = f"rarity_{rarity_code}" if rarity_code in RARITY_COLORS else "rarity_q"
            self.text_area.insert(index, display_link, base_tags + (rarity_tag,))
            index = self.text_area.index(f"{index} + {len(display_link)}c")
            pos = m.end()
        if pos < len(text):
            self.text_area.insert(index, text[pos:], base_tags)

    def _get_author_click_tag(self, author_name):
        tag_name = self.author_tags.get(author_name)
        if tag_name is None:
            tag_name = f"auth_{len(self.author_tags) + 1}"
            self.author_tags[author_name] = tag_name
            self.text_area.tag_bind(tag_name, "<Button-1>", lambda e, a=author_name: self.open_reply_popup(whisper_target=a))
            self.text_area.tag_bind(tag_name, "<Enter>", lambda e, t=tag_name: (self.text_area.configure(cursor="hand2"), self.text_area.tag_config(t, underline=True)))
            self.text_area.tag_bind(tag_name, "<Leave>", lambda e, t=tag_name: (self.text_area.configure(cursor="arrow"), self.text_area.tag_config(t, underline=False)))
        return tag_name

    def _render_single_record(self, rec):
        ch_id = rec["ch_id"] if rec["ch_id"] in CHANNEL_META else 6
        badge_name, _ = CHANNEL_META[ch_id]
        ch_tag = f"ch_{ch_id}"
        badge_tag = f"{ch_tag}_badge"
        cls_code = rec.get("cls")
        author_tag = f"cls_{cls_code}" if (cls_code and cls_code in CLASS_COLORS) else f"{ch_tag}_author"
        line_tag = f"msg_{rec['id']}"
        extra = ("mention_bg",) if rec["highlight"] else ()

        self.text_area.insert(tk.END, rec["time"], ("time",) + extra)
        self.text_area.insert(tk.END, f"[{badge_name}] ", (badge_tag,) + extra)
        if rec["author"]:
            click_tag = self._get_author_click_tag(rec["author"])
            prefix = "→ " if rec.get("outgoing") else ""
            self.text_area.insert(tk.END, f"{prefix}[{rec['author']}]", (author_tag, click_tag) + extra)
            self.text_area.insert(tk.END, ": ", (author_tag,) + extra)

        msg_start = self.text_area.index("end-1c")
        self._insert_styled_text(msg_start, rec["text"], (ch_tag, line_tag) + extra)
        if self.settings.get("bilingual") and rec["orig"] and rec["orig"].lower() != rec["text"].lower():
            self.text_area.insert(tk.END, f"\n    ↳ {rec['orig']}", ("orig",) + extra)
        self.text_area.insert(tk.END, "\n", extra)

    def _rerender_chat(self):
        self.text_area.configure(state=tk.NORMAL)
        self.text_area.delete("1.0", tk.END)
        self.text_area.insert("1.0", "\n" * 18)
        for rec in self.messages:
            if self._msg_matches_tab(rec["ch_id"], self.active_tab):
                self._render_single_record(rec)
        if self.auto_scroll:
            self.text_area.see(tk.END)
        self.text_area.configure(state=tk.DISABLED)

    def add_message_record(self, ch_id, author, original_msg, is_highlight=False, cls_code=None, outgoing=False, base_key=None):
        self.last_msg_time = time.time()
        self.msg_seq += 1
        rec = {
            "id": self.msg_seq,
            "time": datetime.datetime.now().strftime("%H:%M "),
            "ch_id": ch_id if ch_id in CHANNEL_META else 6,
            "author": author,
            "cls": cls_code,
            "outgoing": outgoing,
            "base_key": base_key,
            "text": original_msg,
            "orig": None,
            "highlight": is_highlight,
        }
        self.messages.append(rec)
        if len(self.messages) > 250:
            old_rec = self.messages.pop(0)
            try:
                self.text_area.tag_delete(f"msg_{old_rec['id']}")
            except Exception:
                pass

        for tab_key, _, allowed, _, _ in CHAT_TABS:
            if tab_key != self.active_tab and allowed is not None and rec["ch_id"] in allowed:
                self.unread_tabs.add(tab_key)
        self._refresh_tab_styles()

        if self._msg_matches_tab(rec["ch_id"], self.active_tab):
            self.text_area.configure(state=tk.NORMAL)
            self._render_single_record(rec)
            lines = int(self.text_area.index("end-1c").split(".")[0])
            if lines > 160:
                self.text_area.delete("1.0", f"{lines - 160}.0")
            if self.auto_scroll:
                self.text_area.see(tk.END)
            else:
                self.has_unread_below = True
                self._refresh_scroll_indicator()
            self.text_area.configure(state=tk.DISABLED)
        return rec

    def update_message_translation(self, rec, translated, orig_clean):
        rec["text"] = translated
        rec["orig"] = orig_clean
        if not self._msg_matches_tab(rec["ch_id"], self.active_tab):
            return
        line_tag = f"msg_{rec['id']}"
        ch_tag = f"ch_{rec['ch_id']}"
        extra = ("mention_bg",) if rec["highlight"] else ()

        self.text_area.configure(state=tk.NORMAL)
        ranges = self.text_area.tag_ranges(line_tag)
        if ranges:
            start, end = ranges[0], ranges[-1]
            self.text_area.delete(start, end)
            self._insert_styled_text(start, translated, (ch_tag, line_tag) + extra)
            if self.settings.get("bilingual") and orig_clean and orig_clean.lower() != translated.lower():
                new_ranges = self.text_area.tag_ranges(line_tag)
                if new_ranges:
                    self.text_area.insert(new_ranges[-1], f"\n    ↳ {orig_clean}", ("orig",) + extra)
            if self.auto_scroll:
                self.text_area.see(tk.END)
        self.text_area.configure(state=tk.DISABLED)

    def translate_to_uk(self, text):
        if is_already_ukrainian(text):
            return text
        cache_key = f"uk:{text}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            return cached

        prepped, placeholders, rarities = preprocess_wow_text(text)
        src_lang = "en" if (LATIN_RE.search(prepped) and not CYRILLIC_RE.search(prepped)) else "auto"
        translated = http_translate(prepped, src_lang, "uk")
        result = restore_wow_tokens(translated, placeholders, rarities)
        self.cache.put(cache_key, result)
        return result

    def translate_uk_to_en(self, text):
        cache_key = f"en:{text}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            return cached

        prepped, placeholders = preprocess_uk_reply(text)
        translated = http_translate(prepped, "auto", "en")
        result = restore_reply_tokens(translated, placeholders)
        self.cache.put(cache_key, result)
        return result

    @staticmethod
    def is_green(r, g, b):
        return g > 140 and r < 115 and b < 115

    @staticmethod
    def is_magenta(r, g, b):
        return r > 140 and b > 140 and g < 115

    @staticmethod
    def is_cyan(r, g, b):
        return g > 140 and b > 140 and r < 115

    @staticmethod
    def is_yellow(r, g, b):
        return r > 140 and g > 140 and b < 115

    @staticmethod
    def read_state_bits(r, g, b):
        bits = (1 if r > 128 else 0, 1 if g > 128 else 0, 1 if b > 128 else 0)
        return None if bits == (0, 0, 0) else bits

    def _find_vertical_anchor(self, img, x, y_start, y_end, predicate):
        ys = [y for y in range(max(0, y_start), min(img.height, y_end)) if predicate(*img.pixel(x, y))]
        return ((ys[0] + ys[-1]) // 2) if ys else None

    def calibrate_grid(self, img):
        max_y = max(1, img.height - 20)
        max_x = max(1, min(img.width - 200, 260))

        green_x0 = green_y0 = None
        for y in range(0, max_y, 2):
            for x in range(0, max_x):
                if self.is_green(*img.pixel(x, y)):
                    gx_end = x
                    while gx_end + 1 < img.width and self.is_green(*img.pixel(gx_end + 1, y)):
                        gx_end += 1
                    rw = gx_end - x + 1
                    if rw >= 2:
                        cx = (x + gx_end) / 2.0
                        mp = int(round(cx + rw))
                        if mp < img.width and self.is_magenta(*img.pixel(mp, y)):
                            gy_top = y
                            while gy_top > 0 and self.is_green(*img.pixel(x + 1, gy_top - 1)):
                                gy_top -= 1
                            green_x0, green_y0 = x, gy_top
                            break
            if green_x0 is not None:
                break

        if green_x0 is None:
            return None

        gy_end = green_y0
        while gy_end + 1 < img.height and self.is_green(*img.pixel(green_x0 + 1, gy_end + 1)):
            gy_end += 1
        row0_y = (green_y0 + gy_end) // 2

        gx_end = green_x0
        while gx_end + 1 < img.width and self.is_green(*img.pixel(gx_end + 1, row0_y)):
            gx_end += 1
        rough_step = gx_end - green_x0 + 1
        if rough_step < 2:
            return None

        green_cx = (green_x0 + gx_end) / 2.0
        search_lo = max(0, int(round(green_cx + (COLS - 1) * (rough_step - 0.8))))
        search_hi = min(img.width - 1, int(round(green_cx + (COLS - 1) * (rough_step + 1.0))))
        cyan_end = None
        for x in range(search_hi, search_lo - 1, -1):
            if self.is_cyan(*img.pixel(x, row0_y)):
                cyan_end = x
                break
        if cyan_end is None:
            return None
        cyan_start = cyan_end
        while cyan_start > search_lo and self.is_cyan(*img.pixel(cyan_start - 1, row0_y)):
            cyan_start -= 1
        cyan_cx = (cyan_start + cyan_end) / 2.0
        step_x = (cyan_cx - green_cx) / float(COLS - 1)

        probe_gx = int(round(green_cx))
        step_y_est = max(2, int(round(step_x)))
        preds = (self.is_yellow, self.is_cyan, self.is_magenta)
        row_ys = [row0_y]
        prev_y = row0_y
        for r_idx in range(1, ROWS):
            pred = preds[(r_idx - 1) % 3]
            ry = self._find_vertical_anchor(img, probe_gx, prev_y + 2, prev_y + step_y_est * 2 + 4, pred)
            if ry is None:
                return None
            row_ys.append(ry)
            prev_y = ry

        return green_cx, tuple(row_ys), step_x

    def watch_pixels(self):
        last_state = None
        signal_found = False
        active_mon_idx = None
        locked_region = None

        with mss.mss() as sct:
            monitors = sct.monitors[1:] or [sct.monitors[0]]

            while True:
                try:
                    if IS_WIN and self.locked and not self.wow_active:
                        time.sleep(0.5)
                        continue

                    if locked_region is not None:
                        img = sct.grab(locked_region)
                        cal = self.calibrate_grid(img)
                        if cal is None:
                            locked_region = None
                            time.sleep(0.06)
                            continue
                        idx = active_mon_idx
                        region = locked_region
                    else:
                        cal = None
                        mon_indices = [active_mon_idx] if active_mon_idx is not None else range(len(monitors))
                        for idx in mon_indices:
                            mon = monitors[idx]
                            grab_h = min(640, mon["height"])
                            grab_w = min(680, mon["width"])
                            region = {
                                "top": mon["top"] + mon["height"] - grab_h,
                                "left": mon["left"],
                                "width": grab_w,
                                "height": grab_h,
                            }
                            img = sct.grab(region)
                            cal = self.calibrate_grid(img)
                            if cal is not None:
                                active_mon_idx = idx
                                gcx, rys, sx = cal
                                rx0 = max(mon["left"], region["left"] + int(gcx - 24))
                                ry0 = max(mon["top"], region["top"] + int(rys[0] - 18))
                                rw = min(mon["left"] + mon["width"] - rx0, int(COLS * sx + 64))
                                rh = min(mon["top"] + mon["height"] - ry0, int((rys[-1] - rys[0]) + 48))
                                locked_region = {"top": ry0, "left": rx0, "width": rw, "height": rh}
                                break

                    if cal is not None:
                        green_cx, row_ys, step_x = cal

                        if not signal_found:
                            signal_found = True
                            self.root.after(0, self.add_status, "info", f"⚔ Чат-міст підключено (монітор #{idx + 1}).")
                            self.root.after(2500, self.clear_status_lines)

                        state_x = int(round(green_cx + 2 * step_x))
                        if not (0 <= state_x < img.width and 0 <= row_ys[0] < img.height):
                            locked_region = None
                            time.sleep(0.06)
                            continue

                        current_state = self.read_state_bits(*img.pixel(state_x, row_ys[0]))

                        if current_state and current_state != last_state:
                            time.sleep(0.025)
                            target_reg = locked_region or region
                            img = sct.grab(target_reg)
                            cal2 = self.calibrate_grid(img)
                            if cal2 is None:
                                locked_region = None
                                time.sleep(0.06)
                                continue

                            green_cx, row_ys, step_x = cal2
                            last_state = current_state

                            def safe_pixel(px, py):
                                return img.pixel(px, py) if (0 <= px < img.width and 0 <= py < img.height) else (0, 0, 0)

                            ch_x = int(round(green_cx + 3 * step_x))
                            cr, cg, cb = safe_pixel(ch_x, row_ys[0])
                            ch_id = (4 if cr > 128 else 0) + (2 if cg > 128 else 0) + (1 if cb > 128 else 0)

                            def sample_data(k):
                                if k < ROW0_DATA_CELLS:
                                    return safe_pixel(int(round(green_cx + (4 + k) * step_x)), row_ys[0])
                                rem = k - ROW0_DATA_CELLS
                                row = 1 + (rem // ROW_N_DATA_CELLS)
                                col = 1 + (rem % ROW_N_DATA_CELLS)
                                return safe_pixel(int(round(green_cx + col * step_x)), row_ys[row])

                            raw_bytes = bytearray()
                            for i in range(MAX_LEN):
                                base_k = i * 3
                                r0, g0, b0 = sample_data(base_k)
                                r1, g1, b1 = sample_data(base_k + 1)
                                r2, g2, _ = sample_data(base_k + 2)
                                bits = (
                                    1 if r0 > 128 else 0, 1 if g0 > 128 else 0, 1 if b0 > 128 else 0,
                                    1 if r1 > 128 else 0, 1 if g1 > 128 else 0, 1 if b1 > 128 else 0,
                                    1 if r2 > 128 else 0, 1 if g2 > 128 else 0,
                                )
                                val = sum(bit << (7 - j) for j, bit in enumerate(bits))
                                if val == 0:
                                    break
                                raw_bytes.append(val)

                            raw_text = raw_bytes.decode("utf-8", errors="ignore").strip()
                            now = time.time()
                            if raw_text and (raw_text != self.last_translated_raw or (now - self.last_translated_time) > 1.5):
                                self.last_translated_raw = raw_text
                                self.last_translated_time = now
                                self.root.after(0, self.handle_incoming, ch_id, raw_text)

                    time.sleep(0.06)
                except Exception:
                    locked_region = None
                    time.sleep(0.2)

    def _play_ping(self):
        if IS_WIN and self.settings.get("sound_ping"):
            threading.Thread(target=lambda: winsound.MessageBeep(winsound.MB_OK), daemon=True).start()

    def _passes_antispam(self, ch_id, text_lower):
        if ch_id in (1, 2, 6):
            for w in str(self.settings.get("spam_words", "")).split(","):
                w = w.strip().lower()
                if w and w in text_lower:
                    return False
        return True

    def handle_incoming(self, ch_id, raw_text):
        if raw_text.startswith("@PLAYER:"):
            self.player_name = raw_text[8:].strip()
            self.player_first_word = self.player_name.split()[0].lower() if self.player_name else ""
            return

        if raw_text.startswith("@CFG:"):
            return

        if is_garbled_packet(raw_text):
            return

        raw_text = WOW_MARKUP_RE.sub("", raw_text).strip()
        if not raw_text:
            return

        if not self._passes_antispam(ch_id, raw_text.lower()):
            return

        if ch_id == 0:
            if DUP_INFO_RE.match(raw_text):
                return

            m_rep = REPEAT_SUFFIX_RE.search(raw_text)
            rep_count = m_rep.group(1) if m_rep else None
            base_text = REPEAT_SUFFIX_RE.sub("", raw_text).strip() if m_rep else raw_text

            if rep_count and self.messages:
                for prev in reversed(self.messages[-5:]):
                    if prev["ch_id"] == 0 and prev.get("base_key") == base_text:
                        clean_prev = REPEAT_SUFFIX_RE.sub("", prev["text"]).strip()
                        self.update_message_translation(prev, f"{clean_prev} (x{rep_count})", prev.get("orig"))
                        return

            fast_uk = try_fast_uk_loot(base_text)
            if fast_uk:
                display = f"{fast_uk} (x{rep_count})" if rep_count else fast_uk
                self.add_message_record(0, "", display, is_highlight=False, base_key=base_text)
                return

            rec = self.add_message_record(0, "", raw_text, is_highlight=False, base_key=base_text)
            if not is_already_ukrainian(base_text):
                self.executor.submit(self._translate_and_update, rec, base_text, rep_count)
            return

        outgoing = False
        if raw_text.startswith("@OUT:"):
            outgoing = True
            raw_text = raw_text[5:]

        if ": " in raw_text:
            author_raw, message = raw_text.split(": ", 1)
        else:
            author_raw, message = "", raw_text

        cls_code = None
        m_cls = CLASS_AUTHOR_RE.match(author_raw)
        if m_cls:
            cls_code, author = m_cls.group(1), m_cls.group(2)
        else:
            author = author_raw

        message = message.strip()
        if not message:
            return

        if ch_id == 5 and author and not outgoing:
            self.last_whisper_author = author

        is_self = outgoing or (self.player_name and author.lower() == self.player_name.lower())
        is_mention = bool(self.player_first_word) and (not is_self) and (self.player_first_word in message.lower())
        is_highlight = (ch_id == 5 and not outgoing) or is_mention
        if is_highlight:
            self._play_ping()

        rec = self.add_message_record(ch_id, author, message, is_highlight=is_highlight, cls_code=cls_code, outgoing=outgoing)
        if not is_already_ukrainian(message):
            self.executor.submit(self._translate_and_update, rec, message, None)

    def _translate_and_update(self, rec, message, rep_count=None):
        try:
            translated = self.translate_to_uk(message)
            if translated:
                final_txt = f"{translated} (x{rep_count})" if rep_count else translated
                orig_clean = LINK_RE.sub(lambda m: f"[{m.group(2)}]", message)
                self.root.after(0, self.update_message_translation, rec, final_txt, orig_clean)
        except Exception:
            fallback = f"⚠ {rec['text']}" if not rec["text"].startswith("⚠ ") else rec["text"]
            self.root.after(0, self.update_message_translation, rec, fallback, None)


if __name__ == "__main__":
    if acquire_single_instance_mutex():
        WoWChatOverlay(silent_start=("--autostart" in sys.argv))
