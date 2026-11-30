import html
import json
import os
import random
import string
import threading
import time
import telebot
from telebot import types

from auto_solver import AutoSolver, check_network_diagnostics

# ==============================================================================
# إعدادات البوت الأساسية (ضع الـ Telegram ID الخاص بك مكان 123456789)
# ==============================================================================
BOT_TOKEN = os.getenv("BOT_TOKEN", "8900488455:AAHT1JBfQ9JsWrJlfmPMOj2xF-a8OCGvqyU")
OWNER_ID = int(os.getenv("OWNER_ID", "8980518728"))
DEV_URL = os.getenv("DEV_URL", "https://t.me/YourUsername")

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ANSWERS_FILE = os.path.join(BASE_DIR, "known_answers.json")
USERS_FILE = os.path.join(BASE_DIR, "users.json")
PROMOS_FILE = os.path.join(BASE_DIR, "promos.json")

DB_LOCK = threading.Lock()
USER_SESSIONS = {}


def _read_json(path, default):
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(default, f, ensure_ascii=False, indent=2)
        return json.loads(json.dumps(default))
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return json.loads(json.dumps(default))


def _write_json(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def load_answers():
    with DB_LOCK:
        d = _read_json(ANSWERS_FILE, {"by_id": {}, "by_text": {}})
        d.setdefault("by_id", {})
        d.setdefault("by_text", {})
        return d


def save_answers(d):
    with DB_LOCK:
        _write_json(ANSWERS_FILE, d)


def load_users_db():
    with DB_LOCK:
        d = _read_json(
            USERS_FILE,
            {"users": {}, "admins": [OWNER_ID], "settings": {"maintenance": False}},
        )
        d.setdefault("users", {})
        d.setdefault("admins", [OWNER_ID])
        d.setdefault("settings", {"maintenance": False})
        if OWNER_ID not in d["admins"]:
            d["admins"].append(OWNER_ID)
        return d


def save_users_db(d):
    with DB_LOCK:
        _write_json(USERS_FILE, d)


def load_promos_db():
    with DB_LOCK:
        d = _read_json(PROMOS_FILE, {"promos": {}})
        d.setdefault("promos", {})
        return d


def save_promos_db(d):
    with DB_LOCK:
        _write_json(PROMOS_FILE, d)


def is_owner(user_id: int) -> bool:
    return user_id == OWNER_ID


def is_admin(user_id: int) -> bool:
    d = load_users_db()
    return user_id == OWNER_ID or user_id in d.get("admins", [])


def get_user(user_id: int, full_name: str = ""):
    d = load_users_db()
    uid = str(user_id)
    if uid not in d["users"]:
        d["users"][uid] = {
            "name": full_name or "مستخدم",
            "points": 0,
            "banned": False,
            "solved_chapters": 0,
            "solved_accounts": 0,
            "used_promos": [],
        }
        save_users_db(d)
    elif full_name and d["users"][uid].get("name") != full_name:
        d["users"][uid]["name"] = full_name
        save_users_db(d)
    return d["users"][uid]


def check_access(user_id: int):
    d = load_users_db()
    user = get_user(user_id)
    if user.get("banned") and not is_admin(user_id):
        return False, "🚫 <b>تم حظرك من استخدام البوت من قِبل الإدارة.</b>"
    if d["settings"].get("maintenance", False) and not is_admin(user_id):
        return False, "🛠️ <b>البوت في وضع الصيانة حالياً، يرجى المحاولة لاحقاً.</b>"
    return True, ""


def quote(text: str) -> str:
    return f"<blockquote>{text}</blockquote>"


# ==============================================================================
# لوحات الأزرار
# ==============================================================================
def persistent_reply_kb(user_id: int):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    if is_admin(user_id):
        markup.row(types.KeyboardButton("start"), types.KeyboardButton("⚙️ لوحة الأدمن"))
    else:
        markup.row(types.KeyboardButton("start"))
    return markup


def main_menu_kb(user_id: int):
    kb = types.InlineKeyboardMarkup()
    kb.row(types.InlineKeyboardButton("📚 تانية ثانوي", callback_data="grade_2"))
    kb.row(
        types.InlineKeyboardButton("📊 إحصائياتي", callback_data="my_stats"),
        types.InlineKeyboardButton("🎟️ تفعيل برومو كود", callback_data="redeem_promo"),
    )
    kb.row(types.InlineKeyboardButton("DEV 💲", url=DEV_URL))
    if is_admin(user_id):
        kb.row(types.InlineKeyboardButton("⚙️ لوحة الأدمن", callback_data="admin_panel"))
    return kb


def subject_menu_kb():
    kb = types.InlineKeyboardMarkup()
    kb.row(
        types.InlineKeyboardButton("💼 الثقافة المالية (58 فصل)", callback_data="subj_finance")
    )
    kb.row(types.InlineKeyboardButton("🔙 رجوع", callback_data="back_main"))
    return kb


def solve_mode_kb():
    kb = types.InlineKeyboardMarkup()
    kb.row(types.InlineKeyboardButton("📚 فصل واحد", callback_data="mode_one"))
    kb.row(
        types.InlineKeyboardButton("📦 عدة فصول", callback_data="mode_range"),
        types.InlineKeyboardButton("🏁 كل الفصول", callback_data="mode_all"),
    )
    kb.row(types.InlineKeyboardButton("🔙 رجوع", callback_data="subj_finance"))
    return kb


def confirm_solve_kb():
    kb = types.InlineKeyboardMarkup()
    kb.row(types.InlineKeyboardButton("🚀 بدء الحل التلقائي", callback_data="confirm_start"))
    kb.row(types.InlineKeyboardButton("🛑 إلغاء", callback_data="back_main"))
    return kb


def admin_panel_kb():
    d = load_users_db()
    maint = d["settings"].get("maintenance", False)
    maint_btn = "🟢 إيقاف الصيانة" if maint else "🔴 تفعيل الصيانة"

    kb = types.InlineKeyboardMarkup()
    kb.row(
        types.InlineKeyboardButton("✅ فك حظر عضو", callback_data="adm_unban"),
        types.InlineKeyboardButton("🚫 حظر عضو", callback_data="adm_ban"),
    )
    kb.row(
        types.InlineKeyboardButton("🔍 فحص عضو", callback_data="adm_check_user"),
        types.InlineKeyboardButton("💰 تعديل نقاط عضو", callback_data="adm_edit_pts"),
    )
    kb.row(
        types.InlineKeyboardButton("🔄 تصفير عضو", callback_data="adm_reset_user"),
        types.InlineKeyboardButton("💬 رسالة لعضو", callback_data="adm_msg_user"),
    )
    kb.row(
        types.InlineKeyboardButton("🗑️ حذف كود برومو", callback_data="adm_del_promo"),
        types.InlineKeyboardButton("🎟️ إنشاء كود برومو", callback_data="adm_create_promo"),
    )
    kb.row(
        types.InlineKeyboardButton("📢 إذاعة للكل", callback_data="adm_broadcast"),
        types.InlineKeyboardButton("🎁 هدية للكل", callback_data="adm_gift_all"),
    )
    kb.row(
        types.InlineKeyboardButton("🧹 حذف المحظورين", callback_data="adm_clear_banned"),
        types.InlineKeyboardButton("🏆 المتصدرين", callback_data="adm_top"),
    )
    kb.row(
        types.InlineKeyboardButton("🗑️ إزالة أدمن", callback_data="adm_del_admin"),
        types.InlineKeyboardButton("👑 إضافة أدمن", callback_data="adm_add_admin"),
    )
    kb.row(
        types.InlineKeyboardButton("💾 نسخ احتياطية", callback_data="adm_backup"),
        types.InlineKeyboardButton(maint_btn, callback_data="adm_maint"),
    )
    kb.row(
        types.InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data="back_main"),
        types.InlineKeyboardButton("🔄 تحديث القائمة", callback_data="admin_panel"),
    )
    return kb


