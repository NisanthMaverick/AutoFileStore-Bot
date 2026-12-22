import json
from datetime import datetime, timedelta

WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEEKDAY_SHORT_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def parse_schedule_days(raw: str) -> list:
    """Parse comma-separated weekday indices ('0'..'6') into a sorted list of unique ints."""
    if not raw:
        return []
    days = []
    for part in str(raw).split(","):
        part = part.strip()
        if part.isdigit():
            val = int(part)
            if 0 <= val <= 6 and val not in days:
                days.append(val)
    return sorted(days)


def get_admin_profiles(settings: dict) -> list:
    """Parse admin_profiles JSON list from settings, migrating legacy single-admin fields if needed."""
    raw = settings.get("admin_profiles") or "[]"
    profiles = []
    if isinstance(raw, list):
        profiles = list(raw)
    elif isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                profiles = parsed
        except Exception:
            profiles = []

    if not profiles and any(settings.get(k) for k in ("admin_name", "admin_username", "admin_link", "admin_button_name")):
        profiles = [{
            "name": settings.get("admin_name", ""),
            "username": settings.get("admin_username", ""),
            "link": settings.get("admin_link", ""),
            "button_name": settings.get("admin_button_name", ""),
            "is_primary": True,
            "is_msg_mention": False,
        }]
    return profiles


def resolve_admin_filling_data(settings: dict) -> dict:
    """
    Resolve active admin filling data:
    - If a Msg Mention Admin is configured, it is used for mentions/fillings.
    - If Msg Mention Admin is NOT configured, the Primary Admin is used for everything.
    """
    profiles = get_admin_profiles(settings)
    primary = next((p for p in profiles if p.get("is_primary")), None)
    if not primary and profiles:
        primary = profiles[0]
    msg_mention = next((p for p in profiles if p.get("is_msg_mention")), None)

    active = msg_mention or primary or {}
    prim = primary or active

    return {
        "admin_name": active.get("name") or settings.get("admin_name", ""),
        "admin_username": active.get("username") or settings.get("admin_username", ""),
        "admin_link": active.get("link") or settings.get("admin_link", ""),
        "admin_button_name": active.get("button_name") or settings.get("admin_button_name", ""),
        "primary_admin_name": prim.get("name", ""),
        "primary_admin_username": prim.get("username", ""),
        "primary_admin_link": prim.get("link", ""),
        "primary_admin_button_name": prim.get("button_name", ""),
        "_primary_profile": primary,
        "_msg_mention_profile": msg_mention,
    }


def format_schedule_days(raw: str, short: bool = True) -> str:
    """Format stored weekday indices into readable day names."""
    days = parse_schedule_days(raw)
    if not days:
        return ""
    names = WEEKDAY_SHORT_NAMES if short else WEEKDAY_NAMES
    return ", ".join(names[d] for d in days)


def resolve_series_release_date(series_obj: dict = None, now: datetime = None) -> dict:
    """
    Resolve effective release date for a series based on its configured schedule_days
    and schedule_delay_days (1 or 2 days). If uploaded 1-2 days after a scheduled day,
    snaps the effective date back to that scheduled day's date.
    """
    now = now or datetime.now()
    effective_dt = now
    delay_days = 0

    if series_obj:
        scheduled = set(parse_schedule_days(series_obj.get("schedule_days", "")))
        if scheduled:
            max_delay = series_obj.get("schedule_delay_days", 2)
            if max_delay not in (1, 2):
                max_delay = 2
            for delta in range(0, max_delay + 1):
                candidate = now - timedelta(days=delta)
                if candidate.weekday() in scheduled:
                    effective_dt = candidate
                    delay_days = delta
                    break

    date_short = effective_dt.strftime("%d-%m-%y")
    delay_text = ""
    delay_short = ""
    if delay_days == 1:
        delay_text = "1 Day Delay"
        delay_short = "1d Delay"
    elif delay_days == 2:
        delay_text = "2 Days Delay"
        delay_short = "2d Delay"

    return {
        "effective_dt": effective_dt,
        "delay_days": delay_days,
        "date": effective_dt.strftime("%d-%m-%Y"),
        "date_short": date_short,
        "date_small": to_small_text(date_short),
        "day": effective_dt.strftime("%A"),
        "day_short": effective_dt.strftime("%a"),
        "delay": delay_text,
        "delay_short": delay_short,
        "delay_days_str": str(delay_days),
    }

