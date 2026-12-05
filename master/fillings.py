from datetime import datetime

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

    clone_bot = data.get("clone_bot") or bot_username
    if clone_bot.startswith("@"):
        clone_bot = clone_bot[1:]
    clone_link = f"@{clone_bot}" if clone_bot else ""
    clone_url = f"https://t.me/{clone_bot}" if clone_bot else ""
    
    replacements = {
        "{series_name}": series_name,
        "{series}": series_name,
        "{journey_name}": journey_name,
        "{journey}": journey_name,
        "{date}": date_full,
        "{date_short}": date_short,
        "{date_small}": date_small,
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
        "{clone_bot_username}": clone_bot,
        "{clone_bot_link}": clone_link,
        "{clone_bot}": clone_bot,
        "{clone_link}": clone_link,
        "{clone_url}": clone_url,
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
        "• `{series_name}` — Series Title (e.g. `Vikram On Duty`)\n"
        "• `{journey_name}` — Journey Title\n"
        "• `{date}` — Full Date (e.g. `01-10-2026`)\n"
        "• `{date_short}` — Short Date (e.g. `01-10-26`)\n"
        "• `{date_small}` — Superscript Small Date (e.g. `⁰¹⁻¹⁰⁻²⁶`)\n"
        "• `{episodes}` — Episode / Range (e.g. `57 - 60`)\n"
        "• `{start}` / `{end}` — Episode start / end number\n"
        "• `{season}` — Season Number (e.g. `01`)\n"
        "• `{quality}` — Quality resolution (e.g. `720p`, or comma-separated `480p, 720p, 1080p` when multiple qualities are updated)\n"
        "• `{bot_username}` — Bot username (e.g. `FileStoreClone_bot`)\n"
        "• `{bot_link}` — Bot username with `@` (e.g. `@FileStoreClone_bot`)\n"
        "• `{clone_bot}` — Primary Redirect Clone Bot username\n"
        "• `{clone_link}` — Primary Redirect Clone Bot with `@` (e.g. `@CloneBot`)\n"
        "• `{clone_url}` — Primary Redirect Clone Bot link (`https://t.me/CloneBot`)\n\n"
        "🎨 **Text Styles:** `**Bold**`, `__Italic__`, `**__Bold Italic__**`, `` `Mono` ``\n"
    )
