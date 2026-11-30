import html
import re
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_URL = "https://egy.app.spx-learning-square.com"
SUBJECT_ID = 7  # مادة الثقافة المالية

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML,"
        " like Gecko) Chrome/156.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "ar-EG,ar;q=0.9,en-US;q=0.8,en;q=0.7",
    "Content-Type": "application/json",
    "Origin": BASE_URL,
    "Referer": f"{BASE_URL}/subjects/{SUBJECT_ID}/curriculum",
}

STOP_WORDS = {
    "في", "من", "على", "إلى", "عن", "مع", "هذا", "هذه", "ذلك", "تلك",
    "التي", "الذي", "هو", "هي", "هم", "هن", "نحن", "أنا", "أنت", "كان",
    "كانت", "يكون", "تكون", "أن", "إن", "ما", "ماذا", "هل", "أو", "أم",
    "ثم", "بل", "لكن", "كل", "بعض", "غير", "أي", "إذا", "لو", "وقد",
    "فقد", "بين", "حول", "عند", "لدى", "مثل",
}

SMART_FINANCIAL_KEYWORDS = [
    ("الاحتياجات ٥٠%", "الاحتياجات 50%", "ثلاثة إلى ستة أشهر", "قاعدة ٧٢", "قاعدة 72"),
    "ينضم فيها النمو من الفائدة", "تستثمر الأقساط", "بنك البنوك", "بنك الإصدار",
    "شركة الأوراق المالية", "شركة الائتمان تدفع للمتجر", "صندوق مشترك للجميع",
    "المصروفات الصغيرة بالمدخرات، والكبيرة بالتأمين", "إيجاب وقبول",
    "توثّق مضمون الوعد", "دوامة الدين", "خطة سداد قوية", "أصدقاء موثوقون",
    "يوصّل المال من أصحاب الفائض", "التمويل المباشر", "التمويل غير المباشر",
    "الدورة الحميدة", "أقرضت البنوك مبالغ كبيرة حتى لأشخاص ذوي قدرة سداد منخفضة",
    "لا يستطيع الحصول على حساب بنكي", "المساعدة الذاتية: صندوق طوارئ",
    "المساعدة العامة", "التعاضد", "تقسيم العمل الدولي", "الاستعانة بمصادر خارجية",
    "قسّم التخصيص بوعي", "طريقة تفكير تلتقط قيمة ما تنازلت عنه",
    "تضطر دائمًا للتخلّي عن شيء آخر", "فهم توازن الدخل والنفقات",
    "قبل الوصول لحائط مسدود، تواصل مع المُقرِض", "لا تُدخِل الرقم السري",
    "الادّخار لا يتقلّص أساسًا؛ الاستثمار ينمو", "دفعة واحدة الشهر القادم",
    "يُصدر عملة الدولة، ويدعم البنوك التجارية", "يُصدر عملة الدولة",
    "يحافظ على استقرار قيمة العملة", "تتوسّط في الأسهم والسندات",
    "تجمع أقساطًا وتستعد للخطر", "تستلم ودائع وتُقرض الشركات",
    "الأشخاص الذين لا يستطيعون الاقتراض من البنوك", "التمويل الجماعي",
    "تُصدر شركة أسهمًا أو سندات وتجمع المال مباشرة", "جمع البنك مال المودِع",
    "وسيط للتبادل ومقياس للقيمة", "مستودع للقيمة", "المسؤولية الاجتماعية للشركات",
    "سلسلة القيمة", "سلسلة التوريد", "النصاب والحول", "2.5%", "٢٫٥٪",
    "مصارف الزكاة الثمانية", "الفقراء والمساكين والغارمين", "التكافل الاجتماعي",
    "الاحتياجات مقابل الرغبات", "تخصيص الموارد المحدودة", "صندوق الطوارئ",
    "الفائدة المركبة", "الجدارة الائتمانية", "حقوق المستهلك المالي",
    "التكلفة البديلة", "المفاضلة", "ريادة أعمال اجتماعية", "شركة ناشئة",
    "حل مشكلة شخص ما", "المنتج الأولي القابل للتطبيق", "MVP",
    "نموذج العمل التجاري", "تنويع مصادر الإيرادات", "هامش الربح التشغيلي",
    "التدفق النقدي", "إعادة استثمار الأرباح في تطوير المشروع",
    "سياسة الاستمرار في إعادة استثمار الربح", "عدم وضع البيض كله في سلة واحدة",
    "تقليل المخاطر الإجمالية دون التضحية بالعائد", "توزيع الاستثمارات عبر أصول مختلفة",
    "فئات أصول متعددة", "مبادئ التنويع", "حصة ملكية في الشركة",
    "توزيعات الأرباح", "مكاسب رأسمالية",
    "تذبذب أسعار الأسهم وفق العرض والطلب وأداء الشركة",
    "حق التصويت في الجمعية العامة", "سندات: دين يقدم للمُصدِر بفائدة محددة",
    "استرداد القيمة الاسمية عند الاستحقاق", "صناديق المؤشرات المتداولة",
    "ETF", "إدارة محترفة بتكلفة منخفضة", "نسبة السعر إلى الأرباح",
    "P/E", "القيمة السوقية والقيمة الدفترية", "علاقة طردية بين المخاطرة والعائد",
    "الاستثمار طويل الأجل يتجاوز التقلبات المؤقتة", "أدوات الاستثمار المالية",
    "أتمتة المهام الروتينية المتكررة", "تحسين الكفاءة والإنتاجية وسرعة اتخاذ القرار",
    "تحليل البيانات الضخمة للتنبؤ باتجاهات السوق", "التكنولوجيا المالية",
    "FinTech", "المستشارون الآليون", "Robo-advisors",
    "كشف الاحتيال الفوري والأمن السيبراني", "المدفوعات الرقمية والمحافظ الإلكترونية",
    "تقييم الجدارة الائتمانية بالذكاء الاصطناعي", "التكامل بين الإنسان والآلة",
    "تطوير المهارات البشرية التكميلية كالإبداع والتفكير النقدي",
    "إعادة التأهيل المهني والتعلم المستمر", "التحقق من صحة المعلومات ومكافحة التزييف",
    "حماية البيانات والخصوصية والأمان الرقمي", "الاستخدام الأخلاقي المسؤول والشفاف للذكاء الاصطناعي",
]


