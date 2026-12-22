from datetime import datetime
from pyrogram import Client
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup
import database
from .helpers import get_back_button
from .fillings import format_fillings, apply_message_style, MESSAGE_STYLES, WEEKDAY_NAMES, WEEKDAY_SHORT_NAMES, parse_schedule_days, format_schedule_days

DEFAULT_BUTTON_FORMAT_TEMPLATE = "📥 Ep ({start} - {end}) {date_small}"
DEFAULT_SEASON_BUTTON_TEMPLATE = "Season {season}"
DEFAULT_QUALITY_BUTTON_TEMPLATE = "{quality} 🔰"

BUTTON_FORMAT_PRESETS = [
    {"label": "Default (Ep + Small Date)", "template": "📥 Ep ({start} - {end}) {date_small}"},
    {"label": "Classic (Ep + Short Date)", "template": "🎬 Ep {start} - {end} ({date_short})"},
    {"label": "Clean Range Only", "template": "📥 Episodes {start} - {end}"},
    {"label": "Season + Quality", "template": "🔥 S{season} • Ep {start}-{end} [{quality}]"},
    {"label": "Series Name + Range", "template": "📺 {series_name} Ep ({start}-{end})"},
]

SEASON_BUTTON_PRESETS = [
    {"label": "Default (Season 01)", "template": "Season {season}"},
    {"label": "Movie Clap (🎬 Season 01)", "template": "🎬 Season {season}"},
    {"label": "Short (S01)", "template": "📁 S{season}"},
    {"label": "Series + Season", "template": "📺 {series_name} S{season}"},
]

QUALITY_BUTTON_PRESETS = [
    {"label": "Default (720p 🔰)", "template": "{quality} 🔰"},
    {"label": "Film Strip (🎞 720p)", "template": "🎞 {quality}"},
    {"label": "Plain (720p)", "template": "{quality}"},
    {"label": "Brackets ([720p] 🔥)", "template": "🔥 [{quality}]"},
]


def render_button_format_preview(template: str, journey_name: str = "Sample Journey") -> str:
    """Render a button format template with sample episode metadata for preview."""
    now = datetime.now()
    sample_data = {
        "series_name": "Sample Series",
        "journey_name": journey_name,
        "start": "57",
        "end": "60",
        "episodes": "57 - 60",
        "season": "01",
        "quality": "720p",
        "date": now.strftime("%d-%m-%Y"),
        "date_short": now.strftime("%d-%m-%y"),
        "date_small": to_small_text(now.strftime("%d-%m-%y")),
        "day": now.strftime("%A"),
        "day_short": now.strftime("%a"),
        "delay": "1 Day Delay",
        "delay_short": "1d Delay",
        "delay_days": "1",
        "admin_name": "Admin",
        "admin_link": "@AdminUser",
    }
    return format_fillings(template or DEFAULT_BUTTON_FORMAT_TEMPLATE, sample_data)

def to_small_text(text: str) -> str:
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
    return "".join(superscript_map.get(c, c) for c in text)

def format_sec_name_inline(name: str) -> str:
    parts = name.split('\n', 1)
    if len(parts) == 1:
        for emoji in ['📅', '🗓️', '🗓', '📆']:
            if emoji in name:
                p = name.split(emoji, 1)
                parts = [p[0].strip(), f"{emoji}{p[1]}"]
                break
    if len(parts) > 1 and parts[1]:
        return f"{parts[0]} - {to_small_text(parts[1])}"
    return name

def format_sec_name_btn(name: str) -> str:
    parts = name.split('\n', 1)
    if len(parts) == 1:
        for emoji in ['📅', '🗓️', '🗓', '📆']:
            if emoji in name:
                p = name.split(emoji, 1)
                parts = [p[0].strip(), f"{emoji}{p[1]}"]
                break
    if len(parts) > 1 and parts[1]:
        return f"{parts[0]}\n{to_small_text(parts[1])}"
    return name

async def show_folder_management(client: Client, chat_id: int, message_id: int, series_id: int, section_id: int = 0, library_skip: int = 0):
    series = await database.get_series(series_id)
    if not series:
        try:
            if message_id:
                await client.edit_message_text(chat_id=chat_id, message_id=message_id, text="❌ Series not found.", reply_markup=InlineKeyboardMarkup([get_back_button(f"manage_series_skip_{library_skip}")]))
            else:
                await client.send_message(chat_id=chat_id, text="❌ Series not found.", reply_markup=InlineKeyboardMarkup([get_back_button(f"manage_series_skip_{library_skip}")]))
        except Exception:
            pass
        return

    is_root = (section_id == 0)
    current_sec = None
    if not is_root:
        current_sec = await database.get_section(section_id)
        if not current_sec:
            try:
                if message_id:
                    await client.edit_message_text(chat_id=chat_id, message_id=message_id, text="❌ Folder not found.", reply_markup=InlineKeyboardMarkup([InlineKeyboardButton("🔙 Back to Series", callback_data=f"browse_sec_{series_id}_0_{library_skip}")]))
                else:
                    await client.send_message(chat_id=chat_id, text="❌ Folder not found.", reply_markup=InlineKeyboardMarkup([InlineKeyboardButton("🔙 Back to Series", callback_data=f"browse_sec_{series_id}_0_{library_skip}")]))
            except Exception:
                pass
            return

    if is_root:
        name = series["title"]
        custom_msg = series.get("custom_msg")
        buttons_per_row = series.get("buttons_per_row", 2)
        custom_pic = series.get("custom_pic")
        type_str = "Series (Root)"
    else:
        name = format_sec_name_inline(current_sec["name"])
        custom_msg = current_sec.get("custom_msg")
        buttons_per_row = current_sec.get("buttons_per_row", 2)
        type_str = "Folder"

    custom_msg_status = custom_msg if custom_msg else "Default (Breadcrumbs / Description)"
    is_locked_val = series.get("is_locked", False) if is_root else current_sec.get("is_locked", False)
    locked_status_str = "Enabled 🔒 (Premium Required)" if is_locked_val else "Disabled 🔓"
    
    if is_root:
        src_chan = series.get("source_channel_id")
        src_chan_status = f"`{src_chan}`" if src_chan else "_None configured_"
        auto_detect_val = series.get("auto_detect_enabled", True)
        auto_detect_str = "Enabled ✅" if auto_detect_val else "Disabled 🔴"
        text = (
            f"⚙️ **{type_str} Settings: {name}**\n\n"
            f"💬 **Custom Message:**\n`{custom_msg_status}`\n\n"
            f"🔢 **Buttons per Row:** `{buttons_per_row}`\n\n"
            f"🔒 **Individual Lock:** `{locked_status_str}`\n\n"
            f"📢 **Source Channel:** {src_chan_status}\n"
            f"🤖 **Auto File Detection:** `{auto_detect_str}`\n\n"
            "Configure folder settings or perform administrative actions below:"
        )
    else:
        text = (
            f"⚙️ **{type_str} Settings: {name}**\n\n"
            f"💬 **Custom Message:**\n`{custom_msg_status}`\n\n"
            f"🔢 **Buttons per Row:** `{buttons_per_row}`\n\n"
            f"🔒 **Individual Lock:** `{locked_status_str}`\n\n"
            "Configure folder settings or perform administrative actions below:"
        )

    buttons_list = [
        [
            InlineKeyboardButton("💬 Edit Message", callback_data=f"edit_sec_msg_{series_id}_{section_id}_{library_skip}"),
            InlineKeyboardButton("🔢 Buttons Per Row", callback_data=f"edit_sec_cols_{series_id}_{section_id}_{library_skip}")
        ],
        [
            InlineKeyboardButton("✏️ Rename", callback_data=f"rename_series_opt_{series_id}_{library_skip}" if is_root else f"rename_sec_{series_id}_{section_id}_{library_skip}"),
            InlineKeyboardButton("🗑 Delete", callback_data=f"tree_del_series_{series_id}_{library_skip}" if is_root else f"tree_del_sec_{series_id}_{section_id}_{library_skip}")
        ],
        [
            InlineKeyboardButton("🔓 Disable Individual Lock" if is_locked_val else "🔒 Enable Individual Lock", callback_data=f"toggle_indiv_lock_{series_id}_{section_id}_{library_skip}")
        ]
    ]

    if is_root:
        buttons_list.append([
            InlineKeyboardButton("📢 Channel Config", callback_data=f"config_series_channel_{series_id}_{library_skip}"),
            InlineKeyboardButton("🔍 Scan Channel", callback_data=f"scan_mode_choose_{series_id}_{library_skip}")
        ])
        buttons_list.append([
            InlineKeyboardButton("🗑 Delete Entire Series", callback_data=f"delete_series_confirm_{series_id}_{library_skip}")
        ])

    if not is_root:
        buttons_list.append([
            InlineKeyboardButton("📂 Move Folder", callback_data=f"move_folder_select_{series_id}_{section_id}_{library_skip}_0")
        ])

    buttons_list.append([
        InlineKeyboardButton("🔙 Back to Folder", callback_data=f"browse_sec_{series_id}_{section_id}_{library_skip}")
    ])

    markup = InlineKeyboardMarkup(buttons_list)

    try:
        if message_id:
            await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
        else:
            await client.send_message(chat_id=chat_id, text=text, reply_markup=markup)
    except Exception as e:
        print(f"Error editing message in show_folder_management: {e}")
        try:
            if message_id:
                await client.delete_messages(chat_id=chat_id, message_ids=[message_id])
        except Exception as del_err:
            print(f"Error deleting message in show_folder_management: {del_err}")
        try:
            await client.send_message(chat_id=chat_id, text=text, reply_markup=markup)
        except Exception as send_err:
            print(f"Error sending message in show_folder_management: {send_err}")

