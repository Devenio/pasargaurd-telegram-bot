import logging
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from telegram.ext import (
    ApplicationBuilder,
    ContextTypes,
    CommandHandler,
    CallbackQueryHandler,
    ConversationHandler,
    MessageHandler,
    filters,
    PicklePersistence
)
import config
from api_client import PasarGuardClient
import utils
from locales import get_text, LANGUAGES

from telegram.constants import ChatAction

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Conversation States
LOGIN_USER, LOGIN_PASS = range(2)
CREATE_USER, CREATE_LIMIT, CREATE_EXPIRE = range(2, 5)
SELECT_LANG = 5

# Helper to get client from context
def get_client(context: ContextTypes.DEFAULT_TYPE) -> PasarGuardClient:
    token = context.user_data.get('token')
    return PasarGuardClient(token=token)

def get_main_menu_keyboard(lang):
    keyboard = [
        [KeyboardButton(get_text(lang, 'btn_buy')), KeyboardButton(get_text(lang, 'btn_manage'))],
        [KeyboardButton(get_text(lang, 'btn_profile')), KeyboardButton(get_text(lang, 'btn_system'))],
        [KeyboardButton(get_text(lang, 'btn_logout'))]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def get_cancel_keyboard(lang):
    keyboard = [[KeyboardButton(get_text(lang, 'cancel'))]]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    # Reset state if needed or check if already logged in?
    # For now, let's always show language selection if not set, or Main Menu if logged in.
    
    lang = context.user_data.get('lang')
    token = context.user_data.get('token')
    
    if not lang:
        keyboard = [
            [InlineKeyboardButton("🇺🇸 English", callback_data='lang_en'),
             InlineKeyboardButton("🇮🇷 فارسی", callback_data='lang_fa')]
        ]
        await update.message.reply_text("👋 Welcome! Please select your language / لطفا زبان خود را انتخاب کنید:", 
                                        reply_markup=InlineKeyboardMarkup(keyboard))
        return SELECT_LANG

    if not token:
        return await prompt_login(update, context)

    await show_main_menu(update, context)
    return ConversationHandler.END

async def set_language(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    lang = query.data.split('_')[1]
    context.user_data['lang'] = lang
    
    await query.edit_message_text(get_text(lang, 'language_set'))
    
    # After setting language, proceed to login if not logged in
    if not context.user_data.get('token'):
        return await prompt_login_callback(query, context)
    else:
        # Cannot send reply markup in edit_message_text easily for ReplyKeyboard
        # So we send a new message
        await context.bot.send_message(chat_id=update.effective_chat.id, 
                                       text=get_text(lang, 'main_menu'), 
                                       reply_markup=get_main_menu_keyboard(lang))
        return ConversationHandler.END

async def prompt_login(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = context.user_data.get('lang', 'en')
    # This is for /start command
    await update.message.reply_text(get_text(lang, 'login_prompt'), reply_markup=get_cancel_keyboard(lang))
    return LOGIN_USER

async def prompt_login_callback(query, context: ContextTypes.DEFAULT_TYPE):
    lang = context.user_data.get('lang', 'en')
    # Can't easily send reply keyboard via edit, so send new message
    await query.message.reply_text(get_text(lang, 'login_prompt'), reply_markup=get_cancel_keyboard(lang))
    return LOGIN_USER

# --- Login Conversation ---

async def login_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # This might be triggered by a button if we add one, or direct command
    return await prompt_login(update, context)

async def login_username(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['login_user'] = update.message.text.strip()
    lang = context.user_data.get('lang', 'en')
    await update.message.reply_text(get_text(lang, 'enter_password', username=context.user_data['login_user']), 
                                    parse_mode='Markdown',
                                    reply_markup=get_cancel_keyboard(lang))
    return LOGIN_PASS

async def login_password(update: Update, context: ContextTypes.DEFAULT_TYPE):
    username = context.user_data['login_user']
    password = update.message.text.strip()
    lang = context.user_data.get('lang', 'en')
    
    # Show loading status
    await update.message.reply_chat_action(ChatAction.TYPING)
    loading_msg = await update.message.reply_text("⏳ " + get_text(lang, 'login_prompt').split('\n')[0].replace('🔐 ', '')) # Just "Please login..." or generic loading
    
    client = PasarGuardClient() # No token yet
    token = await client.login(username, password)
    await client.close()
    
    # Delete loading message
    try:
        await loading_msg.delete()
    except:
        pass

    if token:
        context.user_data['token'] = token
        context.user_data['username'] = username
        await update.message.reply_text(get_text(lang, 'login_success', username=username), parse_mode='Markdown')
        await show_main_menu(update, context)
        return ConversationHandler.END
    else:
        await update.message.reply_text(get_text(lang, 'login_failed'))
        return LOGIN_USER # Retry username? Or allow retry password? Let's go back to start.

# --- Main Menu ---

async def show_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = context.user_data.get('lang', 'en')
    # Use ReplyKeyboardMarkup
    await update.message.reply_text(get_text(lang, 'main_menu'), reply_markup=get_main_menu_keyboard(lang))

async def show_main_menu_callback(query, context: ContextTypes.DEFAULT_TYPE):
    # This is for "Back" buttons which are inline.
    # We can't switch to ReplyKeyboard easily from Inline without sending a new message.
    # But usually we just edit the message. 
    # However, since we want to go back to the "Root" state where Reply Keyboard is visible,
    # We can just delete the inline message or edit it to say "Select from menu below".
    lang = context.user_data.get('lang', 'en')
    await query.message.reply_text(get_text(lang, 'main_menu'), reply_markup=get_main_menu_keyboard(lang))
    # Optionally delete the old inline message to clean up?
    # await query.message.delete() 

async def logout(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Check if it's a callback or message
    if update.callback_query:
        query = update.callback_query
        await query.answer()
        context.user_data.pop('token', None)
        context.user_data.pop('username', None)
        await query.edit_message_text("👋 Logged out.") # This leaves the old message.
    else:
        # Message handler (Reply Button)
        context.user_data.pop('token', None)
        context.user_data.pop('username', None)
        await update.message.reply_text("👋 Logged out.", reply_markup=ReplyKeyboardRemove())

async def system_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Handle both callback and message
    if update.callback_query:
        query = update.callback_query
        await query.answer()
        message = query.message
        is_callback = True
    else:
        message = update.message
        is_callback = False

    lang = context.user_data.get('lang', 'en')
    
    if is_callback:
        await query.edit_message_text("⏳ ...")
    else:
        status_msg = await message.reply_text("⏳ ...")

    client = get_client(context)
    stats = await client.get_system_stats()
    await client.close()
    
    keyboard = [[InlineKeyboardButton(get_text(lang, 'back'), callback_data='main_menu')]] # Keeping inline for "Back" within this view?
    # Actually, if we use Reply Keyboard, we don't strictly need "Back" if the menu is always there.
    # But "Back" to clear the specific view is nice.
    # For now, let's keep Inline "Back" which triggers show_main_menu_callback.

    if not stats:
        text = get_text(lang, 'error_fetch')
    else:
        text = (
            f"📊 **System Status**\n\n"
            f"**Version:** `{stats.get('version', 'Unknown')}`\n"
            f"**CPU:** `{stats.get('cpu_usage', 0)}%`\n"
            f"**RAM:** `{utils.format_bytes(stats.get('mem_used', 0))}` / `{utils.format_bytes(stats.get('mem_total', 0))}`\n"
            f"**Uptime:** `{stats.get('uptime', 'Unknown')}`"
        )
    
    if is_callback:
        await query.edit_message_text(text, parse_mode='Markdown', reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await status_msg.edit_text(text, parse_mode='Markdown', reply_markup=InlineKeyboardMarkup(keyboard))

async def my_profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        query = update.callback_query
        await query.answer()
        message = query.message
        is_callback = True
    else:
        message = update.message
        is_callback = False

    lang = context.user_data.get('lang', 'en')
    
    client = get_client(context)
    # Marzban doesn't have a simple "my profile" for admins other than /api/admin
    # But let's assume we want to show the admin's info.
    admin = await client.get_admin_me()
    await client.close()
    
    keyboard = [[InlineKeyboardButton(get_text(lang, 'back'), callback_data='main_menu')]]

    if not admin:
         text = get_text(lang, 'error_fetch')
    else:
        text = (
            f"👤 **Profile**\n\n"
            f"**Username:** `{admin.get('username')}`\n"
            f"**Sudo:** `{admin.get('is_sudo')}`"
        )

    if is_callback:
        await query.edit_message_text(text, parse_mode='Markdown', reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await message.reply_text(text, parse_mode='Markdown', reply_markup=InlineKeyboardMarkup(keyboard))

# --- User Management ---

async def list_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        query = update.callback_query
        await query.answer()
        message = query.message
        is_callback = True
        data = query.data
    else:
        message = update.message
        is_callback = False
        data = 'list_users_0' # Default start

    lang = context.user_data.get('lang', 'en')
    
    if is_callback:
        await query.edit_message_text("⏳ ...")
    else:
        # Send a placeholder message to be edited or just reply
        # If we reply, we get a new message bubble. That's fine.
        msg_placeholder = await message.reply_text("⏳ ...")

    try:
        page = int(data.split('_')[-1])
    except:
        page = 0
    limit = 10
    offset = page * limit
    
    client = get_client(context)
    users_data = await client.get_users(offset=offset, limit=limit)
    await client.close()
    
    if not users_data:
        text = get_text(lang, 'error_fetch')
        if is_callback:
            await query.edit_message_text(text)
        else:
            await msg_placeholder.edit_text(text)
        return
        
    users = users_data.get('users', [])
    total = users_data.get('total', 0)
    
    keyboard = []
    for user in users:
        status_icon = "🟢" if user.get('status') == 'active' else "🔴"
        keyboard.append([InlineKeyboardButton(f"{status_icon} {user['username']}", callback_data=f"user_detail_{user['username']}")])
    
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton(get_text(lang, 'prev'), callback_data=f"list_users_{page-1}"))
    if offset + limit < total:
        nav_buttons.append(InlineKeyboardButton(get_text(lang, 'next'), callback_data=f"list_users_{page+1}"))
        
    if nav_buttons:
        keyboard.append(nav_buttons)
        
    keyboard.append([InlineKeyboardButton(get_text(lang, 'back'), callback_data='main_menu')])
    
    text = f"{get_text(lang, 'user_list')} ({offset+1}-{min(offset+limit, total)} of {total})"
    
    if is_callback:
        await query.edit_message_text(text, 
                                      parse_mode='Markdown', 
                                      reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await msg_placeholder.edit_text(text, 
                                      parse_mode='Markdown', 
                                      reply_markup=InlineKeyboardMarkup(keyboard))

async def user_detail(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    lang = context.user_data.get('lang', 'en')
    username = query.data.split('_', 2)[-1]
    
    await query.edit_message_text("⏳ ...")

    client = get_client(context)
    user = await client.get_user(username)
    await client.close()
    
    if not user:
        await query.edit_message_text("User not found.")
        return
        
    usage = utils.format_bytes(user.get('used_traffic', 0))
    limit = utils.format_bytes(user.get('data_limit', 0)) if user.get('data_limit') else get_text(lang, 'unlimited')
    expire = utils.format_date(user.get('expire'))
    status = get_text(lang, 'status_active') if user.get('status') == 'active' else get_text(lang, 'status_disabled')
    
    msg = (
        f"👤 **User:** `{user['username']}`\n"
        f"**Status:** {status}\n"
        f"**Usage:** `{usage}` / `{limit}`\n"
        f"**Expires:** `{expire}`\n"
    )
    
    keyboard = [
        [InlineKeyboardButton("🔄 Renew (30d)", callback_data=f"renew_{username}"),
         InlineKeyboardButton("🗑️ Delete", callback_data=f"delete_confirm_{username}")],
        [InlineKeyboardButton("🔁 Reset Usage", callback_data=f"reset_{username}"),
         InlineKeyboardButton(get_text(lang, 'back'), callback_data='list_users_0')]
    ]
    
    await query.edit_message_text(msg, parse_mode='Markdown', reply_markup=InlineKeyboardMarkup(keyboard))

async def delete_user_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    lang = context.user_data.get('lang', 'en')
    username = query.data.split('_', 2)[-1]
    
    keyboard = [
        [InlineKeyboardButton("✅ Yes", callback_data=f"delete_do_{username}")],
        [InlineKeyboardButton("❌ No", callback_data=f"user_detail_{username}")]
    ]
    await query.edit_message_text(get_text(lang, 'confirm_delete', username=username), 
                                  parse_mode='Markdown', 
                                  reply_markup=InlineKeyboardMarkup(keyboard))

async def delete_user_do(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    lang = context.user_data.get('lang', 'en')
    username = query.data.split('_', 2)[-1]
    
    await query.edit_message_text("⏳ Deleting...")

    client = get_client(context)
    res = await client.delete_user(username)
    await client.close()
    
    if res:
        await query.edit_message_text(get_text(lang, 'deleted'), reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(get_text(lang, 'back'), callback_data='list_users_0')]]))
    else:
        await query.edit_message_text(get_text(lang, 'error_fetch'), reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(get_text(lang, 'back'), callback_data=f"user_detail_{username}")]]))

async def renew_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    lang = context.user_data.get('lang', 'en')
    username = query.data.split('_', 1)[-1]
    
    await query.edit_message_text("⏳ Renewing...")

    client = get_client(context)
    res = await client.renew_user(username, days=30)
    await client.close()
    
    if res:
        await query.edit_message_text(get_text(lang, 'renewed'), reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(get_text(lang, 'back'), callback_data=f"user_detail_{username}")]]))
    else:
        await query.edit_message_text(get_text(lang, 'error_fetch'))

