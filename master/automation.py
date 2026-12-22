import re
import uuid
import asyncio
from pyrogram import Client, filters
from pyrogram.errors import FloodWait
from pyrogram.types import Message
from datetime import datetime
import config
import database
from db.models import SessionLocal, FileRecord, SeriesSection
from .ai_parser import parse_file_metadata
from .helpers import log_admin_action, get_readable_size
from .fillings import format_fillings, to_small_text, resolve_series_release_date, resolve_admin_filling_data
from .notifications import (
    record_series_file_update,
    record_series_text_context,
    flush_series_update_batch,
    flush_updates_for_channel,
)

def _check_file_duplicate_sync(series_id: int, file_name: str, file_size: int) -> bool:
    with SessionLocal() as session:
        from db.models import Series
        s = session.query(Series).filter(Series.id == series_id).first()
        if not s or not s.journey_id:
            record = session.query(FileRecord).filter(
                FileRecord.series_id == series_id,
                FileRecord.file_name == file_name,
                FileRecord.file_size == file_size
            ).first()
            return record is not None
            
        # Get all series belonging to the same journey
        journey_series_ids = [item.id for item in session.query(Series).filter(Series.journey_id == s.journey_id).all()]
        
        record = session.query(FileRecord).filter(
            FileRecord.series_id.in_(journey_series_ids),
            FileRecord.file_name == file_name,
            FileRecord.file_size == file_size
        ).first()
        return record is not None

async def check_file_duplicate(series_id: int, file_name: str, file_size: int) -> bool:
    return await asyncio.to_thread(_check_file_duplicate_sync, series_id, file_name, file_size)

async def find_or_create_series_by_name(title: str) -> int:
    series_list = await database.list_series()
    for s in series_list:
        if s["title"].lower().strip() == title.lower().strip():
            return s["id"]
    return await database.create_series(title, "")

def _detect_series_layout_sync(series_id: int, season_folder_id: int = None) -> str:
    with SessionLocal() as session:
        sections = session.query(SeriesSection).filter(
            SeriesSection.series_id == series_id,
            SeriesSection.parent_id == season_folder_id
        ).all()
        
    folders = [s for s in sections if s.sec_type == "folder"]
    if not folders:
        return "quality_first"
        
    for f in folders:
        name_lower = f.name.lower()
        if any(q in name_lower for q in ["480p", "720p", "1080p", "2160p", "4k"]):
            return "quality_first"
            
    for f in folders:
        name_lower = f.name.lower()
        if "ep" in name_lower or "episode" in name_lower or any(c.isdigit() for c in name_lower):
            return "episode_first"
            
    return "quality_first"

async def detect_series_layout(series_id: int, season_folder_id: int = None) -> str:
    return await asyncio.to_thread(_detect_series_layout_sync, series_id, season_folder_id)

def _guess_combined_name_style_sync(series_id: int) -> str:
    with SessionLocal() as session:
        sections = session.query(SeriesSection).filter(
            SeriesSection.series_id == series_id,
            SeriesSection.sec_type == "files"
        ).all()
    for sec in sections:
        name = sec.name
        if "—" in name:
            return "dash"
        if " - " in name:
            return "hyphen_sep"
        if "[" in name and "]" in name:
            return "brackets"
    return "brackets"

async def guess_combined_name_style(series_id: int) -> str:
    return await asyncio.to_thread(_guess_combined_name_style_sync, series_id)

def normalize_name(name: str) -> str:
    return "".join(c for c in name.lower() if c.isalnum())

def parse_season_num(name: str) -> int:
    m = re.search(r'(?:season|s)\s*(\d+)', name.lower())
    if m:
        return int(m.group(1))
    return None

def matches_quality(folder_name: str, quality: str) -> bool:
    q_norm = normalize_name(quality)
    fn_norm = normalize_name(folder_name)
    return q_norm in fn_norm

def matches_episode_range(section_name: str, start: int, end: int) -> bool:
    digits = [int(d) for d in re.findall(r'\d+', section_name)]
    if len(digits) >= 2:
        for i in range(len(digits) - 1):
            if digits[i] == start and digits[i+1] == end:
                return True
    return False