async def show_series_browse(client: Client, chat_id: int, message_id: int, series_id: int, section_id: int = None, library_skip: int = 0):
    series = await database.get_series(series_id)
    if not series:
        try:
            if message_id:
                await client.edit_message_text(chat_id=chat_id, message_id=message_id, text="Series not found.", reply_markup=InlineKeyboardMarkup([get_back_button(f"manage_series_skip_{library_skip}")]))
            else:
                await client.send_message(chat_id=chat_id, text="Series not found.", reply_markup=InlineKeyboardMarkup([get_back_button(f"manage_series_skip_{library_skip}")]))
        except Exception:
            pass
        return

    current_sec = None
    if section_id:
        current_sec = await database.get_section(section_id)

    sections = await database.list_sections(series_id, parent_id=section_id)

    if section_id:
        custom_msg = current_sec.get("custom_msg") if current_sec else None
    else:
        custom_msg = series.get("custom_msg")

    if custom_msg and custom_msg.strip():
        text = custom_msg
    else:
        path_str = f"🎬 **Series:** {series['title']}"
        if section_id:
            sec_path = await database.get_section_path(section_id)
            path_str += f" › {sec_path}"

        text = f"{path_str}\n"
        desc = series.get('description', '')
        if desc and desc.strip() and desc.strip().lower() != 'none' and not section_id:
            text += f"_{desc.strip()}_\n"
        text += "\n"

    per_row = 2
    if section_id:
        if current_sec:
            per_row = current_sec.get("buttons_per_row", 2)
    else:
        per_row = series.get("buttons_per_row", 2)

    buttons = []

    if sections:
        row = []
        for s in sections:
            formatted_name = format_sec_name_btn(s['name'])
            has_leading_emoji = bool(formatted_name.lstrip()) and not formatted_name.lstrip()[0].isascii()
            if s.get("sec_type") == "files":
                btn_label = formatted_name if has_leading_emoji else f"📥 {formatted_name}"
                btn = InlineKeyboardButton(btn_label, callback_data=f"filesec_act_{series_id}_{s['id']}_{library_skip}")
            else:
                btn_label = formatted_name if has_leading_emoji else f"📁 {formatted_name}"
                btn = InlineKeyboardButton(btn_label, callback_data=f"browse_sec_{series_id}_{s['id']}_{library_skip}")
            row.append(btn)
            if len(row) == per_row:
                buttons.append(row)
                row = []
        if row:
            buttons.append(row)
    else:
        if not custom_msg:
            text += "_This folder is empty._\n"

    buttons.append([
        InlineKeyboardButton("➕ Add Button", callback_data=f"tree_add_btn_{series_id}_{section_id or 0}_{library_skip}"),
        InlineKeyboardButton("📦 Bulk Add", callback_data=f"tree_bulk_add_{series_id}_{section_id or 0}_{library_skip}")
    ])
    
    if section_id:
        buttons.append([
            InlineKeyboardButton("⚙️ Folder Management", callback_data=f"manage_folder_opt_{series_id}_{section_id}_{library_skip}")
        ])
    else:
        buttons.append([
            InlineKeyboardButton("⚙️ Series Management", callback_data=f"manage_folder_opt_{series_id}_0_{library_skip}")
        ])

    if section_id:
        parent_id = current_sec["parent_id"] if current_sec else None
        buttons.append([InlineKeyboardButton("🔙 Back", callback_data=f"browse_sec_{series_id}_{parent_id or 0}_{library_skip}")])
    else:
        journey_id = series.get("journey_id")
        if journey_id:
            buttons.append([InlineKeyboardButton("🔙 Back", callback_data=f"list_j_series_{journey_id}_{library_skip}")])
        else:
            buttons.append([InlineKeyboardButton("🔙 Back", callback_data=f"manage_series_skip_{library_skip}")])

    markup = InlineKeyboardMarkup(buttons)
    try:
        await client.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text=text,
            reply_markup=markup
        )
    except Exception as e:
        print(f"Error editing message text in show_series_browse: {e}")
        try:
            await client.delete_messages(chat_id=chat_id, message_ids=[message_id])
        except Exception as del_err:
            print(f"Error deleting message in show_series_browse: {del_err}")
        try:
            await client.send_message(
                chat_id=chat_id,
                text=text,
                reply_markup=markup
            )
        except Exception as e:
            print(f"Error sending text in show_series_browse: {e}")

async def show_manage_series(client: Client, chat_id: int, message_id: int, skip: int = 0):
    journeys = await database.list_journeys()
    settings = await database.get_settings()
    library_msg = settings.get("series_library_custom_msg")
    library_msg_status = library_msg if library_msg else "Default (None)"
    
    limit = 5
    text = "🗺️ **Journeys & Categories Library**\n\n" \
           f"💬 **Library Welcome Msg:**\n`{library_msg_status}`\n\n" \
           "Select a journey/category to manage its series and access controls:\n\n"
    buttons = []
    
    sliced_list = journeys[skip:skip+limit]
    if not sliced_list:
        text += "_No journeys created yet._"
    else:
        for j in sliced_list:
            text += f"▪️ **{j['name']}**\n"
            buttons.append([
                InlineKeyboardButton(f"🗺️ {j['name']}", callback_data=f"manage_journey_{j['id']}")
            ])
            
    pag_row = []
    if skip > 0:
        pag_row.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"manage_series_skip_{max(0, skip - limit)}"))
    if skip + limit < len(journeys):
        pag_row.append(InlineKeyboardButton("Next ➡️", callback_data=f"manage_series_skip_{skip + limit}"))
    if pag_row:
        buttons.append(pag_row)
        
    buttons.append([
        InlineKeyboardButton("➕ Create Journey", callback_data="create_journey_opt"),
        InlineKeyboardButton("💬 Message", callback_data="edit_library_msg_opt")
    ])
    buttons.append(get_back_button("main_panel"))
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_manage_series (Journeys): {e}")

async def show_journey_detail(client: Client, chat_id: int, message_id: int, journey_id: int):
    journey = await database.get_journey(journey_id)
    if not journey:
        try:
            await client.edit_message_text(chat_id=chat_id, message_id=message_id, text="❌ Journey not found.", reply_markup=InlineKeyboardMarkup([get_back_button("manage_series")]))
        except Exception:
            pass
        return
        
    desc = journey.get("description") or "_No description set._"
    text = (
        f"🗺️ **Journey Details: {journey['name']}**\n━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📝 **Description:**\n{desc}\n\n"
        f"💡 _For Access Locks, DB Channel, Update Alerts & Button Format, go to **⚙️ Journey Settings** below._\n\n"
        f"Select an option below:"
    )
    
    buttons = [
        [
            InlineKeyboardButton("🎬 View Series Library", callback_data=f"list_j_series_{journey_id}_0"),
            InlineKeyboardButton("➕ Create Series", callback_data=f"create_series_j_{journey_id}")
        ],
        [
            InlineKeyboardButton("⚙️ Journey Settings", callback_data=f"j_settings_{journey_id}")
        ],
        [
            InlineKeyboardButton("🔙 Back", callback_data="manage_series")
        ]
    ]
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_journey_detail: {e}")