def back_admin_kb():
    kb = types.InlineKeyboardMarkup()
    kb.row(types.InlineKeyboardButton("🔙 رجوع للوحة الأدمن", callback_data="admin_panel"))
    return kb


# ==============================================================================
# أوامر البداية والقوائم
# ==============================================================================
@bot.message_handler(commands=["start"])
@bot.message_handler(func=lambda m: m.text and m.text.strip().lower() == "start")
def cmd_start(message):
    uid = message.from_user.id
    USER_SESSIONS.pop(uid, None)
    get_user(uid, message.from_user.full_name)

    allowed, msg = check_access(uid)
    if not allowed:
        return bot.send_message(message.chat.id, msg)

    bot.send_message(message.chat.id, "⚡", reply_markup=persistent_reply_kb(uid))
    bot.send_message(
        message.chat.id,
        quote("👑 أهلاً بك!\n\nاختر الصف الدراسي للبدء:"),
        reply_markup=main_menu_kb(uid),
    )


@bot.message_handler(func=lambda m: m.text == "⚙️ لوحة الأدمن")
def msg_open_admin(message):
    uid = message.from_user.id
    if not is_admin(uid):
        return bot.send_message(message.chat.id, "⛔ هذه اللوحة للإدارة فقط!")
    USER_SESSIONS.pop(uid, None)
    udb = load_users_db()
    pdb = load_promos_db()
    header = (
        "⚙️ <b>لوحة تحكم الإدارة</b>\n"
        f"👥 الأعضاء: <b>{len(udb['users'])}</b> | "
        f"🎟️ الأكواد: <b>{len(pdb['promos'])}</b> | "
        f"🚫 المحظورين: <b>{sum(1 for u in udb['users'].values() if u.get('banned'))}</b>"
    )
    bot.send_message(message.chat.id, quote(header), reply_markup=admin_panel_kb())


