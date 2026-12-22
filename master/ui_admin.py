from pyrogram import Client
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup
import database
from config import OWNER_ID

async def show_db_sync(client: Client, chat_id: int, message_id: int):
    settings = await database.get_settings()
    db_channel = settings.get("db_channel_id") or "_Not configured_"
    log_channel = settings.get("log_channel_id") or "_Not configured_"
    ai_log_channel = settings.get("ai_log_channel_id") or "_Not configured_"
    db_upload_delay = settings.get("db_upload_delay", 3)
    
    text = f"🔄 **Database Sync & Integrity Engine**\n\n" \
           f"📁 **Storage Channel:** `{db_channel}`\n" \
           f"📝 **User Log Channel:** `{log_channel}`\n" \
           f"🤖 **AI Auto Log Channel:** `{ai_log_channel}`\n" \
           f"⏱ **DB Upload Delay:** `{db_upload_delay}` second(s)\n\n" \
           f"Manage connection bindings and scan file indices consistency."
    
    db_btn_text = "📁 Edit/Remove Storage Channel" if settings.get("db_channel_id") else "📁 Configure Storage Channel"
    db_btn_cb = "db_channel_options" if settings.get("db_channel_id") else "edit_db_channel"
    
    log_btn_text = "📝 Edit/Remove Audit Channel" if settings.get("log_channel_id") else "📝 Configure Audit Channel"
    log_btn_cb = "log_channel_options" if settings.get("log_channel_id") else "edit_log_channel"

    ai_log_btn_text = "🤖 Edit/Remove AI Auto Log Channel" if settings.get("ai_log_channel_id") else "🤖 Configure AI Auto Log Channel"
    ai_log_btn_cb = "ai_log_channel_options" if settings.get("ai_log_channel_id") else "edit_ai_log_channel"
    
    markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(db_btn_text, callback_data=db_btn_cb),
            InlineKeyboardButton(log_btn_text, callback_data=log_btn_cb)
        ],
        [
            InlineKeyboardButton(ai_log_btn_text, callback_data=ai_log_btn_cb)
        ],
        [
            InlineKeyboardButton("📁 Journey DB Channels", callback_data="manage_j_db_channels_0")
        ],
        [
            InlineKeyboardButton("🔄 Run File Integrity Scan", callback_data="run_integrity"),
            InlineKeyboardButton("⏱ DB Upload Delay", callback_data="edit_db_upload_delay")
        ],
        [
            InlineKeyboardButton("⚡ Restart DB", callback_data="restart_db_conn"),
            InlineKeyboardButton("📥 Backup & Data", callback_data="backup_menu")
        ],
        [
            InlineKeyboardButton("🔙 Back", callback_data="main_panel")
        ]
    ])
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
    except Exception as e:
        print(f"Error rendering db_sync: {e}")

async def show_backup_menu(client: Client, chat_id: int, message_id: int):
    text = (
        "📥 **Backup & Database Management**\n\n"
        "Here you can export all settings, files, and users to a JSON backup file, "
        "or upload a backup to restore all data.\n\n"
        "Select an action below:"
    )
    markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📤 Export JSON Backup", callback_data="export_db_backup"),
            InlineKeyboardButton("📥 Import JSON Backup", callback_data="import_db_backup")
        ],
        [
            InlineKeyboardButton("🔙 Back to Database Engine", callback_data="db_sync")
        ]
    ])
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
    except Exception as e:
        print(f"Error rendering backup_menu: {e}")

async def show_manage_clones(client: Client, chat_id: int, message_id: int):
    bots = await database.get_clone_bots()
    settings = await database.get_settings()
    primary = settings.get("primary_clone_username")
    
    text = "🤖 **Clone Bot Instances** (Max: 2)\n\n"
    if not bots:
        text += "_No clone bots added yet._"
    else:
        for idx, b in enumerate(bots):
            status_str = "Active 🟢" if b["is_active"] else "Inactive 🔴"
            primary_str = " (⭐ Primary Redirection)" if b["username"] == primary else ""
            text += f"**{idx+1}. {b['name']}** (@{b['username']})\n" \
                    f"⚡ Status: {status_str}{primary_str}\n\n"
    
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=get_manage_clones_markup(bots, primary))
    except Exception as e:
        print(f"Error rendering manage_clones: {e}")

