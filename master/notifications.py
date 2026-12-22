import re
import uuid
import asyncio
from datetime import datetime
from pyrogram import Client
from pyrogram.errors import FloodWait
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup
import database
from config import OWNER_ID
from .fillings import format_fillings, to_small_text, apply_message_style, resolve_series_release_date, resolve_admin_filling_data

# Pending batches awaiting end-of-series sticker:
# series_id -> {
#   "client": Client,
#   "series_id": int,
#   "source_chat_id": int | None,
#   "qualities": set[str],
#   "episode_numbers": set[int],
#   "episode_ranges": list[tuple[int, int]],
#   "season_numbers": set[int],
#   "file_count": int,
# }
PENDING_UPDATE_BATCHES = {}
# Pending admin approvals: alert_id -> {"chat_id", "msg_text", "series_name", "journey_name", "quality", "update_channel"}
PENDING_APPROVAL_ALERTS = {}


def _quality_sort_key(q: str):
    m = re.search(r"(\d+)", str(q))
    return (0, int(m.group(1))) if m else (1, str(q))


def _resolve_batch_episode_bounds(batch: dict):
    """Compute exact min/max episode bounds dynamically from uploaded files or text context."""
    ep_nums = batch.get("episode_numbers") or set()
    ep_ranges = batch.get("episode_ranges") or []

    if ep_nums:
        return min(ep_nums), max(ep_nums)
    if ep_ranges:
        starts = [r[0] for r in ep_ranges]
        ends = [r[1] for r in ep_ranges]
        return min(starts), max(ends)
    return None, None


def _get_or_init_batch(series_id: int, client: Client = None, source_chat_id: int = None, is_scan: bool = False) -> dict:
    batch = PENDING_UPDATE_BATCHES.get(series_id)
    if not batch:
        batch = {
            "client": client,
            "series_id": series_id,
            "source_chat_id": source_chat_id,
            "qualities": set(),
            "episode_numbers": set(),
            "episode_ranges": [],
            "season_numbers": set(),
            "file_count": 0,
            "is_scan": is_scan,
        }
        PENDING_UPDATE_BATCHES[series_id] = batch
    else:
        if client is not None:
            batch["client"] = client
        if source_chat_id is not None:
            batch["source_chat_id"] = source_chat_id
        if is_scan:
            batch["is_scan"] = True
    return batch


def record_series_text_context(series_id: int, start: int, end: int, season_num: int = None, source_chat_id: int = None):
    """Record episode range context from a channel text header without triggering a notification."""
    if start is None or end is None:
        return
    batch = _get_or_init_batch(series_id, source_chat_id=source_chat_id)
    batch["episode_ranges"].append((int(start), int(end)))
    if season_num is not None:
        batch["season_numbers"].add(int(season_num))


async def record_series_file_update(client: Client, series_id: int, metadata: dict = None, source_chat_id: int = None, is_scan: bool = False):
    """
    Record an uploaded file's metadata (quality, episode, season) into the pending batch for this series.
    Does NOT send any notification until a completion sticker is received in the source channel (or flushed by scan).
    """
    try:
        series = await database.get_series(series_id)
        if not series or not series.get("journey_id"):
            return

        journey = await database.get_journey(series["journey_id"])
        if not journey or not journey.get("update_channel_id"):
            return
        if not journey.get("update_channel_enabled", True):
            return

        meta = metadata or {}
        batch = _get_or_init_batch(series_id, client=client, source_chat_id=source_chat_id, is_scan=is_scan)
        batch["file_count"] += 1

        quality = meta.get("resolution") or meta.get("quality") or "720p"
        if quality:
            batch["qualities"].add(str(quality).lower() if str(quality).lower().endswith("p") else str(quality))

        season_num = meta.get("season_number")
        if season_num is not None:
            batch["season_numbers"].add(int(season_num))

        ep_num = meta.get("episode_number")
        if ep_num is not None:
            batch["episode_numbers"].add(int(ep_num))

        ep_range = meta.get("episode_range")
        if ep_range:
            m = re.findall(r"\d+", str(ep_range))
            if len(m) >= 2:
                batch["episode_ranges"].append((int(m[0]), int(m[1])))
    except Exception as e:
        print(f"Error in record_series_file_update: {e}")


async def trigger_journey_update_notification(client: Client, series_id: int, metadata: dict = None, source_chat_id: int = None):
    """Compatibility wrapper: queues file metadata into the sticker-gated pending batch."""
    await record_series_file_update(client, series_id, metadata=metadata, source_chat_id=source_chat_id)