async def show_journey_settings(client: Client, chat_id: int, message_id: int, journey_id: int):
    """Show the Journey Settings submenu containing access, DB, alerts, button format, and management actions."""
    journey = await database.get_journey(journey_id)
    if not journey:
        return await show_journey_detail(client, chat_id, message_id, journey_id)

    lock_status = "Enabled ✅" if journey["lock_buttons_enabled"] else "Disabled ❌"
    active_lock = "Enabled ✅" if journey["lock_active_series_enabled"] else "Disabled ❌"
    old_lock = "Enabled ✅" if journey["lock_old_series_enabled"] else "Disabled ❌"
    indiv_lock = "Enabled ✅" if journey["lock_individual_enabled"] else "Disabled ❌"
    db_channel = journey.get("db_channel_id")
    db_status = f"`{db_channel}`" if db_channel else "_Default Settings Fallback_ ⚠️"
    up_chan = journey.get("update_channel_id")
    up_enabled = journey.get("update_channel_enabled", True)
    up_chan_status = (
        f"`{up_chan}` ({'Auto-Post ON ✅' if up_enabled else 'Auto-Post OFF 🔴'})"
        if up_chan else "_Not Configured_ ❌"
    )
    up_tmpl = journey.get("update_msg_template") or "{series_name} latest episode ({date}) updated ✅\n\nBot : @{bot_username}"
    btn_tmpl = journey.get("button_name_template") or DEFAULT_BUTTON_FORMAT_TEMPLATE
    desc = journey.get("description") or "_No description set._"

    text = (
        f"⚙️ **Journey Settings: {journey['name']}**\n━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📝 **Description:**\n{desc}\n\n"
        f"🔒 **Access Control Summary:**\n"
        f"• **Master Switch:** {lock_status}\n"
        f"• **Lock Active Series:** {active_lock}\n"
        f"• **Lock Old Series:** {old_lock}\n"
        f"• **Individual Locks:** {indiv_lock}\n\n"
        f"📁 **DB Storage Channel:**\n"
        f"• **Channel ID:** {db_status}\n\n"
        f"📢 **Episode Update Alerts:**\n"
        f"• **Channel ID:** {up_chan_status}\n"
        f"• **Msg Template:** `{up_tmpl}`\n"
        f"• **Button Template:** `{btn_tmpl}`\n\n"
        f"Select a setting to configure:"
    )

    buttons = [
        [
            InlineKeyboardButton("🔒 Access Lock Settings", callback_data=f"j_lock_settings_{journey_id}"),
            InlineKeyboardButton("📁 Configure DB Channel", callback_data=f"config_j_db_{journey_id}")
        ],
        [
            InlineKeyboardButton("📢 Update Channel & Msg", callback_data=f"j_update_alerts_{journey_id}"),
            InlineKeyboardButton("🔘 Button Format", callback_data=f"j_btn_format_{journey_id}")
        ],
        [
            InlineKeyboardButton("✏️ Rename Journey", callback_data=f"rename_journey_opt_{journey_id}"),
            InlineKeyboardButton("📝 Edit Description", callback_data=f"edit_journey_desc_opt_{journey_id}")
        ],
        [
            InlineKeyboardButton("🗑 Delete Journey", callback_data=f"delete_journey_opt_{journey_id}")
        ],
        [
            InlineKeyboardButton("🔙 Back", callback_data=f"manage_journey_{journey_id}")
        ]
    ]
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_journey_settings: {e}")


def render_update_msg_preview(journey: dict, bot_username: str = "SampleBot", is_scan: bool = False, admin_name: str = "", admin_username: str = "", admin_link: str = "", admin_button_name: str = "") -> str:
    """Render a Journey's episode update message template with sample multi-quality data and active style."""
    now = datetime.now()
    if is_scan and journey and journey.get("scan_update_msg_template"):
        tmpl = journey["scan_update_msg_template"]
    else:
        tmpl = (journey and journey.get("update_msg_template")) or "{series_name} latest episode ({date}) updated ✅\n\nBot : @{bot_username}"
    style = (journey and journey.get("update_msg_style")) or "normal"
    sample_data = {
        "series_name": "Sample Series",
        "journey_name": journey["name"] if journey else "Sample Journey",
        "date": now.strftime("%d-%m-%Y"),
        "date_short": now.strftime("%d-%m-%y"),
        "date_small": to_small_text(now.strftime("%d-%m-%y")),
        "day": now.strftime("%A"),
        "day_short": now.strftime("%a"),
        "delay": "1 Day Delay",
        "delay_short": "1d Delay",
        "delay_days": "1",
        "episodes": "57 - 60",
        "start": "57",
        "end": "60",
        "season": "01",
        "quality": "480p, 720p, 1080p",
        "bot_username": bot_username or "SampleBot",
        "clone_bot": bot_username or "SampleBot",
        "admin_name": admin_name or "Admin",
        "admin_username": admin_username or "@AdminUser",
        "admin_link": admin_link or "https://t.me/AdminUser",
        "admin_button_name": admin_button_name or admin_name or "Report to admin",
    }
    rendered = format_fillings(tmpl, sample_data)
    return apply_message_style(rendered, style)


async def show_journey_update_alerts(client: Client, chat_id: int, message_id: int, journey_id: int):
    """Show the grouped Episode Update Alerts submenu (Enable/Disable + Channel + Msg Template + Style + Preview)."""
    journey = await database.get_journey(journey_id)
    if not journey:
        return await show_journey_detail(client, chat_id, message_id, journey_id)

    up_chan = journey.get("update_channel_id")
    up_enabled = journey.get("update_channel_enabled", True)
    up_chan_status = f"`{up_chan}`" if up_chan else "_Not Configured_ ❌"
    auto_post_status = "Enabled ✅" if up_enabled else "Disabled 🔴"
    style_key = journey.get("update_msg_style") or "normal"
    style_label = dict(MESSAGE_STYLES).get(style_key, "📝 Normal")
    has_scan_tmpl = bool(journey.get("scan_update_msg_template"))

    text = (
        f"📢 **Episode Update Alerts — {journey['name']}**\n━━━━━━━━━━━━━━━━━━━━\n\n"
        f"• **Update Channel ID:** {up_chan_status}\n"
        f"• **Auto-Post:** {auto_post_status}\n"
        f"• **Message Style:** {style_label}\n"
        f"• **Manual Template:** Configured ✅\n"
        f"• **Auto Scan Template:** {'Custom ✅' if has_scan_tmpl else 'Inherits Manual 🔄'}\n\n"
        f"Choose **Manual**, **Auto Scan**, or **Update Channel** below:"
    )

    buttons = [
        [
            InlineKeyboardButton("✋ Manual", callback_data=f"j_manual_up_tmpl_{journey_id}"),
            InlineKeyboardButton("🤖 Auto Scan", callback_data=f"j_scan_up_tmpl_{journey_id}"),
        ],
        [
            InlineKeyboardButton("📢 Update Channel", callback_data=f"config_j_up_chan_{journey_id}")
        ],
        [
            InlineKeyboardButton("🔙 Back", callback_data=f"j_settings_{journey_id}")
        ]
    ]
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_journey_update_alerts: {e}")


async def show_journey_manual_update_tmpl(client: Client, chat_id: int, message_id: int, journey_id: int):
    """Show the Manual Update Msg Template submenu with Enable/Disable, Style, Preview, Edit, and Reset."""
    journey = await database.get_journey(journey_id)
    if not journey:
        return await show_journey_detail(client, chat_id, message_id, journey_id)

    up_enabled = journey.get("update_channel_enabled", True)
    auto_post_status = "Enabled ✅" if up_enabled else "Disabled 🔴"
    toggle_label = "🔴 Disable Auto-Post" if up_enabled else "🟢 Enable Auto-Post"
    style_key = journey.get("update_msg_style") or "normal"
    style_label = dict(MESSAGE_STYLES).get(style_key, "📝 Normal")
    timer_sec = journey.get("auto_post_timer", 30)
    if timer_sec is None:
        timer_sec = 30
    timer_label = f"{timer_sec}s" if timer_sec > 0 else "Off (Manual Only)"
    manual_tmpl = journey.get("update_msg_template") or "{series_name} latest episode ({date}) updated ✅\n\nBot : @{bot_username}"

    text = (
        f"✋ **Manual Update Msg — {journey['name']}**\n━━━━━━━━━━━━━━━━━━━━\n\n"
        f"• **Auto-Post:** {auto_post_status}\n"
        f"• **Auto-Post Timer:** `{timer_label}`\n"
        f"• **Style:** {style_label}\n"
        f"• **Active Template:**\n`{manual_tmpl}`"
    )

    buttons = [
        [
            InlineKeyboardButton(toggle_label, callback_data=f"tog_j_up_chan_{journey_id}_manual"),
            InlineKeyboardButton("👁 Preview Message", callback_data=f"j_up_msg_preview_{journey_id}"),
        ],
        [
            InlineKeyboardButton(f"🎨 Style: {style_label}", callback_data=f"j_up_style_{journey_id}_manual"),
            InlineKeyboardButton(f"⏱ Timer: {timer_sec}s" if timer_sec > 0 else "⏱ Timer: Off", callback_data=f"j_up_timer_{journey_id}_manual"),
        ],
        [
            InlineKeyboardButton("✏️ Edit Template", callback_data=f"config_j_up_tmpl_{journey_id}"),
            InlineKeyboardButton("🔄 Reset Default", callback_data=f"j_manual_up_tmpl_reset_{journey_id}"),
        ],
        [InlineKeyboardButton("🔙 Back", callback_data=f"j_update_alerts_{journey_id}")],
    ]
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_journey_manual_update_tmpl: {e}")