async def show_mgr_admins(client: Client, chat_id: int, message_id: int):
    from .fillings import format_fillings, get_admin_profiles, resolve_admin_filling_data
    settings = await database.get_settings()
    profiles = get_admin_profiles(settings)
    admin_info = resolve_admin_filling_data(settings)

    prim = admin_info.get("_primary_profile")
    msg_m = admin_info.get("_msg_mention_profile")
    prim_label = f"{prim.get('name') or prim.get('username') or 'Unnamed'}" if prim else "_Not Set_"
    msg_m_label = f"{msg_m.get('name') or msg_m.get('username') or 'Unnamed'}" if msg_m else "_Uses Primary Admin_"

    preview_mention = format_fillings(
        "{admin_mention}",
        {
            "admin_name": admin_info["admin_name"],
            "admin_username": admin_info["admin_username"],
            "admin_link": admin_info["admin_link"],
            "admin_button_name": admin_info["admin_button_name"],
        },
    ) or "_Not configured yet_"

    text = (
        f"🛡️ **Administrators & Admin Profiles**\n\n"
        f"👑 **Master Owner:** `{OWNER_ID}`\n"
        f"⭐ **Primary Admin:** {prim_label}\n"
        f"💬 **Msg Mention Admin:** {msg_m_label}\n"
        f"👁 **Active Mention (`{{admin_mention}}`):** {preview_mention}\n\n"
        f"Select an Admin Profile below to edit, or set **Primary** / **Msg Mention** role:"
    )

    buttons = []
    for idx, p in enumerate(profiles):
        badges = []
        if p.get("is_primary"):
            badges.append("⭐")
        if p.get("is_msg_mention"):
            badges.append("💬")
        badge_str = " ".join(badges) + " " if badges else "👤 "
        label = p.get("name") or p.get("username") or f"Admin {idx+1}"
        if p.get("username") and p.get("name"):
            label = f"{p['name']} ({p['username']})"
        buttons.append([InlineKeyboardButton(f"{badge_str}{label}", callback_data=f"admin_prof_view_{idx}")])

    buttons.append([InlineKeyboardButton("➕ Add Admin Profile", callback_data="admin_prof_add")])
    buttons.append([
        InlineKeyboardButton("➕ Add Admin ID", callback_data="add_admin_id"),
        InlineKeyboardButton("🗑 Remove Admin ID", callback_data="remove_admin_id")
    ])
    buttons.append([InlineKeyboardButton("🔙 Back", callback_data="admin_settings")])

    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons), disable_web_page_preview=True)
    except Exception as e:
        print(f"Error rendering mgr_admins: {e}")


