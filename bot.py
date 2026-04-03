import os
os.system("pip install requests")
os.system("pip install pyTelegramBot")
import json
import time
import random
import string
import requests
from datetime import datetime
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

# ================= الإعدادات =================
BOT_TOKEN = "8796584130:AAENwmzU_EQ_ZmvRC419mTtL-NZu0dnV4g4"
ADMIN_ID = 7628323911
CHANNEL_USERNAME = "@Sharks_Lab_Net"
DB_FILE = "twist_bot_data.json"

bot = telebot.TeleBot(BOT_TOKEN)

# ================= قاعدة البيانات JSON =================
def load_db():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                # ضمان وجود قوائم الموافقة والقنوات
                if "approved" not in data: data["approved"] = []
                if "pending" not in data: data["pending"] = []
                if "channels" not in data: data["channels"] = []
                return data
        except Exception:
            pass
    return {"users": {}, "stats": {"total_redeemed_mb": 0}, "approved": [], "pending": [], "channels": []}

def save_db(data):
    with open(DB_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

db = load_db()

# ================= إعدادات Twist API =================
class Config:
    REQUEST_TIMEOUT = 15
    MIN_BALANCE_FOR_REDEEM = 100

def get_base_headers() -> dict:
    ip = f"102.62.{random.randint(1,255)}.{random.randint(1,255)}"
    return {
        "user-agent": "Dart/3.7 (dart:io)",
        "app_version": "10.10.45",
        "appversion": "10.10.45",
        "channel": "mobileapp",
        "content-type": "application/json",
        "platform": "android",
        "accept": "application/json",
        "accept-language": "ar",
        "host": "api.twistmena.com",
        "device_id": f"AP3A.240905.015.{random.randint(100,999)}",
        "X-Forwarded-For": ip,
        "X-Real-IP": ip,
        "customer-ip": ip
    }

# ================= دوال Twist API =================
def api_send_otp(user_id, phone):
    headers = get_base_headers()
    try:
        r = requests.post(
            "https://api.twistmena.com/music/Dlogin/sendCode",
            headers=headers,
            json={"dial": phone},
            timeout=Config.REQUEST_TIMEOUT
        )
        if r.status_code == 200:
            uid = str(user_id)
            if uid not in db["users"]:
                db["users"][uid] = {"redeemed_mb": 0}
            db["users"][uid]["phone"] = phone
            db["users"][uid]["otp_headers"] = headers
            save_db(db)
            return True, "✅ تم إرسال الكود بنجاح."
        return False, f"❌ فشل إرسال الكود: {r.text[:50]}"
    except Exception as e:
        return False, f"❌ خطأ في الاتصال: {e}"

def api_verify_otp(user_id, code):
    uid = str(user_id)
    user_data = db["users"].get(uid)
    if not user_data or "otp_headers" not in user_data:
        return False, "❌ لا توجد جلسة تسجيل دخول نشطة."
    
    try:
        r = requests.post(
            "https://api.twistmena.com/music/Dlogin/verify",
            headers=user_data["otp_headers"],
            json={"dial": user_data["phone"], "verifyCode": code, "socialServiceName": "", "socialServiceToken": ""},
            timeout=Config.REQUEST_TIMEOUT
        )
        if r.status_code == 200:
            data = r.json()
            token = (data.get('token') or data.get('authorization') or r.headers.get('authorization', '')).replace('Bearer ', '')
            if token:
                auth_headers = user_data["otp_headers"].copy()
                auth_headers['authorization'] = 'Bearer ' + token
                auth_headers['access-token'] = data.get('accessToken', '')
                
                db["users"][uid]["headers"] = auth_headers
                db["users"][uid]["token"] = token
                save_db(db)
                return True, "✅ تم تسجيل الدخول بنجاح!"
        return False, "❌ الكود غير صحيح أو انتهت صلاحيته."
    except Exception as e:
        return False, f"❌ خطأ: {e}"

def api_get_balance(user_id):
    uid = str(user_id)
    headers = db["users"].get(uid, {}).get("headers")
    if not headers:
        return None
    try:
        r = requests.get('https://api.twistmena.com/music/user/loyalty/balance/details', headers=headers, timeout=Config.REQUEST_TIMEOUT)
        if r.status_code == 200:
            return int(r.json().get('balance', 0))
    except:
        pass
    return None

def api_complete_tasks(user_id):
    uid = str(user_id)
    headers = db["users"].get(uid, {}).get("headers")
    if not headers:
        return 0
    completed = 0
    try:
        r = requests.get("https://api.twistmena.com/music/user/loyalty/achievements/v2", headers=headers, timeout=Config.REQUEST_TIMEOUT)
        if r.status_code == 200:
            for category in r.json().get('badges', []):
                for task in category.get('badges', []):
                    if not task.get('rewarded'):
                        res = requests.post(f"https://api.twistmena.com/music/loyalty/action/{task.get('id')}", headers=headers, timeout=5)
                        if res.status_code == 200:
                            completed += 1
                        time.sleep(0.5)
    except:
        pass
    return completed

def api_redeem(user_id, package_id, units_val):
    uid = str(user_id)
    headers = db["users"].get(uid, {}).get("headers")
    if not headers:
        return False, "❌ التوكن غير صالح، يرجى تسجيل الدخول مجدداً."
    
    try:
        r = requests.post(f"https://api.twistmena.com/music/loyalty/redeem/{package_id}", headers=headers, timeout=Config.REQUEST_TIMEOUT)
        if r.status_code == 200:
            db["users"][uid]["redeemed_mb"] = db["users"][uid].get("redeemed_mb", 0) + units_val
            db["stats"]["total_redeemed_mb"] += units_val
            save_db(db)
            return True, f"✅ تم سحب {units_val} وحدة بنجاح!"
        
        err_msg = r.json().get('message', 'فشل السحب') if r.status_code != 500 else "خطأ في السيرفر"
        return False, f"❌ {err_msg}. حاول مجدداً."
    except Exception as e:
        return False, f"❌ خطأ: {e}"

def api_delete_account(user_id):
    uid = str(user_id)
    headers = db["users"].get(uid, {}).get("headers")
    if not headers:
        return False
    try:
        r = requests.delete("https://api.twistmena.com/music/user/deleteAccount", headers=headers, timeout=Config.REQUEST_TIMEOUT)
        if r.status_code in (200, 204):
            db["users"][uid].pop("headers", None)
            save_db(db)
            return True
    except:
        pass
    return False

# ================= فحص الاشتراك =================
def check_subscription(user_id):
    channels = [CHANNEL_USERNAME] + db.get("channels", [])
    for ch in channels:
        try:
            member = bot.get_chat_member(ch, user_id)
            if member.status in ['left', 'kicked']:
                return False
        except Exception:
            # إذا تعذر الفحص بسبب صلاحيات البوت في القناة، يتم تجاوزها
            continue
    return True

def require_subscription(func):
    def wrapper(message, *args, **kwargs):
        user_id = message.from_user.id if hasattr(message, 'from_user') else message.message.chat.id
        if not check_subscription(user_id):
            markup = InlineKeyboardMarkup()
            # عرض رابط القناة الأساسية
            markup.add(InlineKeyboardButton("✅ اشترك في القناة الأساسية", url=f"https://t.me/{CHANNEL_USERNAME.replace('@', '')}"))
            msg_obj = message.message if hasattr(message, 'message') else message
            bot.send_message(msg_obj.chat.id, "⚠️ عذراً، يجب عليك الاشتراك في قنوات السورس أولاً لتتمكن من استخدام البوت.", reply_markup=markup)
            return
        return func(message, *args, **kwargs)
    return wrapper

# ================= حفظ بيانات المستخدم =================
def ensure_user_saved(user):
    uid = str(user.id)
    if uid not in db["users"]:
        db["users"][uid] = {"redeemed_mb": 0}
    # تنظيف اليوزر لتجنب مشاكل علامات الـ HTML
    user_name = user.username or "بدون_يوزر"
    db["users"][uid]["username"] = user_name.replace('<', '&lt;').replace('>', '&gt;')
    save_db(db)

# ================= واجهة البوت =================
def main_menu(chat_id):
    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(
        InlineKeyboardButton("🔐 تسجيل الدخول", callback_data="login"),
        InlineKeyboardButton("💰 عرض الرصيد", callback_data="balance"),
        InlineKeyboardButton("📋 إنجاز المهام", callback_data="tasks"),
        InlineKeyboardButton("🎁 سحب الوحدات", callback_data="redeem"),
        InlineKeyboardButton("🗑️ حذف الحساب", callback_data="delete")
    )
    bot.send_message(chat_id, "🦈 <b>نظام تويست المتكامل | Shark Lab</b>\n\nاختر من القائمة أدناه:", reply_markup=markup, parse_mode="HTML")

@bot.message_handler(commands=['start'])
@require_subscription
def start_cmd(message):
    user = message.from_user
    user_id = user.id
    ensure_user_saved(user)

    if user_id == ADMIN_ID or user_id in db.get("approved", []):
        main_menu(message.chat.id)
    elif user_id in db.get("pending", []):
        bot.reply_to(message, "⏳ طلبك قيد المراجعة من قبل الإدارة. يرجى الانتظار.")
    else:
        db["pending"].append(user_id)
        save_db(db)
        bot.reply_to(message, "⏳ مرحباً بك! تم إرسال طلبك للإدارة، يرجى الانتظار حتى يتم الموافقة عليك لتتمكن من استخدام البوت.")
        
        # إرسال إشعار للأدمن
        markup = InlineKeyboardMarkup()
        markup.add(
            InlineKeyboardButton("✅ موافقة", callback_data=f"approve_{user_id}"),
            InlineKeyboardButton("❌ رفض", callback_data=f"reject_{user_id}")
        )
        username_text = f"@{user.username}" if user.username else "بدون يوزر"
        admin_msg = f"👤 مستخدم جديد يطلب الصلاحية:\n\nيوزر: {username_text}\nأيدي: <code>{user_id}</code>"
        bot.send_message(ADMIN_ID, admin_msg, reply_markup=markup, parse_mode="HTML")

# ================= أوامر الإدارة الجديدة =================
@bot.message_handler(commands=['addch'])
def add_channel_cmd(message):
    if message.from_user.id != ADMIN_ID: return
    text = message.text.split()
    if len(text) < 2:
        bot.reply_to(message, "⚠️ يرجى إرسال الأمر مع معرف القناة، مثال:\n<code>/addch @channeluser</code>", parse_mode="HTML")
        return
    ch = text[1]
    if not ch.startswith('@'):
        bot.reply_to(message, "⚠️ يجب أن يبدأ المعرف بـ @")
        return
    if ch == CHANNEL_USERNAME or ch in db.get("channels", []):
        bot.reply_to(message, "⚠️ هذه القناة مضافة بالفعل.")
        return
    
    db["channels"].append(ch)
    save_db(db)
    bot.reply_to(message, f"✅ تم إضافة القناة {ch} بنجاح إلى قنوات الاشتراك الإجباري.")

@bot.message_handler(commands=['delch'])
def del_channel_cmd(message):
    if message.from_user.id != ADMIN_ID: return
    text = message.text.split()
    if len(text) < 2:
        bot.reply_to(message, "⚠️ يرجى إرسال الأمر مع معرف القناة، مثال:\n<code>/delch @channeluser</code>", parse_mode="HTML")
        return
    ch = text[1]
    
    if ch == CHANNEL_USERNAME:
        bot.reply_to(message, "⛔ هذه القناة افتراضية ولا يمكن حذفها.")
        return
    if "channels" not in db or ch not in db["channels"]:
        bot.reply_to(message, "⚠️ هذه القناة غير موجودة في القائمة.")
        return
        
    db["channels"].remove(ch)
    save_db(db)
    bot.reply_to(message, f"✅ تم إزالة القناة {ch} من قنوات الاشتراك الإجباري.")

@bot.message_handler(commands=['users'])
def users_cmd(message):
    if message.from_user.id != ADMIN_ID: return
    users = db.get("users", {})
    if not users:
        bot.reply_to(message, "لا يوجد مستخدمين بعد.")
        return
        
    bot.reply_to(message, "📋 <b>جاري جلب قائمة المستخدمين...</b>", parse_mode="HTML")
    
    for uid, data in users.items():
        uid_int = int(uid)
        if uid_int == ADMIN_ID:
            continue  # تخطي الأدمن نفسه
            
        username = data.get("username", "بدون_يوزر")
        is_approved = uid_int in db.get("approved", [])
        
        markup = InlineKeyboardMarkup()
        if is_approved:
            markup.add(InlineKeyboardButton("❌ إزالة الصلاحية", callback_data=f"perms_revoke_{uid}"))
        else:
            markup.add(InlineKeyboardButton("✅ إضافة صلاحية", callback_data=f"perms_grant_{uid}"))
            
        bot.send_message(message.chat.id, f"👤 المستخدم: @{username}\n🆔 الآيدي: <code>{uid}</code>", reply_markup=markup, parse_mode="HTML")

@bot.message_handler(commands=['status'])
def status_cmd(message):
    if message.from_user.id != ADMIN_ID:
        bot.reply_to(message, "⛔ هذا الأمر مخصص للإدارة فقط.")
        return
    
    total_users = len(db.get("users", {}))
    total_mb = db.get("stats", {}).get("total_redeemed_mb", 0)
    
    msg = f"📊 <b>إحصائيات البوت</b>\n\n"
    msg += f"👥 إجمالي المستخدمين: <code>{total_users}</code>\n"
    msg += f"🔥 الميجات المسحوبة (الكل): <code>{total_mb} MB</code>"
    
    bot.reply_to(message, msg, parse_mode="HTML")

@bot.message_handler(commands=['admin'])
def admin_cmd(message):
    if message.from_user.id != ADMIN_ID:
        bot.reply_to(message, "⛔ هذا الأمر مخصص للإدارة فقط.")
        return
    
    total_users = len(db["users"])
    total_mb = db["stats"]["total_redeemed_mb"]
    
    msg = f"📊 <b>إحصائيات البوت (الإدارة)</b>\n\n"
    msg += f"👥 إجمالي المستخدمين: <code>{total_users}</code>\n"
    msg += f"🔥 الميجات المسحوبة (الكل): <code>{total_mb} MB</code>\n\n"
    msg += "📋 <b>قائمة المستخدمين في قاعدة البيانات:</b>\n"
    
    for uid, data in db["users"].items():
        username = data.get("username", "بدون_يوزر")
        status = "✅" if int(uid) in db.get("approved", []) else "⏳"
        if int(uid) == ADMIN_ID: status = "👑"
        msg += f"{status} | ID: <code>{uid}</code> | @{username}\n"
    
    if len(msg) > 4000:
        file_path = "users_list.txt"
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(msg)
        with open(file_path, "rb") as f:
            bot.send_document(message.chat.id, f, caption="📂 قائمة المستخدمين طويلة جداً، تم إرسالها كملف.")
        os.remove(file_path)
    else:
        bot.reply_to(message, msg, parse_mode="HTML")

# ================= أزرار الإدارة والتحكم في الصلاحيات =================
@bot.callback_query_handler(func=lambda call: call.data.startswith('perms_'))
def perms_callback(call):
    if call.from_user.id != ADMIN_ID:
        return
        
    parts = call.data.split('_')
    action = parts[1]
    uid_str = parts[2]
    uid = int(uid_str)
    
    if action == "grant":
        if uid not in db.get("approved", []):
            db["approved"].append(uid)
        if uid in db.get("pending", []):
            db["pending"].remove(uid)
        save_db(db)
        
        # تحديث أزرار الرسالة نفسها دون إرسال رسالة جديدة
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("❌ إزالة الصلاحية", callback_data=f"perms_revoke_{uid_str}"))
        bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)
        bot.answer_callback_query(call.id, "✅ تم منح الصلاحية بنجاح.")
        try:
            bot.send_message(uid, "✅ تمت الموافقة على طلبك من قبل الإدارة! أرسل /start للبدء.")
        except:
            pass
            
    elif action == "revoke":
        if uid in db.get("approved", []):
            db["approved"].remove(uid)
        save_db(db)
        
        # تحديث أزرار الرسالة
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("✅ إضافة صلاحية", callback_data=f"perms_grant_{uid_str}"))
        bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)
        bot.answer_callback_query(call.id, "❌ تم إزالة الصلاحية.")