async def show_journey_scan_update_tmpl(client: Client, chat_id: int, message_id: int, journey_id: int):
    """Show the Auto Scan Update Msg Template submenu with Enable/Disable, Style, Preview, Edit, and Reset."""
    journey = await database.get_journey(journey_id)
    if not journey:
        return await show_journey_detail(client, chat_id, message_id, journey_id)

    up_enabled = journey.get("update_channel_enabled", True)
    auto_post_status = "Enabled ✅" if up_enabled else "Disabled 🔴"
    toggle_label = "🔴 Disable Auto-Post" if up_enabled else "🟢 Enable Auto-Post"
    style_key = journey.get("update_msg_style") or "normal"
    style_label = dict(MESSAGE_STYLES).get(style_key, "📝 Normal")
    timer_sec = journey.get("scan_auto_post_timer", 30)
    if timer_sec is None:
        timer_sec = 30
    timer_label = f"{timer_sec}s" if timer_sec > 0 else "Off (Manual Only)"
    manual_tmpl = journey.get("update_msg_template") or "{series_name} latest episode ({date}) updated ✅\n\nBot : @{bot_username}"
    scan_tmpl = journey.get("scan_update_msg_template") or ""

    text = (
        f"🤖 **Auto Scan Update Msg — {journey['name']}**\n━━━━━━━━━━━━━━━━━━━━\n\n"
        f"• **Auto-Post:** {auto_post_status}\n"
        f"• **Auto-Post Timer:** `{timer_label}`\n"
        f"• **Style:** {style_label}\n"
        f"• **Active Template:**\n`{scan_tmpl or manual_tmpl}`{' _(Inherited from Manual)_' if not scan_tmpl else ''}"
    )

    buttons = [
        [
            InlineKeyboardButton(toggle_label, callback_data=f"tog_j_up_chan_{journey_id}_scan"),
            InlineKeyboardButton("👁 Preview Message", callback_data=f"j_scan_up_msg_preview_{journey_id}"),
        ],
        [
            InlineKeyboardButton(f"🎨 Style: {style_label}", callback_data=f"j_up_style_{journey_id}_scan"),
            InlineKeyboardButton(f"⏱ Timer: {timer_sec}s" if timer_sec > 0 else "⏱ Timer: Off", callback_data=f"j_up_timer_{journey_id}_scan"),
        ],
        [
            InlineKeyboardButton("✏️ Edit Template", callback_data=f"config_j_scan_up_tmpl_{journey_id}"),
            InlineKeyboardButton("🔄 Reset (Inherit)", callback_data=f"j_scan_up_tmpl_reset_{journey_id}"),
        ],
        [InlineKeyboardButton("🔙 Back", callback_data=f"j_update_alerts_{journey_id}")],
    ]
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_journey_scan_update_tmpl: {e}")


async def show_journey_update_style(client: Client, chat_id: int, message_id: int, journey_id: int, back_mode: str = "manual"):
    """Show formatting style options (Normal, Bold, Italic, Bold + Italic, Mono) for Update Messages."""
    journey = await database.get_journey(journey_id)
    if not journey:
        return await show_journey_detail(client, chat_id, message_id, journey_id)

    current_style = journey.get("update_msg_style") or "normal"
    style_label = dict(MESSAGE_STYLES).get(current_style, "📝 Normal")

    text = (
        f"🎨 **Update Message Style — {journey['name']}**\n━━━━━━━━━━━━━━━━━━━━\n\n"
        f"• **Active Style:** {style_label}\n\n"
        f"Choose how the auto update message should be formatted when posted:"
    )

    buttons = []
    for key, label in MESSAGE_STYLES:
        prefix = "✅ " if key == current_style else ""
        buttons.append([
            InlineKeyboardButton(f"{prefix}{label}", callback_data=f"set_j_up_style_{journey_id}_{back_mode}_{key}")
        ])
    preview_cb = f"j_scan_up_msg_preview_{journey_id}" if back_mode == "scan" else f"j_up_msg_preview_{journey_id}"
    back_cb = f"j_scan_up_tmpl_{journey_id}" if back_mode == "scan" else f"j_manual_up_tmpl_{journey_id}"
    buttons.append([
        InlineKeyboardButton("👁 Preview Message", callback_data=preview_cb)
    ])
    buttons.append([
        InlineKeyboardButton("🔙 Back", callback_data=back_cb)
    ])

    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_journey_update_style: {e}")


async def show_journey_auto_post_timer(client: Client, chat_id: int, message_id: int, journey_id: int, back_mode: str = "manual"):
    """Show Auto-Post Timer configuration for Manual or Auto Scan update messages."""
    journey = await database.get_journey(journey_id)
    if not journey:
        return await show_journey_detail(client, chat_id, message_id, journey_id)

    is_scan = (back_mode == "scan")
    timer_key = "scan_auto_post_timer" if is_scan else "auto_post_timer"
    current_timer = journey.get(timer_key, 30)
    if current_timer is None:
        current_timer = 30

    mode_title = "🤖 Auto Scan" if is_scan else "✋ Manual"
    timer_display = f"`{current_timer}s`" if current_timer > 0 else "`Off (Wait for Admin)`"

    text = (
        f"⏱ **Auto-Post Timer ({mode_title}) — {journey['name']}**\n━━━━━━━━━━━━━━━━━━━━\n\n"
        f"• **Current Timer:** {timer_display}\n\n"
        f"When **Auto-Post** is enabled and the Admin does not click **Send Message** within this time, "
        f"the update message will be **automatically posted** to the Update Channel.\n\n"
        f"_(Default: 30 seconds)_"
    )

    presets = [10, 15, 30, 45, 60, 120]
    row1 = []
    row2 = []
    for i, sec in enumerate(presets):
        prefix = "✅ " if sec == current_timer else ""
        label = f"{prefix}{sec}s" + (" (Default)" if sec == 30 and sec != current_timer else "")
        btn = InlineKeyboardButton(label, callback_data=f"set_j_up_timer_{journey_id}_{back_mode}_{sec}")
        if i < 3:
            row1.append(btn)
        else:
            row2.append(btn)

    back_cb = f"j_scan_up_tmpl_{journey_id}" if is_scan else f"j_manual_up_tmpl_{journey_id}"
    off_prefix = "✅ " if current_timer == 0 else ""
    buttons = [
        row1,
        row2,
        [
            InlineKeyboardButton("✏️ Custom Seconds", callback_data=f"custom_j_up_timer_{journey_id}_{back_mode}"),
            InlineKeyboardButton(f"{off_prefix}🔕 Disable (0s)", callback_data=f"set_j_up_timer_{journey_id}_{back_mode}_0"),
        ],
        [
            InlineKeyboardButton("🔙 Back", callback_data=back_cb)
        ]
    ]

    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_journey_auto_post_timer: {e}")