async def show_admin_profile_detail(client: Client, chat_id: int, message_id: int, idx: int):
    from .fillings import format_fillings, get_admin_profiles
    settings = await database.get_settings()
    profiles = get_admin_profiles(settings)
    if idx < 0 or idx >= len(profiles):
        return await show_mgr_admins(client, chat_id, message_id)

    p = profiles[idx]
    is_primary = bool(p.get("is_primary"))
    is_msg_mention = bool(p.get("is_msg_mention"))

    preview_mention = format_fillings(
        "{admin_mention}",
        {
            "admin_name": p.get("name", ""),
            "admin_username": p.get("username", ""),
            "admin_link": p.get("link", ""),
            "admin_button_name": p.get("button_name", ""),
        },
    ) or "_Not configured_"

    text = (
        f"👤 **Admin Profile #{idx+1}**\n━━━━━━━━━━━━━━━━━━━━\n\n"
        f"• **Admin Name (`{{admin_name}}`):** `{p.get('name') or '_Not Set_'}`\n"
        f"• **Username (`{{admin_username}}`):** `{p.get('username') or '_Not Set_'}`\n"
        f"• **Admin Link (`{{admin_link}}`):** `{p.get('link') or '_Auto from username_'}`\n"
        f"• **Button Name (`{{admin_button}}`):** `{p.get('button_name') or '_Not Set_'}`\n\n"
        f"• **Primary Admin:** {'Yes ⭐' if is_primary else 'No'}\n"
        f"• **Msg Mention Admin:** {'Yes 💬' if is_msg_mention else 'No'}\n"
        f"• **Preview (`{{admin_mention}}`):** {preview_mention}"
    )

    prim_btn = "⭐ Primary Admin ✅" if is_primary else "⭐ Set as Primary Admin"
    msg_btn = "💬 Msg Mention ✅ (Tap to unset)" if is_msg_mention else "💬 Set as Msg Mention Admin"

    buttons = [
        [InlineKeyboardButton(prim_btn, callback_data=f"admin_prof_prim_{idx}")],
        [InlineKeyboardButton(msg_btn, callback_data=f"admin_prof_msgm_{idx}")],
        [
            InlineKeyboardButton("👤 Edit Name", callback_data=f"admin_prof_edit_name_{idx}"),
            InlineKeyboardButton("🆔 Edit Username", callback_data=f"admin_prof_edit_username_{idx}")
        ],
        [
            InlineKeyboardButton("🔗 Edit Link", callback_data=f"admin_prof_edit_link_{idx}"),
            InlineKeyboardButton("🔘 Edit Button Name", callback_data=f"admin_prof_edit_button_{idx}")
        ],
        [
            InlineKeyboardButton("🗑 Delete Profile", callback_data=f"admin_prof_del_{idx}"),
            InlineKeyboardButton("🔙 Back", callback_data="mgr_admins")
        ]
    ]

    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons), disable_web_page_preview=True)
    except Exception as e:
        print(f"Error rendering show_admin_profile_detail: {e}")

def get_manage_clones_markup(bots, primary):
    buttons = []
    for b in bots:
        buttons.append([
            InlineKeyboardButton(f"🤖 {b['name']} (@{b['username']})", callback_data=f"bot_details_{b['username']}")
        ])
    if len(bots) < 2:
        buttons.append([
            InlineKeyboardButton("➕ Register New Token", callback_data="add_clone")
        ])
    buttons.append([
        InlineKeyboardButton("🔙 Back", callback_data="admin_settings")
    ])
    return InlineKeyboardMarkup(buttons)

def get_bot_details_markup(bot, primary):
    buttons = []
    status_action = "Stop Instance 🔴" if bot["is_active"] else "Start Instance 🟢"
    buttons.append([
        InlineKeyboardButton(f"{status_action}", callback_data=f"status_bot_{bot['username']}"),
        InlineKeyboardButton("🗑 Destroy Instance", callback_data=f"del_bot_{bot['username']}")
    ])
    if bot["is_active"] and bot["username"] != primary:
        buttons.append([
            InlineKeyboardButton("⭐ Promote to Redirection", callback_data=f"primary_bot_{bot['username']}")
        ])
    buttons.append([
        InlineKeyboardButton("🔙 Back", callback_data="manage_clones")
    ])
    return InlineKeyboardMarkup(buttons)

async def show_bot_details(client: Client, chat_id: int, message_id: int, bot: dict, primary: str):
    status_str = "Active 🟢" if bot["is_active"] else "Inactive 🔴"
    primary_label = " (⭐ Primary Redirect)" if bot["username"] == primary else ""
    text = f"🤖 **Clone Bot Instance Details**\n\n" \
           f"👤 **Name:** {bot['name']}\n" \
           f"🤖 **Username:** @{bot['username']}\n" \
           f"⚡ **Status:** {status_str}{primary_label}\n\n" \
           f"Manage this bot instance using the controls below:"
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=get_bot_details_markup(bot, primary))
    except Exception as e:
        print(f"Error rendering bot_details: {e}")