@bot.callback_query_handler(func=lambda call: call.data.startswith(('approve_', 'reject_')))
def admin_approval_callback(call):
    if call.from_user.id != ADMIN_ID:
        return
    
    action, uid_str = call.data.split('_')
    uid = int(uid_str)
    
    if action == "approve":
        if uid not in db.get("approved", []):
            db["approved"].append(uid)
        if uid in db.get("pending", []):
            db["pending"].remove(uid)
        save_db(db)
        
        bot.edit_message_text(f"✅ تم الموافقة على المستخدم: <code>{uid}</code>", call.message.chat.id, call.message.message_id, parse_mode="HTML")
        try:
            bot.send_message(uid, "✅ تمت الموافقة على طلبك من قبل الإدارة! أرسل /start للبدء.")
        except:
            pass
            
    elif action == "reject":
        if uid in db.get("pending", []):
            db["pending"].remove(uid)
        save_db(db)
        bot.edit_message_text(f"❌ تم رفض المستخدم: <code>{uid}</code>", call.message.chat.id, call.message.message_id, parse_mode="HTML")

# ================= أزرار البوت الأساسية =================
@bot.callback_query_handler(func=lambda call: not call.data.startswith(('approve_', 'reject_', 'perms_')))
@require_subscription
def callback_handler(call):
    chat_id = call.message.chat.id
    user_id = call.from_user.id
    req = call.data

    # التحقق من الموافقة قبل أي إجراء
    if user_id != ADMIN_ID and user_id not in db.get("approved", []):
        bot.answer_callback_query(call.id, "⛔ حسابك لم يتم الموافقة عليه بعد من الإدارة.", show_alert=True)
        return

    if req == "login":
        msg = bot.send_message(chat_id, "📱 أرسل رقم الهاتف (مثال: 01012345678):")
        bot.register_next_step_handler(msg, process_phone_step)
        
    elif req == "balance":
        bal = api_get_balance(user_id)
        if bal is not None:
            bot.send_message(chat_id, f"💰 رصيدك الحالي: <b>{bal}</b> كوينز", parse_mode="HTML")
        else:
            bot.send_message(chat_id, "❌ لم تقم بتسجيل الدخول أو التوكن منتهي.")
            
    elif req == "tasks":
        bot.send_message(chat_id, "⏳ جاري إنجاز المهام، يرجى الانتظار قليلاً...")
        bal_before = api_get_balance(user_id) or 0
        tasks_done = api_complete_tasks(user_id)
        bal_after = api_get_balance(user_id) or 0
        bot.send_message(chat_id, f"✅ تم إنجاز {tasks_done} مهمة.\n🪙 الكوينز المكتسبة: +{bal_after - bal_before}\n💰 الرصيد الحالي: {bal_after}")
        
    elif req == "redeem":
        bal = api_get_balance(user_id)
        if bal is None:
            bot.send_message(chat_id, "❌ لم تقم بتسجيل الدخول.")
            return
        if bal < Config.MIN_BALANCE_FOR_REDEEM:
            bot.send_message(chat_id, f"⚠️ رصيدك ({bal} كوينز) غير كافٍ للسحب.")
            return
            
        markup = InlineKeyboardMarkup(row_width=1)
        markup.add(
            InlineKeyboardButton("50 وحدة (100 كوينز)", callback_data="rdm:EAND_50_UNITS_ID_9:50"),
            InlineKeyboardButton("100 وحدة (200 كوينز)", callback_data="rdm:EAND_100_UNITS_ID_10:100"),
            InlineKeyboardButton("150 وحدة (300 كوينز)", callback_data="rdm:EAND_150_UNITS_ID_11:150"),
            InlineKeyboardButton("300 وحدة (600 كوينز)", callback_data="rdm:EAND_300_UNITS_ID_12:300")
        )
        bot.send_message(chat_id, "🎁 اختر باقة السحب:", reply_markup=markup)
        
    elif req.startswith("rdm:"):
        parts = req.split(":")
        package_id = parts[1]
        units_val = int(parts[2])
        
        bot.send_message(chat_id, f"⏳ جاري تنفيذ طلب سحب {units_val} وحدة...")
        success, msg = api_redeem(user_id, package_id, units_val)
        bot.send_message(chat_id, msg)
        
    elif req == "delete":
        if api_delete_account(user_id):
            bot.send_message(chat_id, "🗑️ تم حذف حساب تويست المرتبط بنجاح.")
        else:
            bot.send_message(chat_id, "❌ فشل حذف الحساب، ربما لم تقم بتسجيل الدخول.")

def process_phone_step(message):
    if message.from_user.id != ADMIN_ID and message.from_user.id not in db.get("approved", []):
        return
        
    phone = message.text.strip()
    if phone.startswith("01"):
        phone = "2" + phone
    
    msg = bot.send_message(message.chat.id, "⏳ جاري إرسال كود التحقق...")
    success, text = api_send_otp(message.from_user.id, phone)
    
    if success:
        msg = bot.send_message(message.chat.id, f"{text}\n🔐 أرسل كود الـ OTP الآن:")
        bot.register_next_step_handler(msg, process_otp_step)
    else:
        bot.send_message(message.chat.id, text)

def process_otp_step(message):
    code = message.text.strip()
    msg = bot.send_message(message.chat.id, "⏳ جاري التحقق من الكود...")
    success, text = api_verify_otp(message.from_user.id, code)
    
    bot.send_message(message.chat.id, text)
    if success:
        main_menu(message.chat.id)

# ================= تشغيل البوت =================
if __name__ == "__main__":
    print("[*] Twist Bot is running with Admin Approval System...")
    bot.infinity_polling()