async def show_series_channel_config(client: Client, chat_id: int, message_id: int, series_id: int, library_skip: int = 0):
    """Show Channel Config menu for a Series: Auto File Detection toggle + Source Channel ID setup."""
    series = await database.get_series(series_id)
    if not series:
        return

    src_chan = series.get("source_channel_id")
    src_chan_status = f"`{src_chan}`" if src_chan else "_None configured_"
    auto_detect = series.get("auto_detect_enabled", True)
    auto_detect_status = "Enabled ✅" if auto_detect else "Disabled 🔴"
    toggle_label = "🔴 Disable Auto File Detection" if auto_detect else "🟢 Enable Auto File Detection"

    sched_raw = series.get("schedule_days", "")
    sched_str = format_schedule_days(sched_raw, short=True)
    sched_display = f"`{sched_str}`" if sched_str else "_Not set (Uses Today)_"
    delay_days = series.get("schedule_delay_days", 2)
    if delay_days not in (1, 2):
        delay_days = 2

    text = (
        f"📢 **Channel Config — {series['title']}**\n━━━━━━━━━━━━━━━━━━━━\n\n"
        f"• **Source Channel ID:** {src_chan_status}\n"
        f"• **Auto File Detection:** {auto_detect_status}\n"
        f"• **Schedule Days:** {sched_display}\n"
        f"• **Delay Window:** `{delay_days} Day(s)` _(snaps late uploads to scheduled day)_\n\n"
        f"When **Auto File Detection** is enabled, the bot actively listens to the Source Channel "
        f"for new files/posts, automatically creates buttons, and sends the update message.\n"
        f"Disable it when a season ends to save resources without removing the Channel ID."
    )

    buttons = [
        [
            InlineKeyboardButton(toggle_label, callback_data=f"toggle_series_autodetect_{series_id}_{library_skip}")
        ],
        [
            InlineKeyboardButton("📡 Configure Channel ID", callback_data=f"set_series_channel_id_{series_id}_{library_skip}"),
            InlineKeyboardButton("📅 Schedule Days", callback_data=f"series_sched_days_{series_id}_{library_skip}")
        ],
        [
            InlineKeyboardButton("🔙 Back to Series Settings", callback_data=f"manage_folder_opt_{series_id}_0_{library_skip}")
        ]
    ]

    try:
        if message_id:
            await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
        else:
            await client.send_message(chat_id=chat_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_series_channel_config: {e}")


async def show_series_schedule_days(client: Client, chat_id: int, message_id: int, series_id: int, library_skip: int = 0):
    """Show multi-select Schedule Days (Mon-Sun) and Delay Window (1 or 2 days) for a Series."""
    series = await database.get_series(series_id)
    if not series:
        return

    selected_days = set(parse_schedule_days(series.get("schedule_days", "")))
    delay_days = series.get("schedule_delay_days", 2)
    if delay_days not in (1, 2):
        delay_days = 2

    selected_str = ", ".join(WEEKDAY_NAMES[d] for d in sorted(selected_days)) if selected_days else "_None (Uses Today)_"

    text = (
        f"📅 **Schedule Days — {series['title']}**\n━━━━━━━━━━━━━━━━━━━━\n\n"
        f"• **Selected Days:** {selected_str}\n"
        f"• **Delay Window:** `{delay_days} Day(s)`\n\n"
        f"Select one or more release days for this series.\n"
        f"If a scheduled episode is uploaded **{delay_days} day(s) late**, the bot will automatically "
        f"use the scheduled day's date for **buttons** and **update messages** (and populate `{{delay}}` / `{{day}}` fillings)."
    )

    buttons = []
    row = []
    for idx, day_name in enumerate(WEEKDAY_NAMES):
        prefix = "✅ " if idx in selected_days else "⬜ "
        row.append(InlineKeyboardButton(f"{prefix}{day_name}", callback_data=f"toggle_series_sched_day_{series_id}_{idx}_{library_skip}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)

    delay_label = f"⏱ Delay Window: {delay_days} Day{'s' if delay_days > 1 else ''} (Tap to switch)"
    buttons.append([
        InlineKeyboardButton(delay_label, callback_data=f"toggle_series_sched_delay_{series_id}_{library_skip}")
    ])
    if selected_days:
        buttons.append([
            InlineKeyboardButton("🗑 Clear All Days", callback_data=f"clear_series_sched_days_{series_id}_{library_skip}")
        ])
    buttons.append([
        InlineKeyboardButton("🔙 Back to Channel Config", callback_data=f"config_series_channel_{series_id}_{library_skip}")
    ])

    try:
        if message_id:
            await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
        else:
            await client.send_message(chat_id=chat_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_series_schedule_days: {e}")


async def show_journey_button_format(client: Client, chat_id: int, message_id: int, journey_id: int):
    """Top-level Button Format menu: choose between Manual Templates and Auto Scan Templates."""
    journey = await database.get_journey(journey_id)
    if not journey:
        return await show_journey_detail(client, chat_id, message_id, journey_id)

    ep_tmpl = journey.get("button_name_template") or DEFAULT_BUTTON_FORMAT_TEMPLATE
    scan_tmpl = journey.get("scan_button_name_template") or ""
    season_tmpl = journey.get("season_button_template") or DEFAULT_SEASON_BUTTON_TEMPLATE
    quality_tmpl = journey.get("quality_button_template") or DEFAULT_QUALITY_BUTTON_TEMPLATE

    text = (
        f"🔘 **Button Format — {journey['name']}**\n━━━━━━━━━━━━━━━━━━━━\n\n"
        f"• **Manual Episode:** `{ep_tmpl}`\n"
        f"• **Auto Scan Episode:** `{scan_tmpl or ep_tmpl}`{' _(Inherited)_' if not scan_tmpl else ''}\n"
        f"• **Season Folder:** `{season_tmpl}`\n"
        f"• **Quality Folder:** `{quality_tmpl}`\n\n"
        f"Select a section below to configure its templates:"
    )

    buttons = [
        [
            InlineKeyboardButton("✋ Manual Templates", callback_data=f"j_ep_btn_format_{journey_id}"),
            InlineKeyboardButton("🤖 Auto Scan", callback_data=f"j_scan_btn_menu_{journey_id}"),
        ],
        [
            InlineKeyboardButton("🔙 Back", callback_data=f"j_settings_{journey_id}")
        ]
    ]

    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_journey_button_format: {e}")


async def show_journey_scan_button_menu(client: Client, chat_id: int, message_id: int, journey_id: int):
    """Auto Scan Templates submenu: configure Scan Episode, Season, and Quality templates."""
    journey = await database.get_journey(journey_id)
    if not journey:
        return await show_journey_detail(client, chat_id, message_id, journey_id)

    ep_tmpl = journey.get("button_name_template") or DEFAULT_BUTTON_FORMAT_TEMPLATE
    scan_tmpl = journey.get("scan_button_name_template") or ""
    season_tmpl = journey.get("season_button_template") or DEFAULT_SEASON_BUTTON_TEMPLATE
    quality_tmpl = journey.get("quality_button_template") or DEFAULT_QUALITY_BUTTON_TEMPLATE

    text = (
        f"🤖 **Auto Scan Templates — {journey['name']}**\n━━━━━━━━━━━━━━━━━━━━\n\n"
        f"• **Scan Episode Button:** `{scan_tmpl or ep_tmpl}`{' _(Inherited)_' if not scan_tmpl else ''}\n"
        f"• **Season Folder:** `{season_tmpl}`\n"
        f"• **Quality Folder:** `{quality_tmpl}`\n\n"
        f"Choose which template to configure:"
    )

    buttons = [
        [InlineKeyboardButton("🤖 Scan Episode Template", callback_data=f"j_scan_btn_format_{journey_id}")],
        [
            InlineKeyboardButton("📁 Season Template", callback_data=f"j_season_btn_format_{journey_id}_scan"),
            InlineKeyboardButton("🎚 Quality Template", callback_data=f"j_quality_btn_format_{journey_id}_scan"),
        ],
        [InlineKeyboardButton("🔙 Back", callback_data=f"j_btn_format_{journey_id}")],
    ]

    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_journey_scan_button_menu: {e}")


async def show_journey_ep_button_format(client: Client, chat_id: int, message_id: int, journey_id: int):
    """Show the Episode Button Format submenu with presets, default selection, custom input, and live preview."""
    journey = await database.get_journey(journey_id)
    if not journey:
        return await show_journey_detail(client, chat_id, message_id, journey_id)

    current_tmpl = journey.get("button_name_template") or DEFAULT_BUTTON_FORMAT_TEMPLATE
    preview_text = render_button_format_preview(current_tmpl, journey["name"])
    is_default = (current_tmpl == DEFAULT_BUTTON_FORMAT_TEMPLATE)

    text = (
        f"📥 **Episode Button Format — {journey['name']}**\n━━━━━━━━━━━━━━━━━━━━\n\n"
        f"• **Active Template:** `{current_tmpl}`{' _(Default)_' if is_default else ''}\n"
        f"• **Live Preview:** `{preview_text}`\n\n"
        f"Tap the **Preview Button** below to see how it looks, choose a preset template, or set a custom format:"
    )

    buttons = [
        [
            InlineKeyboardButton(f"👁 Preview: {preview_text}", callback_data=f"j_btn_preview_{journey_id}")
        ]
    ]

    for idx, preset in enumerate(BUTTON_FORMAT_PRESETS):
        is_selected = (current_tmpl == preset["template"])
        prefix = "✅ " if is_selected else ""
        buttons.append([
            InlineKeyboardButton(f"{prefix}{preset['label']}", callback_data=f"j_btn_preset_{journey_id}_{idx}")
        ])

    buttons.append([
        InlineKeyboardButton("✏️ Custom Template", callback_data=f"config_j_btn_tmpl_{journey_id}"),
        InlineKeyboardButton("🔄 Reset Default", callback_data=f"j_btn_reset_{journey_id}")
    ])
    buttons.append([
        InlineKeyboardButton("🔙 Back", callback_data=f"j_btn_format_{journey_id}")
    ])

    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_journey_ep_button_format: {e}")


async def show_journey_scan_button_format(client: Client, chat_id: int, message_id: int, journey_id: int):
    """Show the Auto Scan Button Format submenu for a Journey."""
    journey = await database.get_journey(journey_id)
    if not journey:
        return await show_journey_detail(client, chat_id, message_id, journey_id)

    ep_default = journey.get("button_name_template") or DEFAULT_BUTTON_FORMAT_TEMPLATE
    scan_tmpl = journey.get("scan_button_name_template") or ""
    effective_tmpl = scan_tmpl or ep_default
    preview_text = render_button_format_preview(effective_tmpl, journey["name"])
    is_inherited = not bool(scan_tmpl)

    text = (
        f"🤖 **Auto Scan Button Format — {journey['name']}**\n━━━━━━━━━━━━━━━━━━━━\n\n"
        f"• **Active Template:** `{effective_tmpl}`{' _(Inherited from Episode Format)_' if is_inherited else ''}\n"
        f"• **Live Preview:** `{preview_text}`\n\n"
        f"Used when **Scan Channel** (Auto or Batch Import) creates episode buttons. Choose a preset or set a custom template:"
    )

    buttons = [
        [InlineKeyboardButton(f"👁 Preview: {preview_text}", callback_data=f"j_scan_btn_preview_{journey_id}")]
    ]
    for idx, preset in enumerate(BUTTON_FORMAT_PRESETS):
        prefix = "✅ " if scan_tmpl == preset["template"] else ""
        buttons.append([
            InlineKeyboardButton(f"{prefix}{preset['label']}", callback_data=f"j_scan_btn_preset_{journey_id}_{idx}")
        ])
    buttons.append([
        InlineKeyboardButton("✏️ Custom Template", callback_data=f"config_j_scan_btn_tmpl_{journey_id}"),
        InlineKeyboardButton("🔄 Reset (Inherit)", callback_data=f"j_scan_btn_reset_{journey_id}")
    ])
    buttons.append([InlineKeyboardButton("🔙 Back", callback_data=f"j_scan_btn_menu_{journey_id}")])

    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_journey_scan_button_format: {e}")


async def show_journey_season_button_format(client: Client, chat_id: int, message_id: int, journey_id: int, back_mode: str = "manual"):
    """Show the Season Button Format submenu for a Journey."""
    journey = await database.get_journey(journey_id)
    if not journey:
        return await show_journey_detail(client, chat_id, message_id, journey_id)

    current_tmpl = journey.get("season_button_template") or DEFAULT_SEASON_BUTTON_TEMPLATE
    preview_text = render_button_format_preview(current_tmpl, journey["name"])
    is_default = (current_tmpl == DEFAULT_SEASON_BUTTON_TEMPLATE)

    text = (
        f"📁 **Season Button Format — {journey['name']}**\n━━━━━━━━━━━━━━━━━━━━\n\n"
        f"• **Active Template:** `{current_tmpl}`{' _(Default)_' if is_default else ''}\n"
        f"• **Live Preview:** `{preview_text}`\n\n"
        f"Choose a preset or set a custom Season folder template (supports `{{season}}`, `{{series_name}}`, etc.):"
    )

    buttons = [
        [InlineKeyboardButton(f"👁 Preview: {preview_text}", callback_data=f"j_season_btn_preview_{journey_id}")]
    ]
    for idx, preset in enumerate(SEASON_BUTTON_PRESETS):
        prefix = "✅ " if current_tmpl == preset["template"] else ""
        buttons.append([
            InlineKeyboardButton(f"{prefix}{preset['label']}", callback_data=f"j_season_btn_preset_{journey_id}_{idx}")
        ])
    buttons.append([
        InlineKeyboardButton("✏️ Custom Template", callback_data=f"config_j_season_btn_tmpl_{journey_id}"),
        InlineKeyboardButton("🔄 Reset Default", callback_data=f"j_season_btn_reset_{journey_id}")
    ])
    back_cb = f"j_scan_btn_menu_{journey_id}" if back_mode == "scan" else f"j_scan_btn_menu_{journey_id}"
    buttons.append([InlineKeyboardButton("🔙 Back", callback_data=back_cb)])

    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_journey_season_button_format: {e}")


async def show_journey_quality_button_format(client: Client, chat_id: int, message_id: int, journey_id: int, back_mode: str = "manual"):
    """Show the Quality Button Format submenu for a Journey."""
    journey = await database.get_journey(journey_id)
    if not journey:
        return await show_journey_detail(client, chat_id, message_id, journey_id)

    current_tmpl = journey.get("quality_button_template") or DEFAULT_QUALITY_BUTTON_TEMPLATE
    preview_text = render_button_format_preview(current_tmpl, journey["name"])
    is_default = (current_tmpl == DEFAULT_QUALITY_BUTTON_TEMPLATE)

    text = (
        f"🎚 **Quality Button Format — {journey['name']}**\n━━━━━━━━━━━━━━━━━━━━\n\n"
        f"• **Active Template:** `{current_tmpl}`{' _(Default)_' if is_default else ''}\n"
        f"• **Live Preview:** `{preview_text}`\n\n"
        f"Choose a preset or set a custom Quality folder template (supports `{{quality}}`, `{{season}}`, `{{series_name}}`, etc.):"
    )

    buttons = [
        [InlineKeyboardButton(f"👁 Preview: {preview_text}", callback_data=f"j_quality_btn_preview_{journey_id}")]
    ]
    for idx, preset in enumerate(QUALITY_BUTTON_PRESETS):
        prefix = "✅ " if current_tmpl == preset["template"] else ""
        buttons.append([
            InlineKeyboardButton(f"{prefix}{preset['label']}", callback_data=f"j_quality_btn_preset_{journey_id}_{idx}")
        ])
    buttons.append([
        InlineKeyboardButton("✏️ Custom Template", callback_data=f"config_j_quality_btn_tmpl_{journey_id}"),
        InlineKeyboardButton("🔄 Reset Default", callback_data=f"j_quality_btn_reset_{journey_id}")
    ])
    back_cb = f"j_scan_btn_menu_{journey_id}" if back_mode == "scan" else f"j_scan_btn_menu_{journey_id}"
    buttons.append([InlineKeyboardButton("🔙 Back", callback_data=back_cb)])

    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_journey_quality_button_format: {e}")

async def show_manage_series_journey(client: Client, chat_id: int, message_id: int, journey_id: int, skip: int = 0):
    journey = await database.get_journey(journey_id)
    if not journey:
        return await show_manage_series(client, chat_id, message_id)
        
    settings = await database.get_settings()
    limit = settings.get("series_buttons_per_page", 5)
    
    series_list = await database.list_series(journey_id=journey_id)
    text = f"🎬 **Video Series Library — {journey['name']}**\n\nSelect a series to browse/configure:\n\n"
    buttons = []
    
    sliced_list = series_list[skip:skip+limit]
    if not sliced_list:
        text += "_No series created yet in this journey or page is empty._"
    else:
        for s in sliced_list:
            buttons.append([
                InlineKeyboardButton(f"🎬 {s['title']}", callback_data=f"browse_sec_{s['id']}_0_{skip}")
            ])
            
    pag_row = []
    if skip > 0:
        pag_row.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"list_j_series_{journey_id}_{max(0, skip - limit)}"))
    if skip + limit < len(series_list):
        pag_row.append(InlineKeyboardButton("Next ➡️", callback_data=f"list_j_series_{journey_id}_{skip + limit}"))
    if pag_row:
        buttons.append(pag_row)
    
    buttons.append([
        InlineKeyboardButton("⚙️ Series Management", callback_data=f"j_series_management_menu_{journey_id}")
    ])
    buttons.append([InlineKeyboardButton("🔙 Back", callback_data=f"manage_journey_{journey_id}")])
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_manage_series_journey: {e}")
        try:
            await client.delete_messages(chat_id=chat_id, message_ids=[message_id])
        except Exception as del_err:
            print(f"Error deleting message in show_manage_series_journey: {del_err}")
        try:
            await client.send_message(chat_id=chat_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
        except Exception as send_err:
            print(f"Error sending message in show_manage_series_journey: {send_err}")

async def show_journey_lock_settings(client: Client, chat_id: int, message_id: int, journey_id: int):
    journey = await database.get_journey(journey_id)
    if not journey:
        return await show_manage_series(client, chat_id, message_id)
        
    lock_status = "Enabled ✅" if journey["lock_buttons_enabled"] else "Disabled ❌"
    active_enabled = journey["lock_active_series_enabled"]
    active_status = "Enabled ✅" if active_enabled else "Disabled ❌"
    old_status = "Enabled ✅" if journey["lock_old_series_enabled"] else "Disabled ❌"
    indiv_status = "Enabled ✅" if journey["lock_individual_enabled"] else "Disabled ❌"
    
    is_locked_val = journey.get("is_locked", False)
    j_lock_status_str = "Enabled 🔒 (Premium Required)" if is_locked_val else "Disabled 🔓"
    
    if active_enabled:
        day_based_status = "Enabled ✅" if journey["lock_day_based_enabled"] else "Disabled ❌"
        window = journey["lock_time_window"]
        if window == 0:
            duration_str = "Disabled (Latest only) ❌"
        elif window % 24 == 0:
            days = window // 24
            duration_str = f"{days} day(s) ✅"
        else:
            duration_str = f"{window} hour(s) ✅"
    else:
        day_based_status = "Inactive (Requires Lock Active Series ON) ⚠️"
        duration_str = "Inactive (Requires Lock Active Series ON) ⚠️"
        
    text = (
        f"🔒 **Lock Settings — {journey['name']}**\n\n"
        f"🔒 **Entire Journey Lock:** {j_lock_status_str}\n"
        f"⚡ **Lock Buttons Master Switch:** {lock_status}\n"
        f"🎬 **Lock Active Series:** {active_status}\n"
        f"⏳ **Lock Old/Non-Active Series:** {old_status}\n"
        f"⏱ **Day-Based Lock for Active Series:** {day_based_status}\n"
        f"📅 **Active Series Unlock Duration:** `{duration_str}`\n"
        f"🔓 **Individual Lock Switch:** {indiv_status}\n\n"
        f"**Access Control Logic:**\n"
        f"• If **Entire Journey Lock** is enabled, all contents under this Journey are completely restricted to premium users.\n"
        f"• Master Switch must be enabled for other locks (Active, Old, Individual) to apply.\n"
        f"• If Lock Active Series is enabled, files in active series are locked. If Day-Based Lock is ON, they unlock within the duration window; otherwise, only the latest section is unlocked.\n"
        f"• If Lock Old Series is enabled, all non-active series folders are restricted to premium.\n"
        f"• If Individual Lock Switch is enabled, any series/folder with individual lock enabled is restricted."
    )
    
    toggle_btn_text = "🔴 Disable Master Switch" if journey["lock_buttons_enabled"] else "🟢 Enable Master Switch"
    active_btn_text = "🎬 Lock Active: ON" if journey["lock_active_series_enabled"] else "🎬 Lock Active: OFF"
    old_btn_text = "⏳ Lock Old: ON" if journey["lock_old_series_enabled"] else "⏳ Lock Old: OFF"
    day_based_btn_text = "⏱ Day-Based: ON" if journey["lock_day_based_enabled"] else "⏱ Day-Based: OFF"
    indiv_btn_text = "🔓 Individual Lock: ON" if journey["lock_individual_enabled"] else "🔓 Individual Lock: OFF"
    journey_lock_btn_text = "🔓 Unlock Entire Journey" if is_locked_val else "🔒 Lock Entire Journey"
    
    markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(journey_lock_btn_text, callback_data=f"tog_j_is_locked_{journey_id}")
        ],
        [
            InlineKeyboardButton(toggle_btn_text, callback_data=f"tog_j_lock_b_{journey_id}"),
            InlineKeyboardButton(old_btn_text, callback_data=f"tog_j_lock_o_{journey_id}")
        ],
        [
            InlineKeyboardButton(active_btn_text, callback_data=f"tog_j_lock_a_{journey_id}"),
            InlineKeyboardButton(day_based_btn_text, callback_data=f"tog_j_lock_d_{journey_id}")
        ],
        [
            InlineKeyboardButton(indiv_btn_text, callback_data=f"tog_j_lock_i_{journey_id}"),
            InlineKeyboardButton("🔄 Reset All Locks", callback_data=f"reset_j_locks_btn_{journey_id}")
        ],
        [
            InlineKeyboardButton("📅 Edit Duration", callback_data=f"edit_j_unlock_dur_{journey_id}"),
            InlineKeyboardButton("📁 Config Active List", callback_data=f"config_j_active_{journey_id}_0")
        ],
        [
            InlineKeyboardButton("🔙 Back", callback_data=f"j_settings_{journey_id}")
        ]
    ])
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
    except Exception as e:
        print(f"Error rendering show_journey_lock_settings: {e}")