async def show_sub_mgr(client: Client, chat_id: int, message_id: int):
    total_users = await database.get_user_count()
    sub_count = await database.get_subscriber_count()
    premium_count = await database.get_premium_cache_count()
    settings = await database.get_settings()
    
    access_status = "Enabled 🔓" if settings.get("access_to_all", True) else "Disabled (Restricted to Subscribers) 🔒"
    testing_mode_status = "Enabled 🧪 (Bot blocked for non-admins)" if settings.get("testing_mode", False) else "Disabled ❌ (Bot fully open)"
    
    text = f"👥 **User & Subscribers Management**\n\n" \
           f"📈 **Total Users (database):** `{total_users}`\n" \
           f"⭐ **Subscribed Users:** `{sub_count}`\n" \
           f"💎 **Premium Users (Cached):** `{premium_count}`\n" \
           f"🔓 **Clone Bot Access Mode:** `{access_status}`\n" \
           f"🧪 **Testing Mode Status:** `{testing_mode_status}`\n\n" \
           f"Select an option below to manage subscribers and access permissions:"
           
    toggle_text = "🔒 Restrict Access" if settings.get("access_to_all", True) else "🔓 Enable Access"
    toggle_testing_text = "🔴 Disable Testing" if settings.get("testing_mode", False) else "🟢 Enable Testing"
    markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("➕ Subscribe User", callback_data="add_subscriber"),
            InlineKeyboardButton("🗑 Remove Subscriber", callback_data="remove_subscriber_menu_0")
        ],
        [
            InlineKeyboardButton("💎 Premium Panel", callback_data="premium_users_panel"),
            InlineKeyboardButton(toggle_text, callback_data="toggle_access_to_all")
        ],
        [
            InlineKeyboardButton("📢 Broadcast Msg", callback_data="broadcast_subs"),
            InlineKeyboardButton(toggle_testing_text, callback_data="toggle_testing_mode_sub")
        ],
        [
            InlineKeyboardButton("🔙 Back", callback_data="main_panel")
        ]
    ])
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
    except Exception as e:
        print(f"Error rendering sub_mgr: {e}")

async def show_premium_users_panel(client: Client, chat_id: int, message_id: int):
    premium_count = await database.get_premium_cache_count()
    settings = await database.get_settings()
    testing_mode_status = "Enabled 🧪 (Bot blocked for non-admins)" if settings.get("testing_mode", False) else "Disabled ❌ (Bot fully open)"
    
    db_url = settings.get("subscription_db_url")
    if db_url:
        try:
            from urllib.parse import urlparse
            parsed = urlparse(db_url)
            db_display = f"{parsed.scheme}://{parsed.hostname or 'unknown'}/{parsed.path.lstrip('/')}"
        except Exception:
            db_display = "Set (custom connection URL)"
    else:
        db_display = "Not set (using sibling bot .env default)"

    text = "💎 **Premium Users Control Panel**\n\n" \
           "This bot integrates with the Subscription Bot. Users with plan 1 or 3 are premium users.\n\n" \
           f"💎 **Total Active Cached Premium Users:** `{premium_count}`\n" \
           f"🔌 **Dynamic Premium DB:** `{db_display}`\n" \
           f"🧪 **Testing Mode:** {testing_mode_status}\n\n" \
           "Select an option below:"
           
    markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔄 Sync Premium", callback_data="sync_premium_users"),
            InlineKeyboardButton("🧪 Toggle Testing", callback_data="toggle_testing_mode")
        ],
        [
            InlineKeyboardButton("🔌 Db Config", callback_data="config_subscription_db_url"),
            InlineKeyboardButton("🔙 Back", callback_data="sub_mgr")
        ]
    ])
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
    except Exception as e:
        print(f"Error rendering premium_users_panel: {e}")