async def reset_usage(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    lang = context.user_data.get('lang', 'en')
    username = query.data.split('_', 1)[-1]
    
    await query.edit_message_text("⏳ Resetting...")

    client = get_client(context)
    res = await client.reset_user_usage(username)
    await client.close()
    
    if res:
        await query.edit_message_text(get_text(lang, 'reset'), reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(get_text(lang, 'back'), callback_data=f"user_detail_{username}")]]))
    else:
        await query.edit_message_text(get_text(lang, 'error_fetch'))

# --- Create User (Buy Panel) ---

async def create_user_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Triggered by Reply Button (Message) or Callback (if any)
    if update.callback_query:
        await update.callback_query.answer()
        message = update.callback_query.message
    else:
        message = update.message
        
    lang = context.user_data.get('lang', 'en')
    # Send new message with Cancel keyboard
    await message.reply_text(get_text(lang, 'enter_new_username'), reply_markup=get_cancel_keyboard(lang))
    return CREATE_USER

async def create_user_username(update: Update, context: ContextTypes.DEFAULT_TYPE):
    username = update.message.text.strip()
    # Check for cancel is done by fallback, but good to have explicit check if needed.
    # Fallback handles it.
    
    context.user_data['new_username'] = username
    lang = context.user_data.get('lang', 'en')
    await update.message.reply_text(f"✅ Username: `{username}`\n\n{get_text(lang, 'enter_limit')}", parse_mode='Markdown')
    return CREATE_LIMIT