def check_network_diagnostics():
    info = []
    try:
        ip_res = requests.get("https://api.ipify.org?format=json", timeout=8)
        if ip_res.status_code == 200:
            info.append(f"🌐 IP الخارجي: <code>{html.escape(str(ip_res.json().get('ip', '')))}</code>")
    except Exception as e:
        info.append(f"⚠️ تعذر معرفة الـ IP الخارجي: <code>{html.escape(str(e)[:120])}</code>")

    try:
        ping_res = requests.get(
            BASE_URL, headers={"User-Agent": HEADERS["User-Agent"]}, timeout=10, verify=False
        )
        info.append(f"📡 حالة الوصول للمنصة ({BASE_URL}): <b>{ping_res.status_code}</b>")
        body_snippet = ping_res.text.strip()[:200]
        if any(k in body_snippet.lower() for k in ["cloudflare", "captcha", "access denied", "attention required"]):
            info.append("🛡️ تنبيه: يبدو أن هناك حماية/تحقق من الشبكة أو الـ IP في رد المنصة.")
    except Exception as e:
        info.append(f"❌ فشل الوصول للمنصة: <code>{html.escape(str(e)[:150])}</code>")
    return "\n".join(info)


class AutoSolver:
    def __init__(
        self,
        login_id,
        password,
        chat_id,
        user_id,
        bot_instance,
        quote_fn,
        known_answers,
        text_answers,
        on_answer_saved,
        on_finished,
        is_privileged=False,
        mode="all",
        max_items=None,
        target_chapter=None,
    ):
        self.session = requests.Session()
        self.session.verify = False
        self.session.headers.update(HEADERS)
        self.login_id = login_id
        self.password = password
        self.chat_id = chat_id
        self.user_id = user_id
        self.bot = bot_instance
        self.quote = quote_fn
        self.subject_id = SUBJECT_ID
        self.mode = mode
        self.max_items = max_items
        self.target_chapter = target_chapter
        self.is_privileged = is_privileged

        self.known_answers = dict(known_answers or {})
        self.text_answers = dict(text_answers or {})
        self.on_answer_saved = on_answer_saved
        self.on_finished = on_finished
        self.wrong_attempts = {}
        self._dirty_answers = False

    def send_log(self, text):
        try:
            self.bot.send_message(self.chat_id, self.quote(text), parse_mode="HTML")
        except Exception:
            pass

    def record_correct_answer(self, q_id, q_text, opt_id, opt_text):
        if q_id:
            self.known_answers[str(q_id)] = opt_id
            self._dirty_answers = True
        if q_text and opt_text:
            clean_q = (
                html.unescape(q_text)
                .replace("\n", " ")
                .replace("  ", " ")
                .strip()[:80]
            )
            clean_opt = html.unescape(opt_text).replace("\n", " ").strip()
            self.text_answers[clean_q] = clean_opt
            self._dirty_answers = True

    def flush_answers_to_disk(self):
        if not self._dirty_answers:
            return
        if callable(self.on_answer_saved):
            self.on_answer_saved(self.known_answers, self.text_answers)
        self._dirty_answers = False

    def login(self):
        login_url = f"{BASE_URL}/api/v1/auth/login"
        payload = {"login_id": self.login_id, "password": self.password}
        try:
            res = self.session.post(login_url, json=payload, timeout=15)
            if res.status_code == 200 and res.json().get("success"):
                user_name = res.json().get("data", {}).get("name", "")
                self.send_log(
                    f"✅ تم تسجيل الدخول بنجاح:\n👤 الاسم: {html.escape(user_name)}\n🆔"
                    f" الحساب: <code>{html.escape(self.login_id)}</code>"
                )
                self.session.get(f"{BASE_URL}/api/v1/auth/me", timeout=15)
                return True
            err_body = html.escape((res.text or "").strip()[:300])
            diag = check_network_diagnostics()
            self.send_log(
                f"❌ فشل تسجيل الدخول! (رمز الحالة: <b>{res.status_code}</b>)\n"
                f"📩 رد السيرفر: <code>{err_body or 'بدون نص'}</code>\n"
                f"{diag}"
            )
        except Exception as e:
            diag = check_network_diagnostics()
            self.send_log(
                f"❌ خطأ في الاتصال بالمنصة: <code>{html.escape(str(e)[:200])}</code>\n"
                f"{diag}"
            )
        return False

    def get_curriculum(self):
        url = f"{BASE_URL}/api/v1/subjects/{self.subject_id}/curriculum"
        try:
            res = self.session.get(url, timeout=15)
            if res.status_code == 200:
                return res.json().get("data", [])
        except Exception:
            pass
        return []

    def predict_best_options(
        self, question_id, question_text, options, context_text="", hint=""
    ):
        str_qid = str(question_id) if question_id else ""

        if str_qid and str_qid in self.known_answers:
            cached_opt_id = self.known_answers[str_qid]
            for opt in options:
                if opt["id"] == cached_opt_id:
                    return [opt] + [o for o in options if o["id"] != cached_opt_id]

        clean_q = (
            html.unescape(question_text or "")
            .replace("\n", " ")
            .replace("  ", " ")
            .strip()[:80]
        )
        if clean_q in self.text_answers:
            target_text = self.text_answers[clean_q]
            for opt in options:
                opt_t = html.unescape(opt.get("text", "")).replace("\n", " ").strip()
                if opt_t == target_text:
                    return [opt] + [o for o in options if o["id"] != opt["id"]]

        for saved_q, saved_ans in self.text_answers.items():
            if len(saved_q) > 20 and (saved_q in clean_q or clean_q in saved_q):
                for opt in options:
                    opt_t = html.unescape(opt.get("text", "")).replace("\n", " ").strip()
                    if opt_t == saved_ans or saved_ans in opt_t:
                        return [opt] + [o for o in options if o["id"] != opt["id"]]

        bad_options = self.wrong_attempts.get(str_qid, set())
        clean_hint = html.unescape(hint or "")
        hint_words = [
            w
            for w in re.findall(r"[\w]+", clean_hint)
            if len(w) > 2 and w not in STOP_WORDS
        ]
        context_clean = html.unescape(context_text or "")

        scored_options = []
        for opt in options:
            opt_id = opt["id"]
            if opt_id in bad_options:
                scored_options.append((-999999, opt))
                continue

            opt_text = html.unescape(opt.get("text", "")).strip()
            opt_words = [
                w
                for w in re.findall(r"[\w]+", opt_text)
                if len(w) > 2 and w not in STOP_WORDS
            ]
            score = 0

            for kw in SMART_FINANCIAL_KEYWORDS:
                if isinstance(kw, str) and kw in opt_text:
                    score += 450
                elif isinstance(kw, tuple) and any(k in opt_text for k in kw):
                    score += 450

            if clean_hint:
                for n in [3, 2]:
                    for idx in range(len(opt_words) - n + 1):
                        phrase = " ".join(opt_words[idx : idx + n])
                        if phrase in clean_hint:
                            score += 180 * n
                common_hint = set(hint_words) & set(opt_words)
                score += len(common_hint) * 50

            if context_clean:
                for n in [4, 3, 2]:
                    for idx in range(len(opt_words) - n + 1):
                        phrase = " ".join(opt_words[idx : idx + n])
                        if phrase in context_clean:
                            score += (n**2) * 30
                for w in set(opt_words):
                    if w in context_clean:
                        score += min(context_clean.count(w), 5) * 5

            scored_options.append((score, opt))

        scored_options.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored_options]

    def solve_chapter(self, chapter_id, chapter_title=""):
        blocks_url = f"{BASE_URL}/api/v1/chapters/{chapter_id}/blocks"
        try:
            res = self.session.get(blocks_url, timeout=15)
        except Exception:
            return False
        if res.status_code != 200:
            return False

        data = res.json().get("data", {})
        chapter_info = data.get("chapter", {})
        if chapter_info.get("is_completed"):
            return True

        cleared_ids = set(chapter_info.get("cleared_block_ids", []))
        blocks = data.get("blocks", [])
        question_blocks = [
            b
            for b in blocks
            if b.get("type") == "question" and b.get("id") not in cleared_ids
        ]

        for block in question_blocks:
            block_id = block["id"]
            question = block.get("question", {})
            q_id = question.get("id")
            str_qid = str(q_id) if q_id else ""
            q_text = html.unescape(question.get("question_text", "سؤال"))
            hint_text = html.unescape(question.get("hint1", "") or "")
            options = block.get("options", [])
            if not options:
                continue

            b_idx = next(
                (i for i, b in enumerate(blocks) if b.get("id") == block_id), -1
            )
            local_context = ""
            if b_idx != -1:
                start_i = max(0, b_idx - 15)
                end_i = min(len(blocks), b_idx + 8)
                local_context = " ".join(
                    html.unescape(b.get("content", "") or "")
                    for b in blocks[start_i:end_i]
                    if b.get("type") == "dialogue"
                )

            ranked_options = self.predict_best_options(
                question_id=q_id,
                question_text=q_text,
                options=options,
                context_text=local_context,
                hint=hint_text,
            )

            for opt in ranked_options:
                opt_id = opt["id"]
                opt_text = html.unescape(opt.get("text", ""))
                answer_url = f"{BASE_URL}/api/v1/chapters/{chapter_id}/answer"
                payload = {
                    "block_id": block_id,
                    "selected_option_id": opt_id,
                    "hint_used": 0,
                }

                try:
                    ans_res = self.session.post(answer_url, json=payload, timeout=15)
                except Exception:
                    continue

                if ans_res.status_code == 200:
                    is_correct = ans_res.json().get("data", {}).get("is_correct")
                    if is_correct:
                        self.record_correct_answer(q_id, q_text, opt_id, opt_text)
                        break
                    elif str_qid:
                        self.wrong_attempts.setdefault(str_qid, set()).add(opt_id)

        self.flush_answers_to_disk()

        complete_url = f"{BASE_URL}/api/v1/chapters/{chapter_id}/complete"
        try:
            comp_res = self.session.post(complete_url, json={}, timeout=15)
            if comp_res.status_code == 200 and comp_res.json().get("success"):
                star_score = comp_res.json().get("data", {}).get("star_score", 5)
                self.send_log(
                    f"✔️ اكتمل شابتر: {html.escape(chapter_title)} ({star_score}★)"
                )
                self.session.post(
                    f"{BASE_URL}/api/v1/subjects/{self.subject_id}/achievements/unlock",
                    json={},
                    timeout=10,
                )
                return True
        except Exception:
            pass
        return False

    def complete_review(self, review_id, review_title=""):
        try:
            self.session.get(
                f"{BASE_URL}/api/v1/reviews/{review_id}/items", timeout=15
            )
            complete_url = f"{BASE_URL}/api/v1/reviews/{review_id}/complete"
            res = self.session.post(complete_url, json={}, timeout=15)
            if res.status_code == 200 and res.json().get("success"):
                self.send_log(f"✔️ اكتملت مراجعة: {html.escape(review_title)}")
                return True
        except Exception:
            pass
        return False

    def solve_test(self, test_id, test_title="", passing_score=80):
        max_attempts = 15
        for _ in range(1, max_attempts + 1):
            start_url = f"{BASE_URL}/api/v1/tests/{test_id}/start"
            try:
                res = self.session.post(start_url, json={}, timeout=15)
            except Exception:
                return False
            if res.status_code != 200:
                return False

            data = res.json().get("data", {})
            test_questions = data.get("test_questions", [])
            questions = data.get("questions", {})
            options_dict = data.get("options", {})

            current_choices = {}
            for tq in test_questions:
                tq_id = tq["id"]
                q_id = str(tq["question_id"])
                q_obj = questions.get(q_id, {})
                q_text = q_obj.get("question_text", "سؤال")
                opts = options_dict.get(q_id, [])
                if not opts:
                    continue

                ranked = self.predict_best_options(q_id, q_text, opts)
                selected_opt_id = ranked[0]["id"] if ranked else opts[0]["id"]
                selected_opt_text = next(
                    (o["text"] for o in opts if o["id"] == selected_opt_id), ""
                )
                current_choices[tq_id] = (
                    q_id,
                    selected_opt_id,
                    q_text,
                    selected_opt_text,
                )

                ans_url = f"{BASE_URL}/api/v1/tests/{test_id}/questions/{tq_id}/answer"
                try:
                    self.session.put(
                        ans_url, json={"selected_option_id": selected_opt_id}, timeout=15
                    )
                except Exception:
                    pass

            submit_url = f"{BASE_URL}/api/v1/tests/{test_id}/submit"
            try:
                sub_res = self.session.post(submit_url, json={}, timeout=15)
            except Exception:
                return False

            if sub_res.status_code == 200 and sub_res.json().get("success"):
                sub_data = sub_res.json().get("data", {})
                resp_info = sub_data.get("response", {})
                score = resp_info.get("total_score", 0)
                passed = resp_info.get("passed", False)

                for qr in sub_data.get("question_responses", []):
                    tq_id = qr.get("test_question_id")
                    is_correct = qr.get("is_correct")
                    if tq_id in current_choices:
                        q_id, chosen_opt, q_text, opt_text = current_choices[tq_id]
                        if is_correct:
                            self.record_correct_answer(q_id, q_text, chosen_opt, opt_text)
                        else:
                            self.wrong_attempts.setdefault(q_id, set()).add(chosen_opt)

                self.flush_answers_to_disk()

                if score == 100 or passed:
                    self.send_log(
                        f"🏆 تم اجتياز اختبار: {html.escape(test_title)} بنجاح"
                        f" ({score}%)!"
                    )
                    return True
            else:
                return False
        return False

    def run_auto(self):
        if not self.login():
            return

        if self.mode == "one" and self.target_chapter is not None:
            curriculum = self.get_curriculum()
            all_chapters = [
                item
                for unit in curriculum
                for item in unit.get("items", [])
                if item.get("item_type") == "chapter"
            ]
            total_ch = len(all_chapters)
            if 1 <= self.target_chapter <= total_ch:
                ch = all_chapters[self.target_chapter - 1]
                ok = self.solve_chapter(ch["id"], ch.get("title", ""))
                if ok:
                    if callable(self.on_finished):
                        self.on_finished(1)
                    self.send_log(f"🎉 تم إنجاز الفصل رقم ({self.target_chapter}) بنجاح!")
                else:
                    self.send_log(
                        f"⚠️ تعذر حل الفصل {self.target_chapter} (تأكد من إكمال الفصول"
                        " السابقة أولاً)."
                    )
            else:
                self.send_log(f"❌ رقم الفصل خارج النطاق المتاح (1 - {total_ch or 58}).")
            return

        processed_count = 0
        while self.max_items is None or processed_count < self.max_items:
            curriculum = self.get_curriculum()
            next_item = None
            for unit in curriculum:
                for item in unit.get("items", []):
                    if item.get("is_unlocked") and not item.get("is_completed"):
                        next_item = item
                        break
                if next_item:
                    break

            if not next_item:
                self.send_log(
                    "🎉 مبروك! تم الانتهاء من جميع الشباتر والمراجعات والاختبارات"
                    f" المفتوحة بالكامل! (الإجمالي: {processed_count})"
                )
                break

            item_id = next_item["id"]
            item_type = next_item.get("item_type")
            title = next_item.get("title", "")

            if item_type == "chapter":
                success = self.solve_chapter(item_id, title)
            elif item_type == "review":
                success = self.complete_review(item_id, title)
            elif item_type == "test":
                passing = next_item.get("passing_score", 80)
                success = self.solve_test(item_id, title, passing_score=passing)
            else:
                break

            if not success:
                self.send_log(f"⚠️ توقف الحل عند: {html.escape(title)}")
                break

            processed_count += 1

        if self.max_items is not None and processed_count >= self.max_items:
            self.send_log(
                f"🎉 تم إنجاز العدد المطلوب بنجاح! (الإجمالي: {processed_count})"
            )

        if processed_count > 0 and callable(self.on_finished):
            self.on_finished(processed_count)