async def show_remove_subscriber_menu(client: Client, chat_id: int, message_id: int, skip: int = 0):
    subs, total = await database.list_subscribers(skip=skip, limit=5)
    
    text = f"🗑 **Remove Subscriber / Subscriptions List** (Total: {total})\n\n" \
           "To remove a subscriber, click their delete button below.\n" \
           "You can also directly send the Telegram User ID of the user you want to remove.\n\n"
           
    buttons = []
    if not subs:
        text += "_No subscribed users found._"
    else:
        for s in subs:
            name = s["first_name"] or "Unknown"
            username_str = f" (@{s['username']})" if s["username"] else ""
            text += f"▪️ **{name}**{username_str}\n  ID: `{s['user_id']}`\n\n"
            buttons.append([
                InlineKeyboardButton(f"🗑 Remove {name[:15]}...", callback_data=f"del_sub_{s['user_id']}_{skip}")
            ])
            
    pag_row = []
    if skip > 0:
        pag_row.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"remove_subscriber_menu_{max(0, skip - 5)}"))
    if skip + 5 < total:
        pag_row.append(InlineKeyboardButton("Next ➡️", callback_data=f"remove_subscriber_menu_{skip + 5}"))
    if pag_row:
        buttons.append(pag_row)
        
    buttons.append([InlineKeyboardButton("🔙 Back to Subscribers Mgr", callback_data="sub_mgr")])
    
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
    except Exception as e:
        print(f"Error rendering remove_subscriber_menu: {e}")

async def show_lock_settings(client: Client, chat_id: int, message_id: int):
    settings = await database.get_settings()
    lock_status = "Enabled ✅" if settings.get("lock_buttons_enabled") else "Disabled ❌"
    active_enabled = settings.get("lock_active_series_enabled", False)
    active_status = "Enabled ✅" if active_enabled else "Disabled ❌"
    old_status = "Enabled ✅" if settings.get("lock_old_series_enabled", True) else "Disabled ❌"
    
    if active_enabled:
        day_based_status = "Enabled ✅" if settings.get("lock_day_based_enabled", False) else "Disabled ❌"
        window = settings.get("lock_time_window", 0)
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
        "🔒 **Lock Buttons Settings**\n\n"
        f"⚡ **Lock Buttons Master Switch:** {lock_status}\n"
        f"🎬 **Lock Active Series:** {active_status}\n"
        f"⏳ **Lock Old/Non-Active Series:** {old_status}\n"
        f"⏱ **Day-Based Lock for Active Series:** {day_based_status}\n"
        f"📅 **Active Series Unlock Duration:** `{duration_str}`\n\n"
        "**Access Control Logic:**\n"
        "• Master Switch must be enabled for any locks to apply.\n"
        "• If Lock Active Series is enabled, files in active series are locked. If Day-Based Lock is ON, they unlock within the duration window; otherwise, only the latest section is unlocked.\n"
        "• If Lock Old Series is enabled, all non-active series folders are restricted to premium."
    )
    
    toggle_btn_text = "🔴 Disable Master Switch" if settings.get("lock_buttons_enabled") else "🟢 Enable Master Switch"
    active_btn_text = "🎬 Lock Active: ON" if settings.get("lock_active_series_enabled", False) else "🎬 Lock Active: OFF"
    old_btn_text = "⏳ Lock Old: ON" if settings.get("lock_old_series_enabled", True) else "⏳ Lock Old: OFF"
    day_based_btn_text = "⏱ Day-Based: ON" if settings.get("lock_day_based_enabled", False) else "⏱ Day-Based: OFF"
    
    markup = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(toggle_btn_text, callback_data="toggle_lock_buttons"),
            InlineKeyboardButton(old_btn_text, callback_data="toggle_lock_old")
        ],
        [
            InlineKeyboardButton(active_btn_text, callback_data="toggle_lock_active"),
            InlineKeyboardButton(day_based_btn_text, callback_data="toggle_lock_day_based")
        ],
        [
            InlineKeyboardButton("📅 Edit Duration", callback_data="edit_unlock_duration"),
            InlineKeyboardButton("📁 Config Active List", callback_data="config_active_series_0")
        ],
        [
            InlineKeyboardButton("ℹ️ Config Info Msg", callback_data="edit_more_info_msg"),
            InlineKeyboardButton("🔙 Back Settings", callback_data="admin_settings")
        ]
    ])
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
    except Exception as e:
        print(f"Error rendering lock_settings: {e}")