async def flush_series_update_batch(series_id: int) -> bool:
    """Consolidate all pending files/qualities for a series and send one approval prompt to OWNER_ID."""
    batch = PENDING_UPDATE_BATCHES.pop(series_id, None)
    if not batch or batch.get("file_count", 0) <= 0:
        return False

    client: Client = batch.get("client")
    if not client:
        return False

    qualities = sorted(batch["qualities"], key=_quality_sort_key)
    combined_quality = ", ".join(qualities) if qualities else "720p"

    try:
        series = await database.get_series(series_id)
        if not series or not series.get("journey_id"):
            return False

        journey = await database.get_journey(series["journey_id"])
        if not journey or not journey.get("update_channel_id"):
            return False
        if not journey.get("update_channel_enabled", True):
            return False

        update_channel = journey["update_channel_id"].strip()
        if not update_channel:
            return False

        chat_id = int(update_channel) if update_channel.startswith("-100") or update_channel.isdigit() else update_channel

        settings = await database.get_settings()
        primary_clone = (settings.get("primary_clone_username") or "").lstrip("@").strip()
        main_username = (getattr(client.me, "username", "") or "").lstrip("@").strip()
        bot_username = primary_clone if primary_clone else main_username

        if batch.get("is_scan") and journey.get("scan_update_msg_template"):
            tmpl = journey["scan_update_msg_template"]
        else:
            tmpl = journey.get("update_msg_template") or "{series_name} latest episode ({date}) updated ✅\n\nBot : @{bot_username}"

        season_nums = batch.get("season_numbers") or set()
        season = max(season_nums) if season_nums else 1
        start, end = _resolve_batch_episode_bounds(batch)

        if start is not None and end is not None:
            episodes_str = f"{start:02d} - {end:02d}" if start != end else f"{start:02d}"
        else:
            episodes_str = ""

        date_info = resolve_series_release_date(series)
        admin_info = resolve_admin_filling_data(settings)
        fillings_data = {
            "series_name": series["title"],
            "journey_name": journey["name"],
            "date": date_info["date"],
            "date_short": date_info["date_short"],
            "date_small": date_info["date_small"],
            "day": date_info["day"],
            "day_short": date_info["day_short"],
            "delay": date_info["delay"],
            "delay_short": date_info["delay_short"],
            "delay_days": date_info["delay_days_str"],
            "episodes": episodes_str,
            "start": f"{start:02d}" if start is not None else "",
            "end": f"{end:02d}" if end is not None else "",
            "season": f"{season:02d}" if season else "01",
            "quality": combined_quality,
            "bot_username": bot_username,
            "clone_bot": primary_clone or bot_username,
            "admin_name": admin_info["admin_name"],
            "admin_username": admin_info["admin_username"],
            "admin_link": admin_info["admin_link"],
            "admin_button_name": admin_info["admin_button_name"],
        }

        msg_text = format_fillings(tmpl, fillings_data)
        msg_text = apply_message_style(msg_text, journey.get("update_msg_style", "normal"))

        is_scan = bool(batch.get("is_scan"))
        timer_sec = journey.get("scan_auto_post_timer", 30) if is_scan else journey.get("auto_post_timer", 30)
        if timer_sec is None:
            timer_sec = 30
        timer_sec = int(timer_sec)

        alert_id = str(uuid.uuid4())[:8]
        PENDING_APPROVAL_ALERTS[alert_id] = {
            "chat_id": chat_id,
            "msg_text": msg_text,
            "series_name": series["title"],
            "journey_name": journey["name"],
            "quality": combined_quality,
            "update_channel": update_channel,
            "timer_sec": timer_sec,
            "is_editing": False,
        }

        ep_label = episodes_str or "Latest"
        timer_line = f"⏱ **Auto-Post Timer:** `{timer_sec}s` _(auto-posts if not handled)_\n" if timer_sec > 0 else ""
        sched_line = (
            f"📅 **Release Date:** `{date_info['date']}` ({date_info['day']} — {date_info['delay']})\n"
            if date_info["delay_days"] > 0 else
            f"📅 **Release Date:** `{date_info['date']}` ({date_info['day']})\n"
        )
        prompt_text = (
            f"📢 **Series Update Ready to Post**\n━━━━━━━━━━━━━━━━━━━━\n\n"
            f"🎬 **Series:** {series['title']}\n"
            f"🗺️ **Journey:** {journey['name']}\n"
            f"🎞 **Episodes:** `{ep_label}`\n"
            f"🎚 **Qualities:** `{combined_quality}`\n"
            f"📦 **Files Uploaded:** `{batch['file_count']}`\n"
            f"{sched_line}"
            f"📣 **Target Channel:** `{update_channel}`\n"
            f"{timer_line}\n"
            f"Choose **Preview Message** to inspect the exact post here in the bot, **Send Message** to post it to the channel, or **Close** to skip:"
        )
        markup = build_update_approval_markup(alert_id)

        if OWNER_ID:
            try:
                sent_msg = await client.send_message(chat_id=OWNER_ID, text=prompt_text, reply_markup=markup)
                if timer_sec > 0 and alert_id in PENDING_APPROVAL_ALERTS:
                    PENDING_APPROVAL_ALERTS[alert_id]["owner_chat_id"] = OWNER_ID
                    PENDING_APPROVAL_ALERTS[alert_id]["owner_msg_id"] = sent_msg.id
                    asyncio.create_task(_auto_post_after_delay(client, alert_id, timer_sec))
                return True
            except Exception as err:
                print(f"Failed to send update approval prompt to OWNER_ID {OWNER_ID}: {err}")
    except Exception as e:
        print(f"Error in flush_series_update_batch: {e}")
    return False