def find_matching_range_section(sections: list, ep_num: int) -> int:
    for sec in sections:
        if sec["sec_type"] == "files":
            m = re.search(r'(?:ep|episode)?\s*\(?\s*(\d+)\s*[-–]\s*(\d+)\s*\)?', sec["name"], re.IGNORECASE)
            if m:
                start, end = int(m.group(1)), int(m.group(2))
                if start <= ep_num <= end:
                    return sec["id"]
            digits = [int(d) for d in re.findall(r'\d+', sec["name"])]
            if len(digits) >= 2:
                start = digits[0]
                end = digits[1]
                if start <= ep_num <= end:
                    return sec["id"]
    return None

def guess_episode_button_style(existing_sections: list) -> str:
    for sec in existing_sections:
        if sec["sec_type"] == "files":
            name = sec["name"]
            if re.search(r'ep\s*\(\d+\s*-\s*\d+\)', name, re.IGNORECASE):
                return "brackets_spaces"
            if re.search(r'ep\s*\(\d+\s*–\s*\d+\)', name, re.IGNORECASE):
                return "brackets_spaces_dash"
            if re.search(r'ep\s*\d+\s*-\s*\d+', name, re.IGNORECASE):
                return "spaces"
            if re.search(r'ep\s*\d+\s*–\s*\d+', name, re.IGNORECASE):
                return "spaces_dash"
    return "brackets_spaces"

async def _build_button_fill_data(series_id: int, start: int = 1, end: int = 1, season_num: int = 1, quality: str = "720p"):
    series_ref = await database.get_series(series_id)
    journey = None
    if series_ref and series_ref.get("journey_id"):
        journey = await database.get_journey(series_ref["journey_id"])
    settings = await database.get_settings()
    date_info = resolve_series_release_date(series_ref)
    admin_info = resolve_admin_filling_data(settings)
    fill_data = {
        "series_name": series_ref["title"] if series_ref else "",
        "journey_name": journey["name"] if journey else "",
        "start": f"{start:02d}",
        "end": f"{end:02d}",
        "episodes": f"{start:02d} - {end:02d}" if start != end else f"{start:02d}",
        "season": f"{season_num:02d}",
        "date": date_info["date"],
        "date_short": date_info["date_short"],
        "date_small": date_info["date_small"],
        "day": date_info["day"],
        "day_short": date_info["day_short"],
        "delay": date_info["delay"],
        "delay_short": date_info["delay_short"],
        "delay_days": date_info["delay_days_str"],
        "quality": quality,
        "admin_name": admin_info["admin_name"],
        "admin_username": admin_info["admin_username"],
        "admin_link": admin_info["admin_link"],
        "admin_button_name": admin_info["admin_button_name"],
    }
    return journey, fill_data


async def format_episode_button_name(series_id: int, start: int, end: int, season_num: int, quality: str, is_scan: bool = False) -> str:
    """Format an episode range button name using the Journey's scan or episode button template."""
    journey, fill_data = await _build_button_fill_data(series_id, start, end, season_num, quality)
    if is_scan and journey and journey.get("scan_button_name_template"):
        btn_tmpl = journey["scan_button_name_template"]
    else:
        btn_tmpl = (journey and journey.get("button_name_template")) or "📥 Ep ({start} - {end}) {date_small}"
    return format_fillings(btn_tmpl, fill_data)


async def format_season_button_name(series_id: int, season_num: int) -> str:
    """Format a season folder button name using the Journey's season_button_template."""
    journey, fill_data = await _build_button_fill_data(series_id, season_num=season_num)
    tmpl = (journey and journey.get("season_button_template")) or "Season {season}"
    return format_fillings(tmpl, fill_data)


async def format_quality_button_name(series_id: int, quality: str, season_num: int = 1) -> str:
    """Format a quality folder button name using the Journey's quality_button_template."""
    journey, fill_data = await _build_button_fill_data(series_id, season_num=season_num, quality=quality)
    tmpl = (journey and journey.get("quality_button_template")) or "{quality} 🔰"
    return format_fillings(tmpl, fill_data)


section_lock = asyncio.Lock()

async def get_or_create_section_for_file(series_id: int, metadata: dict) -> int:
    async with section_lock:
        return await _get_or_create_section_for_file(series_id, metadata)