superscript_map = {
    'a': 'ᵃ', 'b': 'ᵇ', 'c': 'ᶜ', 'd': 'ᵈ', 'e': 'ᵉ', 'f': 'ᶠ', 'g': 'ᵍ', 'h': 'ʰ', 
    'i': 'ⁱ', 'j': 'ʲ', 'k': 'ᵏ', 'l': 'ˡ', 'm': 'ᵐ', 'n': 'ⁿ', 'o': 'ᵒ', 'p': 'ᵖ', 
    'q': '𐞎', 'r': 'ʳ', 's': 'ˢ', 't': 'ᵗ', 'u': 'ᵘ', 'v': 'ᵛ', 'w': 'ʷ', 'x': 'ˣ', 
    'y': 'ʸ', 'z': 'ᶻ',
    'A': 'ᴬ', 'B': 'ᴮ', 'C': 'ᶜ', 'D': 'ᴰ', 'E': 'ᴱ', 'F': 'ᶠ', 'G': 'ᴳ', 'H': 'ᴴ', 
    'I': 'ᴵ', 'J': 'ᴶ', 'K': 'ᴷ', 'L': 'ᴸ', 'M': 'ᴹ', 'N': 'ᴺ', 'O': 'ᴼ', 'P': 'ᴾ', 
    'Q': '𐞎', 'R': 'ᴿ', 'S': 'ˢ', 'T': 'ᵀ', 'U': 'ᵁ', 'V': 'ⱽ', 'W': 'ᵂ', 'X': 'ˣ', 
    'Y': 'ʸ', 'Z': 'ᶻ',
    '0': '⁰', '1': '¹', '2': '²', '3': '³', '4': '⁴', '5': '⁵', '6': '⁶', '7': '⁷', 
    '8': '⁸', '9': '⁹',
    '-': '⁻', '+': '⁺', '=': '⁼', '(': '⁽', ')': '⁾'
}

def to_small_text(text: str) -> str:
    """Converts numbers and characters to small superscript text."""
    return "".join(superscript_map.get(c, c) for c in text)