async def show_active_series_config(client: Client, chat_id: int, message_id: int, skip: int = 0):
    series_list = await database.list_series()
    limit = 5
    
    text = (
        "🎬 **Configure Active Series**\n\n"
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
            InlineKeyboardButton(f"{status_emoji} {s['title']}", callback_data=f"toggle_series_active_{s['id']}_{skip}")
        ])
        
    pag_row = []
    if skip > 0:
        pag_row.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"config_active_series_{max(0, skip - limit)}"))
    if skip + limit < len(series_list):
        pag_row.append(InlineKeyboardButton("Next ➡️", callback_data=f"config_active_series_{skip + limit}"))
    if pag_row:
        buttons.append(pag_row)
        
    buttons.append([InlineKeyboardButton("🔙 Back to Lock Settings", callback_data="lock_settings")])
    
    markup = InlineKeyboardMarkup(buttons)
    try:
        await client.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
    except Exception as e:
        print(f"Error rendering active_series_config: {e}")

async def show_journey_db_channels(client: Client, chat_id: int, message_id: int, skip: int = 0):
    journeys = await database.list_journeys()
    limit = 5
    sliced_list = journeys[skip:skip+limit]
    
    text = "🗺️ **Journey DB Channels Management**\n\n" \
           "Manage all database storage channels for your journeys in one place. " \
           "If no channel is set, the bot will use the default storage channel.\n\n"
           
    buttons = []
    
    for idx, j in enumerate(sliced_list):
        db_chan = j.get("db_channel_id") or ""
        db_disp = f"`{db_chan}`" if db_chan else "_Default fallback ⚠️_"
        text += f"**{skip + idx + 1}. {j['name']}**\n" \
                f"🔌 DB Channel: {db_disp}\n\n"
                
        buttons.append([
            InlineKeyboardButton(f"✏️ Config {j['name']}", callback_data=f"config_j_db_list_{j['id']}_{skip}")
        ])
        
    pag_row = []
    if skip > 0:
        pag_row.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"manage_j_db_channels_{max(0, skip - limit)}"))
    if skip + limit < len(journeys):
        pag_row.append(InlineKeyboardButton("Next ➡️", callback_data=f"manage_j_db_channels_{skip + limit}"))
    if pag_row:
        buttons.append(pag_row)
        
    buttons.append([InlineKeyboardButton("🔙 Back to DB Sync", callback_data="db_sync")])
    
    try:
        await client.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text=text,
            reply_markup=InlineKeyboardMarkup(buttons)
        )
    except Exception as e:
        print(f"Error rendering journey_db_channels: {e}")


async def show_bot_stats_selection(client: Client, chat_id: int, message_id: int):
    """Show a selection menu: pick a specific clone bot or all clone bots for stats."""
    bots = await database.get_clone_bots()
    
    text = (
        "📊 **Bot Statistics — Select Target**\n\n"
        "Choose a clone bot to view its statistics, or select **All Clone Bots** for an aggregated overview.\n\n"
        f"🤖 Registered Clone Bots: **{len(bots)}**"
    )
    
    buttons = []
    for b in bots:
        status_icon = "🟢" if b["is_active"] else "🔴"
        buttons.append([
            InlineKeyboardButton(
                f"{status_icon} {b['name']} (@{b['username']})",
                callback_data=f"bot_stats_{b['username']}"
            )
        ])
    
    buttons.append([
        InlineKeyboardButton("🌐 All Clone Bots (Overview)", callback_data="bot_stats_all")
    ])
    buttons.append([
        InlineKeyboardButton("🔙 Back", callback_data="admin_settings")
    ])
    
    try:
        await client.edit_message_text(
            chat_id=chat_id, message_id=message_id,
            text=text, reply_markup=InlineKeyboardMarkup(buttons)
        )
    except Exception as e:
        print(f"Error rendering bot_stats_selection: {e}")


