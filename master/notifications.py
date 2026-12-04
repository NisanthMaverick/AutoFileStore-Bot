import re
import uuid
import asyncio
from datetime import datetime
from pyrogram import Client
from pyrogram.errors import FloodWait
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup
import database
from config import OWNER_ID
from .fillings import format_fillings, to_small_text, apply_message_style

# Pending debounce batches: key -> {"client", "series_id", "metadata", "qualities", "task"}
PENDING_UPDATE_BATCHES = {}
# Pending admin approvals: alert_id -> {"chat_id", "msg_text", "series_name", "journey_name", "quality", "update_channel"}
PENDING_APPROVAL_ALERTS = {}

DEBOUNCE_SECONDS = 15


def _quality_sort_key(q: str):
    m = re.search(r"(\d+)", str(q))
    return (0, int(m.group(1))) if m else (1, str(q))


def _resolve_episode_bounds(meta: dict):
    ep_num = meta.get("episode_number")
    ep_range = meta.get("episode_range")
    start = meta.get("start")
    end = meta.get("end")
    if not start and ep_range:
        m = re.findall(r"\d+", str(ep_range))
        if len(m) >= 2:
            start = int(m[0])
            end = int(m[1])
    elif not start and ep_num is not None:
        start = ((ep_num - 1) // 4) * 4 + 1
        end = start + 3
    return start, end, ep_num


async def _flush_update_batch(batch_key):
    """Wait for debounce window, combine qualities, and send an approval prompt to the Owner in Main Bot."""
    try:
        await asyncio.sleep(DEBOUNCE_SECONDS)
    except asyncio.CancelledError:
        return

    batch = PENDING_UPDATE_BATCHES.pop(batch_key, None)
    if not batch:
        return

    client: Client = batch["client"]
    series_id: int = batch["series_id"]
    meta: dict = batch["metadata"]
    qualities = sorted(batch["qualities"], key=_quality_sort_key)
    combined_quality = ", ".join(qualities) if qualities else "720p"

    try:
        series = await database.get_series(series_id)
        if not series or not series.get("journey_id"):
            return

        journey = await database.get_journey(series["journey_id"])
        if not journey or not journey.get("update_channel_id"):
            return
        if not journey.get("update_channel_enabled", True):
            return

        update_channel = journey["update_channel_id"].strip()
        if not update_channel:
            return

        chat_id = int(update_channel) if update_channel.startswith("-100") or update_channel.isdigit() else update_channel

        settings = await database.get_settings()
        primary_clone = settings.get("primary_clone_username")
        bot_username = primary_clone if primary_clone else (getattr(client.me, "username", "") or "")

        tmpl = journey.get("update_msg_template") or "{series_name} latest episode ({date}) updated ✅\n\nBot : @{bot_username}"

        season = meta.get("season_number") or 1
        start, end, ep_num = _resolve_episode_bounds(meta)

        now = datetime.now()
        fillings_data = {
            "series_name": series["title"],
            "journey_name": journey["name"],
            "date": now.strftime("%d-%m-%Y"),
            "date_short": now.strftime("%d-%m-%y"),
            "date_small": to_small_text(now.strftime("%d-%m-%y")),
            "episodes": f"{start:02d} - {end:02d}" if (start and end) else (f"{ep_num:02d}" if ep_num else ""),
            "start": f"{start:02d}" if start else "",
            "end": f"{end:02d}" if end else "",
            "season": f"{season:02d}" if season else "01",
            "quality": combined_quality,
            "bot_username": bot_username,
        }

        msg_text = format_fillings(tmpl, fillings_data)
        msg_text = apply_message_style(msg_text, journey.get("update_msg_style", "normal"))

        alert_id = str(uuid.uuid4())[:8]
        PENDING_APPROVAL_ALERTS[alert_id] = {
            "chat_id": chat_id,
            "msg_text": msg_text,
            "series_name": series["title"],
            "journey_name": journey["name"],
            "quality": combined_quality,
            "update_channel": update_channel,
        }

        ep_label = fillings_data["episodes"] or "Latest"
        prompt_text = (
            f"📢 **Series Update Ready to Post**\n━━━━━━━━━━━━━━━━━━━━\n\n"
            f"🎬 **Series:** {series['title']}\n"
            f"🗺️ **Journey:** {journey['name']}\n"
            f"🎞 **Episodes:** `{ep_label}`\n"
            f"🎚 **Qualities:** `{combined_quality}`\n"
            f"📣 **Target Channel:** `{update_channel}`\n\n"
            f"Choose **Preview Message** to inspect the exact post here in the bot, **Send Message** to post it to the channel, or **Close** to skip:"
        )
        markup = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("✅ Send Message", callback_data=f"upd_approve_{alert_id}"),
                InlineKeyboardButton("👁 Preview Message", callback_data=f"upd_preview_{alert_id}"),
            ],
            [
                InlineKeyboardButton("❌ Close", callback_data=f"upd_close_{alert_id}"),
            ],
        ])

        if OWNER_ID:
            try:
                await client.send_message(chat_id=OWNER_ID, text=prompt_text, reply_markup=markup)
            except Exception as err:
                print(f"Failed to send update approval prompt to OWNER_ID {OWNER_ID}: {err}")
    except Exception as e:
        print(f"Error in _flush_update_batch: {e}")


async def trigger_journey_update_notification(client: Client, series_id: int, metadata: dict = None):
    """
    Queues an episode update notification with a short debounce window so multiple qualities
    (e.g. 480p, 720p, 1080p) for the same series/episode combine into a single approval prompt.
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
        start, end, ep_num = _resolve_episode_bounds(meta)
        quality = meta.get("resolution") or meta.get("quality") or "720p"
        batch_key = (series_id, start, end, ep_num)

        existing = PENDING_UPDATE_BATCHES.get(batch_key)
        if existing:
            if existing.get("task") and not existing["task"].done():
                existing["task"].cancel()
            existing["qualities"].add(quality)
            existing["metadata"] = {**existing["metadata"], **meta}
            existing["client"] = client
            existing["task"] = asyncio.create_task(_flush_update_batch(batch_key))
        else:
            PENDING_UPDATE_BATCHES[batch_key] = {
                "client": client,
                "series_id": series_id,
                "metadata": dict(meta),
                "qualities": {quality},
                "task": asyncio.create_task(_flush_update_batch(batch_key)),
            }
    except Exception as e:
        print(f"Error in trigger_journey_update_notification: {e}")


async def approve_pending_update_alert(client: Client, alert_id: str) -> tuple[bool, str]:
    """Post an approved update notification to the Journey's Update Channel."""
    alert = PENDING_APPROVAL_ALERTS.pop(alert_id, None)
    if not alert:
        return False, "This update prompt has expired or was already handled."

    try:
        await client.send_message(chat_id=alert["chat_id"], text=alert["msg_text"])
    except FloodWait as e:
        await asyncio.sleep(e.value + 1)
        await client.send_message(chat_id=alert["chat_id"], text=alert["msg_text"])
    except Exception as err:
        return False, f"Failed to post to channel {alert['update_channel']}: {err}"

    return True, f"Sent to {alert['update_channel']}"


def get_pending_update_alert(alert_id: str):
    return PENDING_APPROVAL_ALERTS.get(alert_id)


def discard_pending_update_alert(alert_id: str):
    return PENDING_APPROVAL_ALERTS.pop(alert_id, None)