# ==============================================================================
# معالجة ضغطات الأزرار
# ==============================================================================
@bot.callback_query_handler(func=lambda call: True)
def handle_callbacks(call):
    uid = call.from_user.id
    cid = call.message.chat.id
    mid = call.message.message_id
    data = call.data

    if data == "back_main":
        USER_SESSIONS.pop(uid, None)
        bot.edit_message_text(
            quote("👑 أهلاً بك!\n\nاختر الصف الدراسي للبدء:"),
            cid,
            mid,
            reply_markup=main_menu_kb(uid),
        )
        return bot.answer_callback_query(call.id)

    if data == "grade_2":
        USER_SESSIONS[uid] = {"grade": "تانية ثانوي"}
        bot.edit_message_text(
            quote("✅ اخترت: تانية ثانوي\n\nاختر المادة:"),
            cid,
            mid,
            reply_markup=subject_menu_kb(),
        )
        return bot.answer_callback_query(call.id)

    if data == "subj_finance":
        allowed, _ = check_access(uid)
        if not allowed:
            return bot.answer_callback_query(call.id, "غير مسموح.", show_alert=True)
        user = get_user(uid)
        if user.get("points", 0) <= 0 and not is_admin(uid):
            return bot.answer_callback_query(
                call.id,
                "🔒 يجب تفعيل برومو كود أولاً للحصول على صلاحية الحل!",
                show_alert=True,
            )
        sess = USER_SESSIONS.setdefault(uid, {})
        sess["subject"] = "الثقافة المالية"
        sess["step"] = "waiting_student_id"
        bot.edit_message_text(
            quote(
                "✅ اخترت مادة: الثقافة المالية (58 فصل)\n\n📝 أرسل اليوزر (كود الحساب) الآن:"
            ),
            cid,
            mid,
        )
        return bot.answer_callback_query(call.id)

    if data == "mode_all":
        sess = USER_SESSIONS.setdefault(uid, {})
        sess.update({"mode": "all", "chapters_label": "1-58", "max_items": None})
        show_confirmation(cid, mid, uid, edit=True)
        return bot.answer_callback_query(call.id)

    if data == "mode_one":
        USER_SESSIONS.setdefault(uid, {})["step"] = "waiting_chapter_num"
        bot.edit_message_text(
            quote("📚 أرسل رقم الفصل الذي تريد حله (من 1 إلى 58):"), cid, mid
        )
        return bot.answer_callback_query(call.id)

    if data == "mode_range":
        USER_SESSIONS.setdefault(uid, {})["step"] = "waiting_chapter_range"
        bot.edit_message_text(
            quote("📦 أرسل عدد الفصول/العناصر المتتالية التي تريد حلها الآن (مثال: 10):"),
            cid,
            mid,
        )
        return bot.answer_callback_query(call.id)

    if data == "confirm_start":
        allowed, _ = check_access(uid)
        if not allowed:
            return bot.answer_callback_query(call.id, "غير مسموح.", show_alert=True)
        user = get_user(uid)
        if user.get("points", 0) <= 0 and not is_admin(uid):
            return bot.answer_callback_query(
                call.id, "🔒 رصيدك 0! فعّل برومو كود أولاً.", show_alert=True
            )

        sess = USER_SESSIONS.pop(uid, {})
        diag_preview = check_network_diagnostics()
        bot.edit_message_text(
            quote(
                "⚡ جاري الاتصال بالمنصة وحل الثقافة المالية تلقائياً...\n"
                f"{diag_preview}\n"
                "⏳ ستصلك التحديثات أولاً بأول هنا..."
            ),
            cid,
            mid,
        )
        bot.answer_callback_query(call.id)

        ans_db = load_answers()

        def on_answer_saved(new_by_id, new_by_text):
            cur = load_answers()
            cur["by_id"].update(new_by_id)
            cur["by_text"].update(new_by_text)
            save_answers(cur)

        def on_finished(processed_count):
            udb = load_users_db()
            suid = str(uid)
            if suid in udb["users"]:
                if not is_admin(uid):
                    udb["users"][suid]["points"] = max(0, udb["users"][suid]["points"] - 1)
                udb["users"][suid]["solved_chapters"] += processed_count
                udb["users"][suid]["solved_accounts"] += 1
                save_users_db(udb)

        solver = AutoSolver(
            login_id=sess.get("student_id", ""),
            password=sess.get("password", ""),
            chat_id=cid,
            user_id=uid,
            bot_instance=bot,
            quote_fn=quote,
            known_answers=ans_db.get("by_id", {}),
            text_answers=ans_db.get("by_text", {}),
            on_answer_saved=on_answer_saved,
            on_finished=on_finished,
            is_privileged=is_admin(uid),
            mode=sess.get("mode", "all"),
            max_items=sess.get("max_items"),
            target_chapter=sess.get("target_chapter"),
        )
        threading.Thread(target=solver.run_auto, daemon=True).start()
        return

    if data == "my_stats":
        user = get_user(uid, call.from_user.full_name)
        txt = (
            "📊 <b>إحصائيات حسابك</b>\n\n"
            f"🆔 الآيدي: <code>{uid}</code>\n"
            f"💎 الرصيد المتاح: <b>{user.get('points', 0)}</b> محاولة\n"
            f"📚 الفصول المنجزة: <b>{user.get('solved_chapters', 0)}</b>\n"
            f"👤 الحسابات المحلولة: <b>{user.get('solved_accounts', 0)}</b>"
        )
        kb = types.InlineKeyboardMarkup()
        kb.row(types.InlineKeyboardButton("🔙 رجوع", callback_data="back_main"))
        bot.edit_message_text(quote(txt), cid, mid, reply_markup=kb)
        return bot.answer_callback_query(call.id)

    if data == "redeem_promo":
        USER_SESSIONS[uid] = {"step": "waiting_promo_code"}
        bot.edit_message_text(
            quote("🎟️ أرسل كود البرومو الآن لتفعيل رصيد الحل:"), cid, mid
        )
        return bot.answer_callback_query(call.id)

    # ============================================================================
    # لوحة التحكم
    # ============================================================================
    if data == "admin_panel":
        if not is_admin(uid):
            return bot.answer_callback_query(
                call.id, "⛔ هذه اللوحة للإدارة فقط!", show_alert=True
            )
        USER_SESSIONS.pop(uid, None)
        udb = load_users_db()
        pdb = load_promos_db()
        header = (
            "⚙️ <b>لوحة تحكم الإدارة</b>\n"
            f"👥 الأعضاء: <b>{len(udb['users'])}</b> | "
            f"🎟️ الأكواد: <b>{len(pdb['promos'])}</b> | "
            f"🚫 المحظورين: <b>{sum(1 for u in udb['users'].values() if u.get('banned'))}</b>"
        )
        bot.edit_message_text(quote(header), cid, mid, reply_markup=admin_panel_kb())
        return bot.answer_callback_query(call.id)

    if data.startswith("adm_"):
        if not is_admin(uid):
            return bot.answer_callback_query(call.id, "⛔ للإدارة فقط!", show_alert=True)

        if data in ("adm_add_admin", "adm_del_admin", "adm_maint") and not is_owner(uid):
            return bot.answer_callback_query(
                call.id, "⛔ هذه الصلاحية لصانع البوت فقط!", show_alert=True
            )

        if data == "adm_ban":
            USER_SESSIONS[uid] = {"step": "adm_ban"}
            bot.edit_message_text(
                quote("🚫 أرسل ID العضو الذي تريد حظره:"), cid, mid, reply_markup=back_admin_kb()
            )
        elif data == "adm_unban":
            USER_SESSIONS[uid] = {"step": "adm_unban"}
            bot.edit_message_text(
                quote("✅ أرسل ID العضو لفك الحظر عنه:"), cid, mid, reply_markup=back_admin_kb()
            )
        elif data == "adm_edit_pts":
            USER_SESSIONS[uid] = {"step": "adm_edit_pts"}
            bot.edit_message_text(
                quote("💰 أرسل ID العضو وعدد النقاط:\nمثال: <code>8980518728 5</code>"),
                cid,
                mid,
                reply_markup=back_admin_kb(),
            )
        elif data == "adm_check_user":
            USER_SESSIONS[uid] = {"step": "adm_check_user"}
            bot.edit_message_text(
                quote("🔍 أرسل ID العضو لفحص بياناته:"), cid, mid, reply_markup=back_admin_kb()
            )
        elif data == "adm_reset_user":
            USER_SESSIONS[uid] = {"step": "adm_reset_user"}
            bot.edit_message_text(
                quote("🔄 <b>تصفير بيانات عضو</b>\n\n✍️ أرسل ID العضو لتصفير نقاطه:"),
                cid,
                mid,
                reply_markup=back_admin_kb(),
            )
        elif data == "adm_msg_user":
            USER_SESSIONS[uid] = {"step": "adm_msg_user"}
            bot.edit_message_text(
                quote("💬 أرسل ID العضو ثم نص الرسالة:\nمثال: <code>8980518728 أهلاً بك</code>"),
                cid,
                mid,
                reply_markup=back_admin_kb(),
            )
        elif data == "adm_create_promo":
            USER_SESSIONS[uid] = {"step": "adm_create_promo"}
            bot.edit_message_text(
                quote(
                    "🎟️ <b>إنشاء كود برومو</b>\n\n"
                    "أرسل: <code>الكود النقاط عدد_الأشخاص</code>\n"
                    "• لشخص: <code>VIP1 1 1</code>\n"
                    "• لشخصين: <code>VIP2 1 2</code>\n"
                    "• لـ 100 شخص: <code>TEAM100 1 100</code>\n"
                    "• عشوائي: <code>AUTO 1 50</code>"
                ),
                cid,
                mid,
                reply_markup=back_admin_kb(),
            )
        elif data == "adm_del_promo":
            pdb = load_promos_db()
            promos = pdb.get("promos", {})
            if not promos:
                return bot.answer_callback_query(
                    call.id, "📭 لا توجد أكواد حالياً.", show_alert=True
                )
            lines = ["🗑️ <b>أرسل اسم الكود لحذفه:</b>\n"] + [
                f"• <code>{c}</code> ({i['points']} نقطة | متبقي: {i['uses_left']})"
                for c, i in promos.items()
            ]
            USER_SESSIONS[uid] = {"step": "adm_del_promo"}
            bot.edit_message_text(
                quote("\n".join(lines)), cid, mid, reply_markup=back_admin_kb()
            )
        elif data == "adm_gift_all":
            USER_SESSIONS[uid] = {"step": "adm_gift_all"}
            bot.edit_message_text(
                quote("🎁 أرسل عدد النقاط للإهداء للجميع:"),
                cid,
                mid,
                reply_markup=back_admin_kb(),
            )
        elif data == "adm_broadcast":
            USER_SESSIONS[uid] = {"step": "adm_broadcast"}
            bot.edit_message_text(
                quote("📢 أرسل نص الإذاعة للكل:"), cid, mid, reply_markup=back_admin_kb()
            )
        elif data == "adm_top":
            udb = load_users_db()
            top = sorted(
                udb["users"].items(),
                key=lambda x: x[1].get("solved_chapters", 0),
                reverse=True,
            )[:10]
            txt = (
                "🏆 <b>المتصدرين:</b>\n\n"
                + "\n".join(
                    f"{i}. {html.escape(u.get('name', ''))} (<code>{u_id}</code>) —"
                    f" <b>{u.get('solved_chapters', 0)}</b> فصل"
                    for i, (u_id, u) in enumerate(top, 1)
                )
                if top
                else "📭 لا يوجد أعضاء."
            )
            bot.edit_message_text(quote(txt), cid, mid, reply_markup=admin_panel_kb())
        elif data == "adm_clear_banned":
            udb = load_users_db()
            banned = [u_id for u_id, u in udb["users"].items() if u.get("banned")]
            for u_id in banned:
                del udb["users"][u_id]
            save_users_db(udb)
            return bot.answer_callback_query(
                call.id, f"🧹 تم حذف {len(banned)} عضو محظور.", show_alert=True
            )
        elif data == "adm_add_admin":
            USER_SESSIONS[uid] = {"step": "adm_add_admin"}
            bot.edit_message_text(
                quote("👑 أرسل ID العضو لإضافته:"), cid, mid, reply_markup=back_admin_kb()
            )
        elif data == "adm_del_admin":
            USER_SESSIONS[uid] = {"step": "adm_del_admin"}
            bot.edit_message_text(
                quote("🗑️ أرسل ID الأدمن لإزالته:"), cid, mid, reply_markup=back_admin_kb()
            )
        elif data == "adm_maint":
            udb = load_users_db()
            udb["settings"]["maintenance"] = not udb["settings"].get("maintenance", False)
            save_users_db(udb)
            bot.edit_message_reply_markup(cid, mid, reply_markup=admin_panel_kb())
            return bot.answer_callback_query(
                call.id, "تم تحديث وضع الصيانة!", show_alert=True
            )
        elif data == "adm_backup":
            for path, cap in [
                (ANSWERS_FILE, "💾 نسخة احتياطية: known_answers.json"),
                (USERS_FILE, "💾 نسخة احتياطية: users.json"),
                (PROMOS_FILE, "💾 نسخة احتياطية: promos.json"),
            ]:
                if os.path.exists(path):
                    with open(path, "rb") as doc:
                        bot.send_document(cid, doc, caption=cap)
        return bot.answer_callback_query(call.id)