async def create_user_limit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = context.user_data.get('lang', 'en')
    try:
        limit = float(update.message.text.strip())
        context.user_data['new_limit'] = int(limit * 1024 * 1024 * 1024)
        await update.message.reply_text(f"✅ Limit Set.\n\n{get_text(lang, 'enter_expiry')}")
        return CREATE_EXPIRE
    except ValueError:
        await update.message.reply_text("❌ Invalid number.")
        return CREATE_LIMIT

async def create_user_expire(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = context.user_data.get('lang', 'en')
    try:
        days = int(update.message.text.strip())
        import time
        if days > 0:
            expire_timestamp = int(time.time()) + (days * 24 * 60 * 60)
        else:
            expire_timestamp = 0
            
        username = context.user_data['new_username']
        limit = context.user_data['new_limit']
        
        # Show loading
        await update.message.reply_chat_action(ChatAction.TYPING)
        loading_msg = await update.message.reply_text("⏳ Creating user...")
        
        client = get_client(context)
        result = await client.create_user(username, data_limit=limit, expire=expire_timestamp)
        await client.close()
        
        try:
            await loading_msg.delete()
        except:
            pass
        
        if result:
            msg = get_text(lang, 'user_created', username=username)
            if 'subscription_url' in result:
                msg += f"\n\n🔗 {result['subscription_url']}"
            await update.message.reply_text(msg, parse_mode='Markdown', reply_markup=get_main_menu_keyboard(lang))
        else:
            await update.message.reply_text(get_text(lang, 'error_fetch'), reply_markup=get_main_menu_keyboard(lang))
            
        return ConversationHandler.END
        
    except ValueError:
        await update.message.reply_text("❌ Invalid number.")
        return CREATE_EXPIRE

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = context.user_data.get('lang', 'en')
    # If cancelled, show main menu if logged in, or start if not.
    if context.user_data.get('token'):
        await update.message.reply_text("❌ Cancelled.", reply_markup=get_main_menu_keyboard(lang))
    else:
        await update.message.reply_text("❌ Cancelled.", reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END

def main():
    if not config.BOT_TOKEN:
        print("Error: BOT_TOKEN not set.")
        return

    persistence = PicklePersistence(filepath='bot_persistence')
    application = ApplicationBuilder().token(config.BOT_TOKEN).persistence(persistence).build()

    # Handlers
    # application.add_handler(CommandHandler('start', start)) # Removed because it's in global_conv
    # application.add_handler(CallbackQueryHandler(set_language, pattern='^lang_')) # Removed because it's in global_conv
    
    # Regex filters for menu buttons
    def filter_text(key):
        return filters.Regex(f"^({get_text('en', key)}|{get_text('fa', key)})$")

    # Login Conversation (Triggered by button/flow, but we use a specialized logic to capture inputs)
    # Actually, we need to detect when user is in login flow.
    # Let's wrap login in a ConversationHandler.
    # Note: prompt_login returns LOGIN_USER.
    
    # We need to handle "Cancel" in global_conv as well
    cancel_filter = filter_text('cancel')

    global_conv = ConversationHandler(
        entry_points=[CommandHandler('start', start)],
        states={
            SELECT_LANG: [CallbackQueryHandler(set_language, pattern='^lang_')],
            LOGIN_USER: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~cancel_filter, login_username)],
            LOGIN_PASS: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~cancel_filter, login_password)],
        },
        fallbacks=[CommandHandler('cancel', cancel), MessageHandler(cancel_filter, cancel)],
        per_user=True,
        name="global_conv",
        persistent=True
    )
    
    # Create User Conv
    create_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(create_user_start, pattern='^create_user_start$'),
            MessageHandler(filter_text('btn_buy'), create_user_start)
        ],
        states={
            CREATE_USER: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~cancel_filter, create_user_username)],
            CREATE_LIMIT: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~cancel_filter, create_user_limit)],
            CREATE_EXPIRE: [MessageHandler(filters.TEXT & ~filters.COMMAND & ~cancel_filter, create_user_expire)],
        },
        fallbacks=[CommandHandler('cancel', cancel), MessageHandler(cancel_filter, cancel)],
        name="create_conv",
        persistent=True
    )

    application.add_handler(create_conv)
    application.add_handler(global_conv) # This handles Start -> Login
    
    # Menu Handlers (Message)
    application.add_handler(MessageHandler(filter_text('btn_manage'), list_users))
    application.add_handler(MessageHandler(filter_text('btn_profile'), my_profile))
    application.add_handler(MessageHandler(filter_text('btn_system'), system_status))
    application.add_handler(MessageHandler(filter_text('btn_logout'), logout))

    # Callbacks for menus
    application.add_handler(CallbackQueryHandler(show_main_menu_callback, pattern='^main_menu$'))
    application.add_handler(CallbackQueryHandler(system_status, pattern='^system_status$'))
    application.add_handler(CallbackQueryHandler(list_users, pattern='^list_users_'))
    application.add_handler(CallbackQueryHandler(user_detail, pattern='^user_detail_'))
    application.add_handler(CallbackQueryHandler(delete_user_confirm, pattern='^delete_confirm_'))
    application.add_handler(CallbackQueryHandler(delete_user_do, pattern='^delete_do_'))
    application.add_handler(CallbackQueryHandler(renew_user, pattern='^renew_'))
    application.add_handler(CallbackQueryHandler(reset_usage, pattern='^reset_'))
    application.add_handler(CallbackQueryHandler(logout, pattern='^logout$'))
    application.add_handler(CallbackQueryHandler(my_profile, pattern='^profile$'))
    
    # Add prompt_login_callback handler if needed outside conv?
    # It's called manually or via start.
    # But if we want to allow login via callback (e.g. from some other place), we might need it.
    # For now, it's fine.

    print("Bot is polling...")
    application.run_polling()

if __name__ == '__main__':
    main()