async def show_journey_active_series_config(client: Client, chat_id: int, message_id: int, journey_id: int, skip: int = 0):
    journey = await database.get_journey(journey_id)
    if not journey:
        return await show_manage_series(client, chat_id, message_id)
        
    series_list = await database.list_series(journey_id=journey_id)
    limit = 5
    
    text = (
        f"🎬 **Configure Active Series — {journey['name']}**\n\n"
        "Select active/inactive series. Non-active series are locked for non-premium users.\n\n"
        "• ✅ = Active (open to everyone)\n"
        "• ❌ = Inactive (restricted to premium/subscribers)\n\n"
        "Click on any series below to toggle active status:"
    )
    
    buttons = []
    sliced_list = series_list[skip:skip+limit]
    
    for s in sliced_list:
        status_emoji = "✅" if s.get("is_active", True) else "❌"
        buttons.append([
            InlineKeyboardButton(f"{status_emoji} {s['title']}", callback_data=f"tog_j_ser_active_{journey_id}_{s['id']}_{skip}")
        ])
        
    pag_row = []
    if skip > 0:
        pag_row.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"config_j_active_{journey_id}_{max(0, skip - limit)}"))
    if skip + limit < len(series_list):
        pag_row.append(InlineKeyboardButton("Next ➡️", callback_data=f"config_j_active_{journey_id}_{skip + limit}"))
    if pag_row:
        buttons.append(pag_row)
        
    buttons.append([InlineKeyboardButton("🔙 Back to Locks Settings", callback_data=f"j_lock_settings_{journey_id}")])
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_journey_active_series_config: {e}")