def show_confirmation(cid, mid, uid, edit=True):
    sess = USER_SESSIONS.get(uid, {})
    summary = quote(
        "📝 راجع ثم أكد\n\n"
        f"👤 اليوزر: <code>{html.escape(sess.get('student_id', ''))}</code>\n"
        "🔑 كلمة المرور: ••••••••\n"
        "📚 المادة: الثقافة المالية\n"
        f"🎯 الفصول المطلوبة: {sess.get('chapters_label', '1-58')}"
    )
    if edit:
        bot.edit_message_text(summary, cid, mid, reply_markup=confirm_solve_kb())
    else:
        bot.send_message(cid, summary, reply_markup=confirm_solve_kb())


# ==============================================================================
# استقبال الرسائل النصية
# ==============================================================================
@bot.message_handler(func=lambda m: True)
def handle_text_steps(message):
    uid = message.from_user.id
    cid = message.chat.id
    text = (message.text or "").strip()
    sess = USER_SESSIONS.get(uid)

    if not sess or "step" not in sess:
        return

    step = sess["step"]

    if step == "waiting_student_id":
        sess["student_id"] = text
        sess["step"] = "waiting_password"
        return bot.send_message(cid, quote("🔑 أرسل كلمة المرور:"))

    if step == "waiting_password":
        sess["password"] = text
        sess["step"] = None
        return bot.send_message(
            cid,
            quote(
                "✅ تم حفظ اليوزر وكلمة المرور لمادة الثقافة المالية!\n\nماذا تريد أن أحل؟"
            ),
            reply_markup=solve_mode_kb(),
        )

    if step == "waiting_chapter_num":
        if not text.isdigit():
            return bot.send_message(cid, "❌ أرسل رقماً صحيحاً فقط (مثال: 5).")
        num = int(text)
        sess.update({
            "mode": "one",
            "chapters_label": f"فصل {num}",
            "target_chapter": num,
            "max_items": 1,
            "step": None,
        })
        return show_confirmation(cid, None, uid, edit=False)

    if step == "waiting_chapter_range":
        if not text.isdigit():
            return bot.send_message(cid, "❌ أرسل رقماً صحيحاً لعدد الفصول (مثال: 10).")
        count = int(text)
        sess.update({
            "mode": "range",
            "chapters_label": f"{count} فصول/عناصر",
            "max_items": count,
            "step": None,
        })
        return show_confirmation(cid, None, uid, edit=False)

    if step == "waiting_promo_code":
        code = text.upper()
        pdb = load_promos_db()
        udb = load_users_db()
        user = get_user(uid)
        USER_SESSIONS.pop(uid, None)

        promo = pdb["promos"].get(code)
        if not promo:
            return bot.send_message(
                cid,
                quote("❌ كود البرومو غير صحيح أو تم حذفه!"),
                reply_markup=main_menu_kb(uid),
            )
        if code in user.get("used_promos", []):
            return bot.send_message(
                cid,
                quote("⚠️ لقد استخدمت هذا الكود من قبل!"),
                reply_markup=main_menu_kb(uid),
            )
        if promo["uses_left"] <= 0:
            return bot.send_message(
                cid,
                quote("❌ انتهى الحد الأقصى لعدد مستخدمي هذا الكود!"),
                reply_markup=main_menu_kb(uid),
            )

        reward = promo["points"]
        pdb["promos"][code]["uses_left"] -= 1
        udb["users"][str(uid)]["points"] += reward
        udb["users"][str(uid)]["used_promos"].append(code)
        save_promos_db(pdb)
        save_users_db(udb)

        return bot.send_message(
            cid,
            quote(
                f"🎉 تم تفعيل الكود <code>{code}</code> بنجاح!\n"
                f"➕ حصلت على <b>{reward}</b> محاولة حل."
            ),
            reply_markup=main_menu_kb(uid),
        )

    if not is_admin(uid):
        return

    if step == "adm_ban":
        USER_SESSIONS.pop(uid, None)
        udb = load_users_db()
        if text not in udb["users"] and text.isdigit():
            get_user(int(text))
            udb = load_users_db()
        if text in udb["users"]:
            udb["users"][text]["banned"] = True
            save_users_db(udb)
        return bot.send_message(
            cid,
            quote(f"🚫 تم حظر العضو <code>{html.escape(text)}</code> بنجاح."),
            reply_markup=admin_panel_kb(),
        )

    if step == "adm_unban":
        USER_SESSIONS.pop(uid, None)
        udb = load_users_db()
        if text in udb["users"]:
            udb["users"][text]["banned"] = False
            save_users_db(udb)
        return bot.send_message(
            cid,
            quote(f"✅ تم فك الحظر عن العضو <code>{html.escape(text)}</code>."),
            reply_markup=admin_panel_kb(),
        )

    if step == "adm_edit_pts":
        parts = text.split()
        if len(parts) != 2 or not parts[1].lstrip("-").isdigit():
            return bot.send_message(cid, "❌ أرسل: <code>ID النقاط</code>")
        USER_SESSIONS.pop(uid, None)
        t_id, delta = parts[0], int(parts[1])
        udb = load_users_db()
        if t_id not in udb["users"] and t_id.isdigit():
            get_user(int(t_id))
            udb = load_users_db()
        if t_id in udb["users"]:
            udb["users"][t_id]["points"] = max(0, udb["users"][t_id]["points"] + delta)
            save_users_db(udb)
        return bot.send_message(
            cid,
            quote(
                f"✅ تم تعديل نقاط العضو <code>{html.escape(t_id)}</code> بمقدار <b>{delta}</b>."
            ),
            reply_markup=admin_panel_kb(),
        )

    if step == "adm_check_user":
        USER_SESSIONS.pop(uid, None)
        udb = load_users_db()
        u = udb["users"].get(text)
        if not u:
            return bot.send_message(
                cid, quote("❌ العضو غير مسجل."), reply_markup=admin_panel_kb()
            )
        info = (
            "🔍 <b>بيانات العضو</b>\n\n"
            f"👤 الاسم: <b>{html.escape(u.get('name', ''))}</b>\n"
            f"🆔 الآيدي: <code>{html.escape(text)}</code>\n"
            f"💰 النقاط: <b>{u.get('points', 0)}</b>\n"
            f"🚫 الحالة: <b>{'محظور' if u.get('banned') else 'نشط'}</b>\n"
            f"📚 الفصول المحلولة: <b>{u.get('solved_chapters', 0)}</b>\n"
            f"🎟️ الأكواد: <code>{', '.join(u.get('used_promos', [])) or 'لا يوجد'}</code>"
        )
        return bot.send_message(cid, quote(info), reply_markup=admin_panel_kb())

    if step == "adm_reset_user":
        USER_SESSIONS.pop(uid, None)
        udb = load_users_db()
        if text in udb["users"]:
            udb["users"][text].update({
                "points": 0,
                "solved_chapters": 0,
                "solved_accounts": 0,
                "used_promos": [],
            })
            save_users_db(udb)
        return bot.send_message(
            cid,
            quote(f"✅ تم تصفير بيانات العضو <code>{html.escape(text)}</code> بنجاح."),
            reply_markup=admin_panel_kb(),
        )

    if step == "adm_msg_user":
        parts = text.split(maxsplit=1)
        if len(parts) < 2 or not parts[0].isdigit():
            return bot.send_message(cid, "❌ أرسل: <code>ID الرسالة</code>")
        USER_SESSIONS.pop(uid, None)
        try:
            bot.send_message(
                int(parts[0]),
                quote(f"📩 <b>رسالة من الإدارة:</b>\n\n{html.escape(parts[1])}"),
            )
            res_txt = f"✅ تم الإرسال إلى <code>{parts[0]}</code>."
        except Exception:
            res_txt = f"❌ تعذر الإرسال إلى <code>{parts[0]}</code>."
        return bot.send_message(cid, quote(res_txt), reply_markup=admin_panel_kb())

    if step == "adm_create_promo":
        parts = text.split()
        if len(parts) != 3 or not parts[1].isdigit() or not parts[2].isdigit():
            return bot.send_message(cid, "❌ الصيغة: <code>الكود النقاط العدد</code>")
        USER_SESSIONS.pop(uid, None)
        code = parts[0].upper()
        if code == "AUTO":
            code = "ABN-" + "".join(
                random.choices(string.ascii_uppercase + string.digits, k=6)
            )
        pts, max_users = int(parts[1]), int(parts[2])
        pdb = load_promos_db()
        pdb["promos"][code] = {"points": pts, "uses_left": max_users}
        save_promos_db(pdb)
        return bot.send_message(
            cid,
            f"🎟️ الكود (اضغط للنسخ):\n<code>{code}</code>\n"
            f"💎 المحاولات: <b>{pts}</b> | 👥 العدد: <b>{max_users}</b>",
            reply_markup=admin_panel_kb(),
        )

    if step == "adm_del_promo":
        USER_SESSIONS.pop(uid, None)
        code = text.upper()
        pdb = load_promos_db()
        if code in pdb["promos"]:
            del pdb["promos"][code]
            save_promos_db(pdb)
            txt = f"🗑️ تم حذف <code>{code}</code>."
        else:
            txt = "❌ الكود غير موجود."
        return bot.send_message(cid, quote(txt), reply_markup=admin_panel_kb())

    if step == "adm_gift_all":
        if not text.isdigit():
            return bot.send_message(cid, "❌ أرسل رقماً صحيحاً.")
        USER_SESSIONS.pop(uid, None)
        pts = int(text)
        udb = load_users_db()
        for u_id in udb["users"]:
            udb["users"][u_id]["points"] += pts
        save_users_db(udb)
        return bot.send_message(
            cid,
            quote(f"🎁 تم توزيع <b>{pts}</b> نقطة للجميع!"),
            reply_markup=admin_panel_kb(),
        )

    if step == "adm_broadcast":
        USER_SESSIONS.pop(uid, None)
        udb = load_users_db()
        sent = 0
        for u_id in list(udb["users"].keys()):
            try:
                bot.send_message(int(u_id), quote(html.escape(text)))
                sent += 1
                time.sleep(0.05)
            except Exception:
                pass
        return bot.send_message(
            cid,
            quote(f"📢 تم الإرسال إلى <b>{sent}</b> عضو."),
            reply_markup=admin_panel_kb(),
        )

    if step == "adm_add_admin":
        if not is_owner(uid):
            return
        if not text.isdigit():
            return bot.send_message(cid, "❌ أرسل ID صحيح.")
        USER_SESSIONS.pop(uid, None)
        new_adm = int(text)
        udb = load_users_db()
        if new_adm not in udb["admins"]:
            udb["admins"].append(new_adm)
            save_users_db(udb)
        return bot.send_message(
            cid,
            quote(f"👑 تم إضافة <code>{new_adm}</code>."),
            reply_markup=admin_panel_kb(),
        )

    if step == "adm_del_admin":
        if not is_owner(uid):
            return
        if not text.isdigit():
            return bot.send_message(cid, "❌ أرسل ID صحيح.")
        USER_SESSIONS.pop(uid, None)
        rem = int(text)
        udb = load_users_db()
        if rem in udb["admins"] and rem != OWNER_ID:
            udb["admins"].remove(rem)
            save_users_db(udb)
        return bot.send_message(
            cid,
            quote(f"🗑️ تم إزالة <code>{rem}</code>."),
            reply_markup=admin_panel_kb(),
        )


if __name__ == "__main__":
    print("🚀 البوت يعمل الآن بنجاح...")
    bot.infinity_polling(skip_pending=True)