async def _get_or_create_section_for_file(series_id: int, metadata: dict) -> int:
    season_num = metadata.get("season_number") or 1
    ep_num = metadata.get("episode_number")
    ep_range = metadata.get("episode_range")
    
    # Standardize quality representation
    quality = metadata.get("resolution") or metadata.get("quality") or "720p"
    
    # 1. Season folder resolution (Level 1)
    season_folder_id = None
    level_1_sections = await database.list_sections(series_id, parent_id=None)
    
    # Look for Season folder
    for sec in level_1_sections:
        if sec["sec_type"] == "folder" and parse_season_num(sec["name"]) == season_num:
            season_folder_id = sec["id"]
            break
            
    if season_folder_id is None:
        has_seasons = False
        for sec in level_1_sections:
            if sec["sec_type"] == "folder" and parse_season_num(sec["name"]) is not None:
                has_seasons = True
                break
                
        if has_seasons or not level_1_sections:
            # Create Season folder using Journey template
            season_name = await format_season_button_name(series_id, season_num)
            season_folder_id = await database.create_section(
                name=season_name,
                series_id=series_id,
                parent_id=None,
                sec_type="folder"
            )
            
    # Calculate Episode Range digits
    start = 1
    end = 4
    if ep_range:
        m = re.findall(r'\d+', ep_range)
        if len(m) >= 2:
            start = int(m[0])
            end = int(m[1])
    elif ep_num is not None:
        start = ((ep_num - 1) // 4) * 4 + 1
        end = start + 3
        
    # 2. Detect series layout
    layout = await detect_series_layout(series_id, season_folder_id)
    
    # List sub-sections under season_folder_id (or root if None)
    parent_id = season_folder_id
    sub_sections = await database.list_sections(series_id, parent_id=parent_id)
    
    if layout == "quality_first":
        # Under Season ➔ Find/Create Quality Folder (e.g. 480p)
        quality_folder_id = None
        for sec in sub_sections:
            if sec["sec_type"] == "folder" and matches_quality(sec["name"], quality):
                quality_folder_id = sec["id"]
                break
                
        if quality_folder_id is None:
            # Create Quality folder using Journey template
            quality_folder_name = await format_quality_button_name(series_id, quality, season_num)
            quality_folder_id = await database.create_section(
                name=quality_folder_name,
                series_id=series_id,
                parent_id=parent_id,
                sec_type="folder"
            )
            
        # Inside Quality Folder ➔ Find/Create Episode Range Files Section (e.g. EP (05 - 08))
        range_sections = await database.list_sections(series_id, parent_id=quality_folder_id)
        
        # A. Check if the episode falls into any existing files sections first
        if ep_num is not None:
            matched_id = find_matching_range_section(range_sections, ep_num)
            if matched_id:
                return matched_id
                
        # B. Check for exact range matching
        for sec in range_sections:
            if sec["sec_type"] == "files" and matches_episode_range(sec["name"], start, end):
                return sec["id"]
                
        # Use Journey scan/button template if configured, or default with superscript date
        name = await format_episode_button_name(series_id, start, end, season_num, quality, is_scan=bool(metadata.get("is_scan")))
            
        return await database.create_section(
            name=name,
            series_id=series_id,
            parent_id=quality_folder_id,
            sec_type="files"
        )
        
    elif layout == "episode_first":
        ep_folder_id = None
        for sec in sub_sections:
            if sec["sec_type"] == "folder" and matches_episode_range(sec["name"], start, end):
                ep_folder_id = sec["id"]
                break
                
        if ep_folder_id is None:
            style = guess_episode_button_style(sub_sections)
            if style == "brackets_spaces":
                name = f"🎬 EP ({start:02d} - {end:02d})"
            elif style == "brackets_spaces_dash":
                name = f"🎬 EP ({start:02d} – {end:02d})"
            elif style == "spaces":
                name = f"🎬 EP {start:02d} - {end:02d}"
            else:
                name = f"🎬 EP {start:02d} – {end:02d}"
                
            ep_folder_id = await database.create_section(
                name=name,
                series_id=series_id,
                parent_id=parent_id,
                sec_type="folder"
            )
            
        quality_sections = await database.list_sections(series_id, parent_id=ep_folder_id)
        quality_norm = normalize_name(quality)
        for sec in quality_sections:
            if sec["sec_type"] == "files" and normalize_name(sec["name"]) == quality_norm:
                return sec["id"]
                
        return await database.create_section(
            name=quality,
            series_id=series_id,
            parent_id=ep_folder_id,
            sec_type="files"
        )
        
    else:
        # Combined structure
        quality_norm = normalize_name(quality)
        range_norm = f"{start:02d}{end:02d}"
        for sec in sub_sections:
            if sec["sec_type"] == "files":
                sec_norm = normalize_name(sec["name"])
                if range_norm in sec_norm and quality_norm in sec_norm:
                    return sec["id"]
                    
        style = await guess_combined_name_style(series_id)
        if style == "dash":
            name = f"🎬 EP ({start:02d} - {end:02d}) — {quality}"
        elif style == "hyphen_sep":
            name = f"🎬 EP ({start:02d} - {end:02d}) - {quality}"
        else:
            name = f"🎬 EP ({start:02d} - {end:02d}) [{quality}]"
            
        return await database.create_section(
            name=name,
            series_id=series_id,
            parent_id=parent_id,
            sec_type="files"
        )

async def handle_text_message_automation(client: Client, message: Message):
    async with section_lock:
        return await _handle_text_message_automation(client, message)

async def _handle_text_message_automation(client: Client, message: Message):
    if not message.text:
        return
        
    text = message.text.strip()
    
    # 1. Identify the target Series based on the channel ID/username config
    chat_id_str = str(message.chat.id)
    chat_username = f"@{message.chat.username}" if message.chat.username else None
    
    series_obj = await database.get_series_by_channel(chat_id_str)
    if not series_obj and chat_username:
        series_obj = await database.get_series_by_channel(chat_username)
        
    if not series_obj:
        return
    if not series_obj.get("auto_detect_enabled", True):
        return
        
    series_id = series_obj["id"]
    series_name = series_obj["title"]
    
    # 2. Parse details from text message
    season_num = 1
    m_season = re.search(r'(?:season|s)\s*(\d+)', text, re.IGNORECASE)
    if m_season:
        season_num = int(m_season.group(1))
        
    start = None
    end = None
    m_range = re.search(r'ep\s*\(\s*(\d+)\s*[-–]\s*(\d+)\s*\)', text, re.IGNORECASE)
    if not m_range:
        m_range = re.search(r'ep\s*(\d+)\s*[-–]\s*(\d+)', text, re.IGNORECASE)
        
    if m_range:
        start = int(m_range.group(1))
        end = int(m_range.group(2))
    else:
        m_single = re.search(r'ep\s*(\d+)', text, re.IGNORECASE)
        if m_single:
            start = int(m_single.group(1))
            end = start
            
    if start is None:
        return
        
    quality = "720p"
    for q in ["480p", "720p", "1080p", "2160p", "4k"]:
        if q in text.lower():
            quality = q
            break
            
    print(f"Text configuration matched: Series: {series_name}, Season: {season_num}, Range: EP ({start}-{end}), Quality: {quality}")
    record_series_text_context(series_id, start, end, season_num=season_num, source_chat_id=message.chat.id)
    ACTIVE_TEXT_CONTEXT.setdefault(series_id, []).append((season_num, quality, start, end))
    
    # 3. Create Season, Quality, and Episode buttons/folders in DB
    
    # Season Folder
    season_folder_id = None
    level_1_sections = await database.list_sections(series_id, parent_id=None)
    for sec in level_1_sections:
        if sec["sec_type"] == "folder" and parse_season_num(sec["name"]) == season_num:
            season_folder_id = sec["id"]
            break
            
    if season_folder_id is None:
        season_name = await format_season_button_name(series_id, season_num)
        season_folder_id = await database.create_section(
            name=season_name,
            series_id=series_id,
            parent_id=None,
            sec_type="folder"
        )
        
    # Quality Folder
    parent_id = season_folder_id
    sub_sections = await database.list_sections(series_id, parent_id=parent_id)
    
    quality_folder_id = None
    for sec in sub_sections:
        if sec["sec_type"] == "folder" and matches_quality(sec["name"], quality):
            quality_folder_id = sec["id"]
            break
            
    if quality_folder_id is None:
        quality_folder_name = await format_quality_button_name(series_id, quality, season_num)
        quality_folder_id = await database.create_section(
            name=quality_folder_name,
            series_id=series_id,
            parent_id=parent_id,
            sec_type="folder"
        )
        
    # Episode Range Button (files section) inside Quality Folder
    range_sections = await database.list_sections(series_id, parent_id=quality_folder_id)
    range_exists = False
    for sec in range_sections:
        if sec["sec_type"] == "files" and matches_episode_range(sec["name"], start, end):
            range_exists = True
            break
            
    if not range_exists:
        name = await format_episode_button_name(series_id, start, end, season_num, quality)
            
        await database.create_section(
            name=name,
            series_id=series_id,
            parent_id=quality_folder_id,
            sec_type="files"
        )
        
        await log_admin_action(
            f"🤖 **Auto-Created Episode Button**\n"
            f"🎬 **Series:** {series_name}\n"
            f"📁 **Quality Folder:** {quality}\n"
            f"🗳 **Button:** `{name}`"
        )
        print(f"Created button: '{name}' in folder '{quality}' for series '{series_name}'")

IMPORT_QUEUES = {}
QUEUE_LOCKS = {}
INFLIGHT_FILE_HANDLERS = {}  # chat_id -> set[asyncio.Task]
ACTIVE_TEXT_CONTEXT = {}     # series_id -> list[(season_num, quality, start, end)]

async def handle_new_file_automation(client: Client, message: Message):
    media = message.document or message.video or message.audio
    if not media:
        return
        
    chat_id_str = str(message.chat.id)
    chat_username = f"@{message.chat.username}" if message.chat.username else None
    
    series_obj = await database.get_series_by_channel(chat_id_str)
    if not series_obj and chat_username:
        series_obj = await database.get_series_by_channel(chat_username)
        
    series_id = None
    series_name = None
    
    if series_obj:
        if not series_obj.get("auto_detect_enabled", True):
            return
        series_id = series_obj["id"]
        series_name = series_obj["title"]
    else:
        is_global_source = False
        if config.WEEKELY_SOURCE_CHANNELS:  # Check both spelling variations if any
            source_list = config.WEEKELY_SOURCE_CHANNELS
        else:
            source_list = getattr(config, "WEEKLY_SOURCE_CHANNELS", [])
            
        if source_list:
            for item in source_list:
                if str(item) == chat_id_str or (chat_username and str(item).lower() == chat_username.lower()):
                    is_global_source = True
                    break
        
        if is_global_source:
            file_name = getattr(media, "file_name", "Media File")
            caption = message.caption or ""
            metadata = await parse_file_metadata(file_name, caption)
            if metadata and metadata.get("series_name"):
                series_name = metadata["series_name"]
                series_id = await find_or_create_series_by_name(series_name)
                
    if not series_id:
        return
        
    if series_id not in IMPORT_QUEUES:
        IMPORT_QUEUES[series_id] = []
    IMPORT_QUEUES[series_id].append((client, message, series_id, series_name))
    
    existing_task = QUEUE_LOCKS.get(series_id)
    if not existing_task or existing_task.done():
        QUEUE_LOCKS[series_id] = asyncio.create_task(process_import_queue(series_id))

async def process_import_queue(series_id: int):
    try:
        await asyncio.sleep(1.5)

        while IMPORT_QUEUES.get(series_id):
            pending_items = sorted(IMPORT_QUEUES[series_id], key=lambda x: x[1].id)
            IMPORT_QUEUES[series_id] = []

            # Pre-parse metadata so files without a text header or explicit episode_range
            # group dynamically by (season, quality) using actual min..max episodes (not hardcoded 4).
            parsed_entries = []
            batch_ep_bounds = {}  # (season_num, quality_lower) -> [min_ep, max_ep]
            ctx_list = ACTIVE_TEXT_CONTEXT.get(series_id) or []

            for client, message, s_id, s_name in pending_items:
                media = message.document or message.video or message.audio
                if not media:
                    parsed_entries.append((client, message, s_id, s_name, None))
                    continue
                file_name = getattr(media, "file_name", "Media File")
                caption = message.caption or ""
                meta = await parse_file_metadata(file_name, caption) or {}

                ep_num = meta.get("episode_number")
                season_num = meta.get("season_number") or 1
                if ctx_list:
                    for c_season, c_quality, c_start, c_end in reversed(ctx_list):
                        if c_season == season_num and (ep_num is None or c_start <= ep_num <= c_end):
                            if not meta.get("resolution") and not meta.get("quality") and c_quality:
                                meta["resolution"] = c_quality
                            if not meta.get("episode_range"):
                                meta["episode_range"] = f"{c_start:02d}-{c_end:02d}"
                            break

                if not meta.get("episode_range") and ep_num is not None:
                    q_key = (meta.get("resolution") or meta.get("quality") or "720p").lower()
                    b_key = (season_num, q_key)
                    if b_key not in batch_ep_bounds:
                        batch_ep_bounds[b_key] = [ep_num, ep_num]
                    else:
                        batch_ep_bounds[b_key][0] = min(batch_ep_bounds[b_key][0], ep_num)
                        batch_ep_bounds[b_key][1] = max(batch_ep_bounds[b_key][1], ep_num)

                parsed_entries.append((client, message, s_id, s_name, meta))

            for client, message, s_id, s_name, meta in parsed_entries:
                if meta and not meta.get("episode_range") and meta.get("episode_number") is not None:
                    season_num = meta.get("season_number") or 1
                    q_key = (meta.get("resolution") or meta.get("quality") or "720p").lower()
                    bounds = batch_ep_bounds.get((season_num, q_key))
                    if bounds:
                        meta["episode_range"] = f"{bounds[0]:02d}-{bounds[1]:02d}"
                try:
                    await _import_single_file_sequentially(client, message, s_id, s_name, precomputed_metadata=meta)
                except Exception as e:
                    print(f"Error importing file sequentially: {e}")

            await asyncio.sleep(0.1)
    finally:
        QUEUE_LOCKS.pop(series_id, None)
        if IMPORT_QUEUES.get(series_id) and series_id not in QUEUE_LOCKS:
            QUEUE_LOCKS[series_id] = asyncio.create_task(process_import_queue(series_id))

async def _import_single_file_sequentially(client: Client, message: Message, series_id: int, series_name: str, precomputed_metadata: dict = None):
    media = message.document or message.video or message.audio
    if not media:
        return
        
    file_name = getattr(media, "file_name", "Media File")
    file_size = getattr(media, "file_size", 0)
    mime_type = getattr(media, "mime_type", "unknown")
    caption = message.caption or ""
    
    if precomputed_metadata is not None:
        metadata = precomputed_metadata
    else:
        metadata = await parse_file_metadata(file_name, caption)
        if not metadata:
            metadata = {}

        # Apply active text-header context (quality / episode range) if file metadata omitted it
        ctx_list = ACTIVE_TEXT_CONTEXT.get(series_id) or []
        if ctx_list:
            ep_num_ctx = metadata.get("episode_number")
            season_ctx = metadata.get("season_number") or 1
            for c_season, c_quality, c_start, c_end in reversed(ctx_list):
                if c_season == season_ctx and (ep_num_ctx is None or c_start <= ep_num_ctx <= c_end):
                    if not metadata.get("resolution") and not metadata.get("quality") and c_quality:
                        metadata["resolution"] = c_quality
                    if not metadata.get("episode_range"):
                        metadata["episode_range"] = f"{c_start:02d}-{c_end:02d}"
                    break
        
    is_duplicate = await check_file_duplicate(series_id, file_name, file_size)
    if is_duplicate:
        print(f"Duplicate file found: {file_name} in series {series_name}. Skipping store.")
        return
        
    section_id = await get_or_create_section_for_file(series_id, metadata)
    
    settings = await database.get_settings()
    db_channel = settings.get("db_channel_id")
    
    series_ref = await database.get_series(series_id)
    if series_ref and series_ref.get("journey_id"):
        journey = await database.get_journey(series_ref["journey_id"])
        if journey and journey.get("db_channel_id"):
            db_channel = journey["db_channel_id"]
            
    if not db_channel:
        print("Error in Automation: Storage DB Channel is not configured.")
        return
        
    dest_chat = int(db_channel) if db_channel.startswith("-100") or db_channel.isdigit() else db_channel
    copied_msg = None
    while True:
        try:
            copied_msg = await client.copy_message(
                chat_id=dest_chat,
                from_chat_id=message.chat.id,
                message_id=message.id
            )
            break
        except FloodWait as e:
            print(f"Telegram FloodWait in automated import: sleeping for {e.value + 1}s...")
            await asyncio.sleep(e.value + 1)
        except Exception as e:
            print(f"Failed to copy file message {message.id} from {message.chat.id}: {e}")
            return

    if not copied_msg:
        return
        
    file_code = str(uuid.uuid4())[:8]
    episode_num = metadata.get("episode_number")
    
    await database.add_file(
        file_code=file_code,
        message_id=copied_msg.id,
        file_name=file_name,
        file_size=file_size,
        mime_type=mime_type,
        caption=caption,
        series_id=series_id,
        episode_number=episode_num,
        section_id=section_id
    )
    
    primary = settings.get("primary_clone_username")
    link_str = f"https://t.me/{primary}?start=file_{file_code}" if primary else f"file_{file_code}"
    
    # Record file into sticker-gated pending update batch
    await record_series_file_update(client, series_id, metadata, source_chat_id=message.chat.id)
    
    await log_admin_action(
        f"🤖 **AI Auto-Stored File**\n"
        f"━━━━━━━━━━━━━━━━━━━\n"
        f"🎬 **Series:** {series_name}\n"
        f"📂 **File:** `{file_name}`\n"
        f"📦 **Size:** {get_readable_size(file_size)}\n"
        f"🎚 **Target Section ID:** `{section_id}`\n"
        f"🔗 **Link:** {link_str}"
    )
    print(f"Successfully auto-stored: {file_name} in Section {section_id}")

async def handle_sticker_automation(client: Client, message: Message):
    """When any sticker is posted in a tracked source channel, finalize and send the consolidated series update prompt."""
    if not message.sticker:
        return

    # Wait for any in-flight file handlers in this channel to finish queuing their messages
    while True:
        inflight = [
            t for t in list(INFLIGHT_FILE_HANDLERS.get(message.chat.id, ()))
            if t and not t.done() and t is not asyncio.current_task()
        ]
        if not inflight:
            break
        await asyncio.gather(*inflight, return_exceptions=True)

    chat_id_str = str(message.chat.id)
    chat_username = f"@{message.chat.username}" if message.chat.username else None

    series_obj = await database.get_series_by_channel(chat_id_str)
    if not series_obj and chat_username:
        series_obj = await database.get_series_by_channel(chat_username)

    if series_obj:
        if not series_obj.get("auto_detect_enabled", True):
            return
        series_id = series_obj["id"]
        # Wait for all in-flight file import queue iterations for this series to finish
        while True:
            queue_task = QUEUE_LOCKS.get(series_id)
            if not queue_task or queue_task.done():
                break
            try:
                await queue_task
            except Exception:
                break
        await flush_series_update_batch(series_id)
        await flush_updates_for_channel(message.chat.id)
        ACTIVE_TEXT_CONTEXT.pop(series_id, None)
    else:
        # Global weekly source channel: wait for all active import queues, then flush batches for this chat
        while True:
            active_tasks = [t for t in list(QUEUE_LOCKS.values()) if t and not t.done()]
            if not active_tasks:
                break
            await asyncio.gather(*active_tasks, return_exceptions=True)
        await flush_updates_for_channel(message.chat.id)
        ACTIVE_TEXT_CONTEXT.clear()


def register_automation_handlers(app: Client):
    # Register the automation handler to listen to all channels
    print("Registering Weekly Web Series Automation on channel posts...")
    
    @app.on_message(filters.channel)
    async def channel_post_listener(client: Client, message: Message):
        try:
            media = message.document or message.video or message.audio
            if media:
                task = asyncio.current_task()
                chat_id = message.chat.id
                if task is not None:
                    INFLIGHT_FILE_HANDLERS.setdefault(chat_id, set()).add(task)
                try:
                    await handle_new_file_automation(client, message)
                finally:
                    if task is not None and chat_id in INFLIGHT_FILE_HANDLERS:
                        INFLIGHT_FILE_HANDLERS[chat_id].discard(task)
                        if not INFLIGHT_FILE_HANDLERS[chat_id]:
                            INFLIGHT_FILE_HANDLERS.pop(chat_id, None)
            elif message.sticker:
                await handle_sticker_automation(client, message)
            elif message.text:
                await handle_text_message_automation(client, message)
        except Exception as e:
            print(f"Error in Weekly Web Series Automation: {e}")