async def show_series_management_menu(client: Client, chat_id: int, message_id: int, journey_id: int):
    settings = await database.get_settings()
    limit = settings.get("series_buttons_per_page", 5)
    custom_msg = settings.get("series_library_custom_msg")
    msg_status = "Set ✅" if custom_msg else "Not Set ❌"
    
    text = (
        "⚙️ **Series Library Management**\n\n"
        f"🔢 **User Series Pagination Limit:** `{limit}` buttons per page\n"
        f"💬 **Library Custom Message:** {msg_status}\n\n"
        "Choose a configuration option below:"
    )
    
    markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔢 Edit Buttons per Page", callback_data=f"edit_series_pag_limit_{journey_id}"),
            InlineKeyboardButton("💬 Edit Library Message", callback_data=f"edit_series_library_msg_{journey_id}")
        ],
        [
            InlineKeyboardButton("↕️ Reorder Series List", callback_data=f"series_reorder_menu_{journey_id}")
        ],
        [
            InlineKeyboardButton("🔙 Back", callback_data=f"list_j_series_{journey_id}_0")
        ]
    ])
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
    except Exception as e:
        print(f"Error rendering series_management_menu: {e}")

async def show_series_reorder_menu(client: Client, chat_id: int, message_id: int, journey_id: int, selected_ids: list = None):
    if selected_ids is None:
        selected_ids = []
        
    def get_number_emoji(num: int) -> str:
        emojis = {
            1: "1️⃣", 2: "2️⃣", 3: "3️⃣", 4: "4️⃣", 5: "5️⃣",
            6: "6️⃣", 7: "7️⃣", 8: "8️⃣", 9: "9️⃣", 10: "🔟"
        }
        return emojis.get(num, f"[{num}]")
        
    series_list = await database.list_series(journey_id=journey_id)
    text = (
        "↕️ **Reorder Video Series**\n\n"
        "Select the series in the order you want them to display. "
        "Selected ones will show first (in selection sequence), and remaining unselected series will follow in their current relative order:\n\n"
    )
    
    if selected_ids:
        text += "📝 **Current Selection Order:**\n"
        for idx, sid in enumerate(selected_ids):
            for s in series_list:
                if s["id"] == sid:
                    text += f"{get_number_emoji(idx + 1)} {s['title']}\n"
                    break
        text += "\n"
        
    buttons = []
    
    for s in series_list:
        sid = s["id"]
        is_selected = sid in selected_ids
        
        display_title = s["title"]
        if is_selected:
            idx = selected_ids.index(sid)
            checkbox_text = get_number_emoji(idx + 1)
        else:
            checkbox_text = "⬜"
            
        row = [
            InlineKeyboardButton(f"🎬 {display_title}", callback_data="noop"),
            InlineKeyboardButton(checkbox_text, callback_data=f"reorder_toggle_{journey_id}_{sid}")
        ]
        buttons.append(row)
        
    if len(selected_ids) >= 2:
        buttons.append([
            InlineKeyboardButton(f"✅ Confirm Reorder ({len(selected_ids)} selected)", callback_data=f"reorder_confirm_{journey_id}")
        ])
        
    buttons.append([InlineKeyboardButton("🔙 Back", callback_data=f"j_series_management_menu_{journey_id}")])
    
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_series_reorder_menu: {e}")

