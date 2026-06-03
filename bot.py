import gspread
from google.oauth2.service_account import Credentials
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
from datetime import datetime

BOT_TOKEN = "8964447496:AAE5sFt2ciiyouTMv6hqbcASy4gzwjzV6Bs"
SHEET_NAME = "CommissionBot"
JSON_FILE = "static-battery-498207-u8-3d48696188dd.json"
SUPPORT_USERNAME = "@asooo5_8"

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]

creds = Credentials.from_service_account_file(JSON_FILE, scopes=SCOPES)
client = gspread.authorize(creds)

spreadsheet = client.open(SHEET_NAME)
current_sheet = spreadsheet.worksheet("commissions_current")
settings_sheet = spreadsheet.worksheet("settings")
admins_sheet = spreadsheet.worksheet("admins")

FIELDS = {
    "Maintenance_Commission": "💰 عمولات الصيانة",
    "Virtual_Internal_Commission": "💰 عمولات الفيرجوال الداخلي",
    "Virtual_External_Commission": "💰 عمولات الفيرجوال الخارجي",
    "Online_Commission": "💰 عمولات الاونلاين",
    "Offers_Commission": "💰 عمولات العروض",
    "New_Users": "🎁 مكافأة المشتركين الجدد",
    "Installation_Deductions": "⚠️ غرامات التنصيب",
    "Maintenance_Deductions": "⚠️ غرامات الصيانة"
}


def get_rows():
    return current_sheet.get_all_records()


def find_user_by_chat_id(chat_id):
    for index, row in enumerate(get_rows(), start=2):
        if str(row.get("ChatID", "")).strip() == str(chat_id):
            return index, row
    return None, None


def find_user_by_name(name):
    for index, row in enumerate(get_rows(), start=2):
        if str(row.get("Name", "")).strip() == name.strip():
            return index, row
    return None, None


def is_admin(chat_id):
    admins = admins_sheet.col_values(1)[1:]
    return str(chat_id) in [str(x).strip() for x in admins]


def has_commissions(user):
    for field in FIELDS:
        if str(user.get(field, "")).strip() != "":
            return True
    return False


def main_menu():
    keyboard = []
    for field, title in FIELDS.items():
        keyboard.append([InlineKeyboardButton(title, callback_data=f"user_field:{field}")])

    keyboard.append([InlineKeyboardButton("📋 عرض الكل", callback_data="show_all")])
    keyboard.append([InlineKeyboardButton("💬 الدعم الفني", callback_data="support")])
    return InlineKeyboardMarkup(keyboard)


def admin_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 رسالة جماعية", callback_data="admin_broadcast")],
        [InlineKeyboardButton("✏️ تعديل مستخدم", callback_data="admin_edit_user_by_name")],
        [InlineKeyboardButton("🗂 إنشاء شهر جديد", callback_data="admin_newmonth")],
        [InlineKeyboardButton("👥 عدد العملاء", callback_data="admin_users")]
    ])


def edit_fields_menu(row_index):
    keyboard = []
    for field, title in FIELDS.items():
        keyboard.append([InlineKeyboardButton(title, callback_data=f"edit_field:{row_index}:{field}")])

    keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")])
    return InlineKeyboardMarkup(keyboard)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id

    if is_admin(chat_id):
        await update.message.reply_text("👑 لوحة تحكم الأدمن", reply_markup=admin_menu())
        return

    row_index, user = find_user_by_chat_id(chat_id)

    if user:
        if not has_commissions(user):
            await update.message.reply_text("⏳ لم يتم صرف عمولات هذا الشهر بعد.")
            return

        await update.message.reply_text(
            f"👋 أهلاً {user['Name']}\n\nيرجى الاختيار من القائمة أدناه:",
            reply_markup=main_menu()
        )
        return

    context.user_data["waiting_for_name"] = True
    await update.message.reply_text("السلام عليكم\nيرجى إدخال اسمك الثلاثي")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    chat_id = update.effective_chat.id

    if context.user_data.get("waiting_for_edit_name"):
        if not is_admin(chat_id):
            return

        row_index, user = find_user_by_name(text)

        if not user:
            await update.message.reply_text(
                "❌ المستخدم غير موجود بالشيت\n\nاكتب الاسم مرة ثانية أو اضغط /start للإلغاء."
            )
            return

        context.user_data["waiting_for_edit_name"] = False
        context.user_data["edit_row_index"] = row_index
        context.user_data["edit_user_name"] = user["Name"]

        await update.message.reply_text(
            f"👤 المستخدم:\n{user['Name']}\n\nاختار الحقل الذي تريد تعديله:",
            reply_markup=edit_fields_menu(row_index)
        )
        return

    if context.user_data.get("waiting_for_edit_value"):
        if not is_admin(chat_id):
            return

        row_index = context.user_data.get("edit_row_index")
        field = context.user_data.get("edit_field")
        name = context.user_data.get("edit_user_name", "المستخدم")

        headers = current_sheet.row_values(1)
        column_index = headers.index(field) + 1

        current_sheet.update_cell(row_index, column_index, text)

        context.user_data["waiting_for_edit_value"] = False
        context.user_data.pop("edit_row_index", None)
        context.user_data.pop("edit_field", None)
        context.user_data.pop("edit_user_name", None)

        await update.message.reply_text(
            f"✅ تم تحديث بيانات {name}\n\n{FIELDS[field]}\n{text}",
            reply_markup=admin_menu()
        )
        return

    if context.user_data.get("waiting_for_name"):
        existing_index, existing_user = find_user_by_chat_id(chat_id)

        if existing_user:
            await update.message.reply_text("✅ حسابك مسجل مسبقاً")
            context.user_data["waiting_for_name"] = False
            return

        row_index, user = find_user_by_name(text)

        if not user:
            await update.message.reply_text("❌ الاسم غير موجود بالشيت")
            return

        current_sheet.update_cell(row_index, 10, chat_id)
        context.user_data["waiting_for_name"] = False

        await update.message.reply_text(
            f"✅ أهلاً {user['Name']}",
            reply_markup=main_menu()
        )
        return

    await update.message.reply_text("اكتب /start")