def format_fillings(template: str, data: dict) -> str:
    """
    Replaces placeholders ("fillings") in templates.
    Supported placeholders:
      {series_name} / {series}  : Series Title
      {journey_name} / {journey}: Journey Name
      {date}                   : Full Date DD-MM-YYYY (e.g. 01-10-2026)
      {date_short}             : Short Date DD-MM-YY (e.g. 01-10-26)
      {date_small}             : Small Superscript Date (e.g. ⁰¹⁻¹⁰⁻²⁶)
      {episodes} / {ep_range}  : Episode number or range (e.g. 57 - 60)
      {start}                  : Episode start number (e.g. 57)
      {end}                    : Episode end number (e.g. 60)
      {season}                 : Season number (e.g. 01)
      {quality}                : Quality (e.g. 480p, 720p, 1080p)
      {bot_username}           : Clone/Main Bot Username
      {bot_link}               : Bot username with @
      {clone_bot}              : Primary Redirect Clone Bot Username
      {clone_link}             : Primary Redirect Clone Bot username with @
      {clone_url}              : Primary Redirect Clone Bot t.me URL
    """
    if not template:
        return ""
        
    now = datetime.now()
    date_full = data.get("date") or now.strftime("%d-%m-%Y")
    date_short = data.get("date_short") or now.strftime("%d-%m-%y")
    date_small = data.get("date_small") or to_small_text(date_short)
    day_name = data.get("day") or now.strftime("%A")
    day_short = data.get("day_short") or now.strftime("%a")
    delay_text = data.get("delay") or ""
    delay_short = data.get("delay_short") or ""
    delay_days = str(data.get("delay_days", "0"))
    
    series_name = data.get("series_name") or data.get("series") or ""
    journey_name = data.get("journey_name") or data.get("journey") or ""
    
    episodes = data.get("episodes") or data.get("ep_range") or ""
    start = data.get("start", "")
    end = data.get("end", "")
    if not episodes and start and end:
        episodes = f"{start} - {end}"
        
    season = data.get("season", "")
    quality = data.get("quality") or data.get("resolution") or ""
    
    bot_username = data.get("bot_username") or ""
    if bot_username.startswith("@"):
        bot_username = bot_username[1:]
    bot_link = f"@{bot_username}" if bot_username else ""
    bot_url = f"https://t.me/{bot_username}" if bot_username else ""

    clone_bot = data.get("clone_bot") or bot_username
    if clone_bot.startswith("@"):
        clone_bot = clone_bot[1:]
    clone_link = f"@{clone_bot}" if clone_bot else ""
    clone_url = f"https://t.me/{clone_bot}" if clone_bot else ""

    admin_name = (data.get("admin_name") or "").strip()
    admin_button_name = (data.get("admin_button_name") or "").strip()
    admin_username_raw = (data.get("admin_username") or "").strip().lstrip("@")
    admin_username = f"@{admin_username_raw}" if admin_username_raw else ""
    admin_link = (data.get("admin_link") or "").strip()
    if not admin_link and admin_username_raw:
        admin_link = f"https://t.me/{admin_username_raw}"

    if admin_link:
        low = admin_link.lower()
        if low.startswith(("http://", "https://")):
            admin_url = admin_link
        elif low.startswith(("t.me/", "telegram.me/", "telegram.dog/")):
            admin_url = f"https://{admin_link}"
        elif admin_link.startswith("@"):
            admin_url = f"https://t.me/{admin_link[1:]}"
        elif "." in admin_link:
            admin_url = f"https://{admin_link}"
        else:
            admin_url = f"https://t.me/{admin_link}"
    else:
        admin_url = ""

    display_label = admin_button_name or admin_name
    if display_label and admin_url:
        admin_mention = f"[{display_label}]({admin_url})"
    else:
        admin_mention = display_label or admin_username or admin_link

    if admin_button_name and admin_url:
        admin_button_mention = f"[{admin_button_name}]({admin_url})"
    else:
        admin_button_mention = admin_button_name or admin_mention
    
    replacements = {
        "{series_name}": series_name,
        "{series}": series_name,
        "{journey_name}": journey_name,
        "{journey}": journey_name,
        "{date}": date_full,
        "{date_short}": date_short,
        "{date_small}": date_small,
        "{day}": day_name,
        "{day_short}": day_short,
        "{delay}": delay_text,
        "{delay_short}": delay_short,
        "{delay_days}": delay_days,
        "{episodes}": episodes,
        "{ep_range}": episodes,
        "{episode}": episodes,
        "{start}": str(start),
        "{end}": str(end),
        "{season}": str(season),
        "{quality}": quality,
        "{bot_username}": bot_username,
        "{bot_link}": bot_link,
        "{bot_mention}": bot_link,
        "{bot_url}": bot_url,
        "{clone_bot_username}": clone_bot,
        "{clone_bot_link}": clone_link,
        "{clone_bot}": clone_bot,
        "{clone_link}": clone_link,
        "{clone_url}": clone_url,
        "{admin_name}": admin_name,
        "{Admin name}": admin_name,
        "{admin_username}": admin_username,
        "{Admin username}": admin_username,
        "{admin_link}": admin_link,
        "{Admin link}": admin_link,
        "{admin_button}": admin_button_name or admin_name,
        "{admin_btn}": admin_button_name or admin_name,
        "{admin_button_name}": admin_button_name or admin_name,
        "{admin_mention}": admin_mention,
        "{Admin mention}": admin_mention,
        "{admin_button_mention}": admin_button_mention,
        "{admin_name : admin_link}": admin_mention,
        "{Admin name : Admin link}": admin_mention,
        "{admin_name:admin_link}": admin_mention,
        "{admin_button : admin_link}": admin_button_mention,
    }
    
    res = template
    for key, val in replacements.items():
        res = res.replace(key, str(val))
        
    return res