async def flush_updates_for_channel(source_chat_id: int) -> int:
    """Flush all pending series batches originating from a given source channel."""
    matching_series_ids = [
        sid for sid, batch in list(PENDING_UPDATE_BATCHES.items())
        if batch.get("source_chat_id") == source_chat_id
    ]
    flushed = 0
    for sid in matching_series_ids:
        if await flush_series_update_batch(sid):
            flushed += 1
    return flushed


async def approve_pending_update_alert(client: Client, alert_id: str) -> tuple[bool, str]:
    """Post an approved update notification to the Journey's Update Channel."""
    alert = PENDING_APPROVAL_ALERTS.pop(alert_id, None)
    if not alert:
        return False, "This update prompt has expired or was already handled."

    try:
        await client.send_message(chat_id=alert["chat_id"], text=alert["msg_text"], disable_web_page_preview=True)
    except FloodWait as e:
        await asyncio.sleep(e.value + 1)
        await client.send_message(chat_id=alert["chat_id"], text=alert["msg_text"], disable_web_page_preview=True)
    except Exception as err:
        return False, f"Failed to post to channel {alert['update_channel']}: {err}"

    return True, f"Sent to {alert['update_channel']}"


def build_update_approval_markup(alert_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Send Message", callback_data=f"upd_approve_{alert_id}"),
            InlineKeyboardButton("👁 Preview Message", callback_data=f"upd_preview_{alert_id}"),
        ],
        [
            InlineKeyboardButton("✏️ Edit Message", callback_data=f"upd_edit_{alert_id}"),
            InlineKeyboardButton("❌ Close", callback_data=f"upd_close_{alert_id}"),
        ],
    ])


def get_pending_update_alert(alert_id: str):
    return PENDING_APPROVAL_ALERTS.get(alert_id)


def update_pending_update_alert_text(alert_id: str, new_text: str) -> bool:
    alert = PENDING_APPROVAL_ALERTS.get(alert_id)
    if not alert:
        return False
    alert["msg_text"] = new_text
    return True


def set_pending_update_alert_editing(alert_id: str, is_editing: bool):
    alert = PENDING_APPROVAL_ALERTS.get(alert_id)
    if alert:
        alert["is_editing"] = is_editing


def discard_pending_update_alert(alert_id: str):
    return PENDING_APPROVAL_ALERTS.pop(alert_id, None)


async def _auto_post_after_delay(client: Client, alert_id: str, delay_seconds: int):
    """Automatically post a pending update alert if the admin does not handle it within delay_seconds."""
    try:
        await asyncio.sleep(delay_seconds)
        alert = PENDING_APPROVAL_ALERTS.get(alert_id)
        if not alert:
            return
        while alert and alert.get("is_editing"):
            await asyncio.sleep(2)
            alert = PENDING_APPROVAL_ALERTS.get(alert_id)
        if not alert:
            return
        owner_chat_id = alert.get("owner_chat_id")
        owner_msg_id = alert.get("owner_msg_id")
        ok, info = await approve_pending_update_alert(client, alert_id)
        if owner_chat_id and owner_msg_id:
            try:
                if ok:
                    await client.edit_message_text(
                        chat_id=owner_chat_id,
                        message_id=owner_msg_id,
                        text=f"⏱ **Auto-Posted after {delay_seconds}s!**\n\nTarget: `{info}`"
                    )
                else:
                    await client.edit_message_text(
                        chat_id=owner_chat_id,
                        message_id=owner_msg_id,
                        text=f"❌ **Auto-Post Failed after {delay_seconds}s**\n\n{info}"
                    )
            except Exception:
                pass
    except Exception as e:
        print(f"Error in _auto_post_after_delay for {alert_id}: {e}")