async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    chat_id = query.message.chat_id
    data = query.data

    if data == "admin_back":
        context.user_data["waiting_for_edit_name"] = False
        context.user_data["waiting_for_edit_value"] = False
        await query.edit_message_text("👑 لوحة تحكم الأدمن", reply_markup=admin_menu())
        return

    if data == "admin_users":
        count = 0
        for user in get_rows():
            if str(user.get("ChatID", "")).strip() != "":
                count += 1

        await query.edit_message_text(
            f"👥 عدد العملاء المسجلين:\n{count}",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]])
        )
        return

    if data == "admin_broadcast":
        await query.edit_message_text(
            "📢 لإرسال رسالة جماعية اكتب:\n\n/broadcast نص الرسالة",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]])
        )
        return

    if data == "admin_newmonth":
        await query.edit_message_text(
            "🗂 لإنشاء شهر جديد اكتب:\n\n/newmonth",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]])
        )
        return

    if data == "admin_edit_user_by_name":
        context.user_data["waiting_for_edit_name"] = True
        context.user_data["waiting_for_edit_value"] = False

        await query.edit_message_text(
            "✏️ اكتب اسم المستخدم الذي تريد تعديله بالضبط مثل الشيت:"
        )
        return

    if data.startswith("edit_field:"):
        parts = data.split(":")
        row_index = int(parts[1])
        field = parts[2]

        context.user_data["waiting_for_edit_value"] = True
        context.user_data["edit_row_index"] = row_index
        context.user_data["edit_field"] = field

        name = current_sheet.cell(row_index, 1).value
        context.user_data["edit_user_name"] = name

        old_value = current_sheet.cell(row_index, current_sheet.row_values(1).index(field) + 1).value
        if old_value is None:
            old_value = "0"

        await query.edit_message_text(
            f"👤 {name}\n\n✏️ {FIELDS[field]}\n\nالقيمة الحالية:\n{old_value}\n\nاكتب الرقم الجديد برسالة عادية:"
        )
        return

    row_index, user = find_user_by_chat_id(chat_id)

    if not user:
        await query.edit_message_text("❌ يرجى استخدام /start")
        return

    if data == "support":
        await query.edit_message_text(
            f"💬 الدعم الفني:\n{SUPPORT_USERNAME}",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="back")]])
        )
        return

    if data == "show_all":
        text = f"📋 بيانات {user['Name']}\n\n"

        for field, title in FIELDS.items():
            value = user.get(field, "")
            if value == "":
                value = "0"
            text += f"{title}\n{value}\n\n"

        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="back")]])
        )
        return

    if data == "back":
        await query.edit_message_text(
            f"👋 أهلاً {user['Name']}\n\nيرجى الاختيار من القائمة أدناه:",
            reply_markup=main_menu()
        )
        return

    if data.startswith("user_field:"):
        field = data.split(":")[1]
        title = FIELDS[field]
        value = user.get(field, "")

        if value == "":
            value = "0"

        await query.edit_message_text(
            f"{title}\n\n{value}",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="back")]])
        )
        return


async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"🆔 Chat ID:\n{update.effective_chat.id}")


async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_chat.id):
        return

    await update.message.reply_text("👑 لوحة تحكم الأدمن", reply_markup=admin_menu())


async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_chat.id):
        return

    text = update.message.text.replace("/broadcast", "").strip()

    if text == "":
        await update.message.reply_text("❌ اكتب الرسالة")
        return

    sent = 0

    for user in get_rows():
        uid = str(user.get("ChatID", "")).strip()

        if uid:
            try:
                await context.bot.send_message(
                    chat_id=int(uid),
                    text=f"📢 إشعار الإدارة\n\n{text}"
                )
                sent += 1
            except:
                pass

    await update.message.reply_text(f"✅ تم الإرسال إلى {sent} مستخدم")


async def newmonth(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_chat.id):
        return

    current_month = settings_sheet.acell("B2").value
    archive_name = f"ارشيف_{current_month}"

    current_data = current_sheet.get_all_values()

    archive_sheet = spreadsheet.add_worksheet(
        title=archive_name,
        rows="1000",
        cols="20"
    )

    archive_sheet.update(range_name="A1", values=current_data)

    rows = get_rows()

    new_data = [[
        "Name",
        "Maintenance_Commission",
        "Virtual_Internal_Commission",
        "Virtual_External_Commission",
        "Online_Commission",
        "Offers_Commission",
        "New_Users",
        "Installation_Deductions",
        "Maintenance_Deductions",
        "ChatID"
    ]]

    for row in rows:
        new_data.append([
            row["Name"],
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            row["ChatID"]
        ])

    current_sheet.clear()
    current_sheet.update(range_name="A1", values=new_data)

    now = datetime.now()
    new_month = now.month + 1
    new_year = now.year

    if new_month > 12:
        new_month = 1
        new_year += 1

    settings_sheet.update("B2", f"{new_year}-{str(new_month).zfill(2)}")

    await update.message.reply_text(f"✅ تم إنشاء {archive_name}")


app = ApplicationBuilder().token(BOT_TOKEN).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("myid", myid))
app.add_handler(CommandHandler("admin", admin))
app.add_handler(CommandHandler("broadcast", broadcast))
app.add_handler(CommandHandler("newmonth", newmonth))

app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
app.add_handler(CallbackQueryHandler(buttons))

print("Bot is running...")
app.run_polling()