async def show_manage_files(client: Client, chat_id: int, message_id: int):
    markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📤 Store New File", callback_data="add_file"),
            InlineKeyboardButton("🗺️ Journey & Series Library", callback_data="manage_series")
        ],
        [
            InlineKeyboardButton("🔙 Back", callback_data="main_panel")
        ]
    ])
    try:
        await client.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text="📂 **File and Series Management**\n\nHere you can add new media files, view stored files, and create/manage video/episodes series.",
            reply_markup=markup
        )
    except Exception as e:
        print(f"Error rendering manage_files: {e}")

async def show_filesec_actions(client: Client, chat_id: int, message_id: int, series_id: int, section_id: int, sec: dict, total_files: int, library_skip: int = 0):
    parent_id = sec["parent_id"]
    text = f"📥 **{format_sec_name_inline(sec['name'])}**\n\n📂 Contains **{total_files} file(s)**\n\nChoose an action:"
    markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("➕ Add More Files", callback_data=f"filesec_add_{series_id}_{section_id}_{library_skip}"),
            InlineKeyboardButton("🔄 Replace All Files", callback_data=f"filesec_replace_{series_id}_{section_id}_{library_skip}")
        ],
        [
            InlineKeyboardButton("✏️ Rename Button", callback_data=f"rename_sec_{series_id}_{section_id}_{library_skip}"),
            InlineKeyboardButton("🗑 Delete Button", callback_data=f"tree_del_sec_{series_id}_{section_id}_{library_skip}")
        ],
        [
            InlineKeyboardButton("🔙 Back", callback_data=f"browse_sec_{series_id}_{parent_id or 0}_{library_skip}")
        ]
    ])
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
    except Exception as e:
        print(f"Error rendering filesec_actions: {e}")
        try:
            await client.delete_messages(chat_id=chat_id, message_ids=[message_id])
        except Exception as del_err:
            print(f"Error deleting message in show_filesec_actions: {del_err}")
        try:
            await client.send_message(chat_id=chat_id, text=text, reply_markup=markup)
        except Exception as send_err:
            print(f"Error sending message in show_filesec_actions: {send_err}")

async def show_move_folder_menu(client: Client, chat_id: int, message_id: int, series_id: int, section_id: int, skip: int = 0, library_skip: int = 0):
    series = await database.get_series(series_id)
    folder_to_move = await database.get_section(section_id)
    if not series or not folder_to_move:
        try:
            await client.edit_message_text(chat_id=chat_id, message_id=message_id, text="❌ Folder or Series not found.")
        except Exception:
            pass
        return

    # Fetch all folders in this series
    all_folders = await database.list_all_folders(series_id)
    
    # Exclude itself and any descendants to prevent loops
    descendants = set()
    
    def add_descendants(parent_id):
        for f in all_folders:
            if f["parent_id"] == parent_id:
                if f["id"] not in descendants:
                    descendants.add(f["id"])
                    add_descendants(f["id"])
                    
    descendants.add(section_id)
    add_descendants(section_id)
    
    # Filter valid target folders
    valid_folders = [f for f in all_folders if f["id"] not in descendants]
    
    text = (
        f"📂 **Move Folder: {format_sec_name_inline(folder_to_move['name'])}**\n\n"
        f"Choose a new parent folder for **{format_sec_name_inline(folder_to_move['name'])}** from the list below.\n"
        "Select **Root (Top-Level)** to move it to the series root."
    )
    
    buttons = []
    
    # Always allow moving to Root (Top-Level) if currently not at root
    if folder_to_move["parent_id"] is not None:
        buttons.append([
            InlineKeyboardButton("📁 Root (Top-Level)", callback_data=f"move_folder_execute_{series_id}_{section_id}_root_{library_skip}")
        ])
        
    # Page valid folders
    limit = 5
    page_folders = valid_folders[skip:skip+limit]
    
    for f in page_folders:
        prefix = "👉 " if f["id"] == folder_to_move["parent_id"] else "📁 "
        buttons.append([
            InlineKeyboardButton(f"{prefix}{format_sec_name_btn(f['name'])}", callback_data=f"move_folder_execute_{series_id}_{section_id}_{f['id']}_{library_skip}")
        ])
        
    # Pagination
    pag_row = []
    if skip > 0:
        pag_row.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"move_folder_select_{series_id}_{section_id}_{library_skip}_{max(0, skip - limit)}"))
    if skip + limit < len(valid_folders):
        pag_row.append(InlineKeyboardButton("Next ➡️", callback_data=f"move_folder_select_{series_id}_{section_id}_{library_skip}_{skip + limit}"))
    if pag_row:
        buttons.append(pag_row)
        
    buttons.append([
        InlineKeyboardButton("🔙 Cancel / Back", callback_data=f"manage_folder_opt_{series_id}_{section_id}_{library_skip}")
    ])
    
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering show_move_folder_menu: {e}")


async def show_edit_library_message_menu(client: Client, chat_id: int, message_id: int):
    """Show the menu allowing choice between editing global welcome message or journey descriptions."""
    journeys = await database.list_journeys()
    settings = await database.get_settings()
    library_msg = settings.get("series_library_custom_msg")
    library_msg_status = f"`{library_msg[:60]}...`" if library_msg else "_Default (None)_ ⚠️"
    
    text = (
        "💬 **Library Message & Descriptions Manager**\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📝 **Global Welcome Message:**\n{library_msg_status}\n\n"
        "Choose what you want to edit below. Selecting a journey/category allows you to edit its description directly, which will show under its heading in Clone Bots:\n\n"
    )
    
    buttons = [
        [
            InlineKeyboardButton("💬 Edit Global Welcome Message", callback_data="edit_global_library_welcome_msg")
        ]
    ]
    
    for j in journeys:
        desc_preview = f" ({j.get('description', '')[:25]}...)" if j.get('description') else " (No Description)"
        buttons.append([
            InlineKeyboardButton(f"🗺️ {j['name']}{desc_preview}", callback_data=f"edit_journey_desc_lib_{j['id']}")
        ])
        
    buttons.append([
        InlineKeyboardButton("🔙 Back", callback_data="manage_series")
    ])
    
    try:
        await client.edit_message_text(
            chat_id=chat_id, message_id=message_id,
            text=text, reply_markup=InlineKeyboardMarkup(buttons)
        )
    except Exception as e:
        print(f"Error rendering show_edit_library_message_menu: {e}")


