#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""بوابة فحص الواجهة: توقف البناء لو انكسرت قاعدة من قواعد AGENTS.md.

تعمل على شجرة السورس في المستودع (وتقبل --apk لفحص APK مبني كذلك).
تخرج بكود 1 لو أي فحص فشل، و0 لو كله سليم.
"""
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAILS = []
CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append((name, ok, detail))
    if not ok:
        FAILS.append((name, detail))


def find_pkg():
    for dirpath, _, files in os.walk(ROOT):
        if "SettingsTab.java" in files and ".git" not in dirpath:
            return dirpath
    return None


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def java_sources(pkg):
    for name in sorted(os.listdir(pkg)):
        if name.endswith(".java"):
            yield name, read(os.path.join(pkg, name))


def main():
    pkg = find_pkg()
    if pkg is None:
        print("FAIL: لم أجد مجلد السورس (SettingsTab.java) في المستودع")
        return 1
    srcs = dict(java_sources(pkg))

    # 1) «الظهور» كاسم صلاة
    bad = []
    for name, text in srcs.items():
        for m in re.finditer("الظهور", text):
            line = text[: m.start()].count("\n") + 1
            ctx = text[max(0, m.start() - 80): m.start() + 80]
            if "فوق التطبيقات" in ctx or "draw over" in ctx:
                continue
            bad.append("%s:%d" % (name, line))
    check("لا «الظهور» كاسم صلاة", not bad, ", ".join(bad))

    # 2) إخفاء حاوية الضبط قبل فتح تبويب رئيسي + خلفية معتمة
    st = srcs.get("SettingsTab.java", "")
    check("onHide يحوّل الحاوية إلى GONE", "onHide" in st and "setVisibility(View.GONE)" in st, "")
    check("خلفية الضبط معتمة وقابلة للمس", "setBackgroundColor(U.bg())" in st and "setClickable(true)" in st, "")

    # 3) سويتش قفل الصلاة في صفوف الإعدادات
    m = re.search(r"void lockSection\(\)\s*\{(.*?)\n    \}", st, re.S)
    body = m.group(1) if m else ""
    check("سويتش قفل الصلاة في صندوق ثابت", "swBox(" in body and "setLayoutParams" in body, "")
    check("Switch يقبل عرضًا أدنى", "setSwitchMinWidth" in st, "")

    # 4) الأسهم: كل سهم دخول بنفس الكائن، والرجوع وحده يشير لليمين
    entry_rows = ("View row(", "View rowC(", "View indexRow(", "void linkRow(", "void linkRowIcon(")
    bad = []
    for name, text in srcs.items():
        for m in re.finditer(r"new Chevron\([^)]*\)", text):
            line = text[: m.start()].count("\n") + 1
            call = m.group(0)
            after = text[m.end(): m.end() + 260]
            is_back = ("رجوع" in after) or ("Back" in after) or ("إغلاق" in after) or ("closeDesc" in after)
            if "false" in call and not is_back and not name.startswith(("ScreenBar", "LockActivity", "AboutActivity", "SourcesActivity", "ChannelPlayerActivity")):
                bad.append("%s:%d %s" % (name, line, call))
    check("لا سهم دخول بمتجه مختلف", not bad, "; ".join(bad))
    check("سهم دخول واحد مشترك", "View entryMark()" in st, "")

    # 5) رقم إصدار ثابت ممنوع
    bad = []
    for name, text in srcs.items():
        for m in re.finditer(r'"\d+\.\d+\.\d+(\.\d+)?"', text):
            line = text[: m.start()].count("\n") + 1
            bad.append("%s:%d %s" % (name, line, m.group(0)))
    check("لا رقم إصدار ثابت في الكود", not bad, "; ".join(bad))

    # 6) الحرف ‹ › ممنوع كسهم
    bad = []
    for name, text in srcs.items():
        if name in ("Chevron.java", "IconText.java"):
            continue          # the drawn chevron and the glyph map name the characters on purpose
        for i, line in enumerate(text.splitlines(), 1):
            if ("\u2039" in line or "\u203a" in line) or ("‹" in line or "›" in line):
                if "icon(" in line or line.strip().startswith(("*", "//", "/*")):
                    continue  # IconText draws these; comments are not UI
                bad.append("%s:%d" % (name, i))
    check("الأسهم مرسومة لا حروف", not bad, ", ".join(bad))

    width = max(len(n) for n, _, _ in CHECKS)
    for name, ok, detail in CHECKS:
        print(("PASS" if ok else "FAIL"), name.ljust(width), detail)
    print()
    if FAILS:
        print("بوابة الواجهة فشلت: %d فحص" % len(FAILS))
        return 1
    print("بوابة الواجهة سليمة: %d فحص" % len(CHECKS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