MESSAGE_STYLES = [
    ("normal", "📝 Normal"),
    ("bold", "𝐁 Bold"),
    ("italic", "𝐼 Italic"),
    ("bold_italic", "𝑩 Bold + Italic"),
    ("mono", "⌨️ Mono / Code"),
]


def apply_message_style(text: str, style: str = "normal") -> str:
    """Apply a Telegram Markdown formatting style to each non-empty line of a message."""
    if not text or not style or style == "normal":
        return text

    wrappers = {
        "bold": ("**", "**"),
        "italic": ("__", "__"),
        "bold_italic": ("**__", "__**"),
        "mono": ("`", "`"),
    }
    prefix, suffix = wrappers.get(style, ("", ""))
    if not prefix:
        return text

    styled_lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            styled_lines.append(line)
        else:
            styled_lines.append(f"{prefix}{stripped}{suffix}")
    return "\n".join(styled_lines)


def get_fillings_help_text() -> str:
    return (
        "✨ **Available Template Placeholders (Fillings):**\n\n"
        "🎬 **Series & Journey:**\n"
        "• `{series_name}` / `{series}` — Series Title\n"
        "• `{journey_name}` / `{journey}` — Journey Title\n\n"
        "📅 **Date, Day & Delay:**\n"
        "• `{date}` — Full Date (`01-10-2026`)\n"
        "• `{date_short}` — Short Date (`01-10-26`)\n"
        "• `{date_small}` — Superscript Date (`⁰¹⁻¹⁰⁻²⁶`)\n"
        "• `{day}` — Release Day Name (`Wednesday`)\n"
        "• `{day_short}` — Short Day Name (`Wed`)\n"
        "• `{delay}` — Delay Label (`1 Day Delay` / `2 Days Delay`, empty if on time)\n"
        "• `{delay_short}` — Short Delay (`1d Delay` / `2d Delay`, empty if on time)\n"
        "• `{delay_days}` — Delay Days Number (`0`, `1`, or `2`)\n\n"
        "🎞 **Episodes, Season & Quality:**\n"
        "• `{episodes}` — Episode / Range (`57 - 60`)\n"
        "• `{start}` / `{end}` — Episode start / end number\n"
        "• `{season}` — Season Number (`01`)\n"
        "• `{quality}` — Quality (`720p` or `480p, 720p, 1080p`)\n\n"
        "🤖 **Bot & Clone:**\n"
        "• `{bot_username}` — Bot username (`MyBot`)\n"
        "• `{bot_link}` — Bot with `@` (`@MyBot`)\n"
        "• `{bot_url}` — Bot URL (`https://t.me/MyBot`)\n"
        "• `{clone_bot}` — Primary Clone username\n"
        "• `{clone_link}` — Primary Clone with `@` (`@CloneBot`)\n"
        "• `{clone_url}` — Primary Clone URL (`https://t.me/CloneBot`)\n\n"
        "👤 **Admin:**\n"
        "• `{admin_name}` — Admin Name only\n"
        "• `{admin_username}` — Admin `@username` only\n"
        "• `{admin_link}` — Admin Link (`https://t.me/...`)\n"
        "• `{admin_button}` — Admin Button Name\n"
        "• `{admin_mention}` — Clickable mention (`[Button/Admin Name](Admin Link)`)\n"
        "  _Shortcut:_ `{admin_name : admin_link}` also creates the clickable mention\n\n"
        "🎨 **Text Styles:** `**Bold**`, `__Italic__`, `**__Bold Italic__**`, `` `Mono` ``\n"
    )