async def show_bot_stats_report(client: Client, chat_id: int, message_id: int, target_username: str = None):
    """Fetch and display the full stats report for a specific bot or all bots."""
    from datetime import datetime
    try:
        bots = await database.get_clone_bots()
        stats = await database.get_db_stats()

        fmt_num = lambda n: f"{n:,}"
        db_size_str = database.format_bytes(stats.get("db_size_bytes"))
        now_str = datetime.now().strftime("%d %b %Y, %I:%M %p")

        total_files    = fmt_num(stats["total_files"])
        total_folders  = fmt_num(stats["total_folders"])
        perm_links     = fmt_num(stats["permanent_links"])
        total_series   = stats["total_series"]
        active_series  = stats["active_series"]
        old_series     = stats["old_series"]
        total_journeys = stats["total_journeys"]
        total_users    = fmt_num(stats["total_users"])
        total_subs     = fmt_num(stats["total_subscribers"])
        total_premium  = fmt_num(stats["total_premium"])
        db_status      = stats["db_status"]

        if target_username == "all" or target_username is None:
            total_bots  = stats["total_clone_bots"]
            active_bots = stats["active_clone_bots"]
            text = (
                "🌐 **All Clone Bots — Overview**\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                f"🤖 **Total Clone Bots:** {total_bots} ({active_bots} Active)\n"
                f"👥 **Total Users:** {total_users}\n"
                f"🔄 **Subscribers:** {total_subs}\n"
                f"⭐ **Premium Users:** {total_premium}\n\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                "📊 **Database Storage**\n"
                f"• 💾 DB Size Used: `{db_size_str}`\n\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                "📁 **Content Library**\n"
                f"• 📂 Total Files: `{total_files}`\n"
                f"• 🗂️ Total Folders: `{total_folders}`\n"
                f"• 🔗 Permanent Links: `{perm_links}`\n"
                f"• 🎬 Series: `{total_series}` (Active: {active_series} | Old: {old_series})\n"
                f"• 🗺️ Journeys: `{total_journeys}`\n\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📅 **Report Time:** {now_str}\n"
                f"🟢 **Overall Status:** {db_status}"
            )
        else:
            bot = next((b for b in bots if b["username"] == target_username), None)
            if not bot:
                text = f"❌ Clone bot `@{target_username}` not found in records."
            else:
                status_icon = "🟢 Active" if bot["is_active"] else "🔴 Inactive"
                settings = await database.get_settings()
                primary = settings.get("primary_clone_username", "")
                primary_label = " ⭐ Primary" if bot["username"] == primary else ""
                text = (
                    "🤖 **Clone Bot Statistics**\n"
                    "━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                    f"🤖 **Bot Name:** {bot['name']}{primary_label}\n"
                    f"👤 **Username:** @{bot['username']}\n"
                    f"⚡ **Status:** {status_icon}\n\n"
                    f"👥 **Total Users:** {total_users}\n"
                    f"🔄 **Subscribers:** {total_subs}\n"
                    f"⭐ **Premium Users:** {total_premium}\n\n"
                    "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                    "📊 **Database Storage**\n"
                    f"• 💾 DB Size Used: `{db_size_str}`\n\n"
                    "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                    "📁 **Content Library** _(Shared Across All Bots)_\n"
                    f"• 📂 Total Files: `{total_files}`\n"
                    f"• 🗂️ Total Folders: `{total_folders}`\n"
                    f"• 🔗 Permanent Links: `{perm_links}`\n"
                    f"• 🎬 Series: `{total_series}` (Active: {active_series} | Old: {old_series})\n"
                    f"• 🗺️ Journeys: `{total_journeys}`\n\n"
                    "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"📅 **Report Time:** {now_str}\n"
                    f"🟢 **Database Status:** {db_status}"
                )

        markup = InlineKeyboardMarkup([
            [InlineKeyboardButton("🔄 Refresh", callback_data=f"bot_stats_{'all' if target_username in ('all', None) else target_username}")],
            [InlineKeyboardButton("🔙 Back to Selection", callback_data="show_bot_stats")]
        ])
        await client.edit_message_text(
            chat_id=chat_id, message_id=message_id,
            text=text, reply_markup=markup
        )
    except Exception as e:
        print(f"[Stats] Error in show_bot_stats_report: {e}")
        try:
            await client.edit_message_text(
                chat_id=chat_id, message_id=message_id,
                text=f"❌ **Stats Error**\n\n`{e}`\n\nPlease check bot logs.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="show_bot_stats")]])
            )
        except Exception:
            pass


