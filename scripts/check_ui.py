#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""بوابة فحص الواجهة على الـAPK المبني.

تقرأ ملف APK (أو تنزّله من آخر إصدار) وتفحص جدول النصوص في classes.dex،
وتوقف البناء لو انكسرت قاعدة من قواعد AGENTS.md.

    python3 scripts/check_ui.py --apk v.apk
    python3 scripts/check_ui.py            # ينزّل آخر أصل APK من آخر Release

ملاحظة صدق: هذا المستودع لا يحتوي شجرة سورس أندرويد، فالبوابة تفحص الـAPK
المبني نفسه (dex) لا السورس. ما لا يمكن فحصه من الـdex (مثل شرط visibility
بين حاويتين) موثّق هنا كحد معروف بدل ادعاء فحصه.
"""
import argparse
import io
import json
import os
import re
import struct
import sys
import urllib.request
import zipfile

REPO = "heshamman17-oss/Heshamtech"
FAILS = []
CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append((name, ok, detail))
    if not ok:
        FAILS.append((name, detail))


def uleb(data, off):
    result = shift = 0
    while True:
        b = data[off]
        off += 1
        result |= (b & 0x7F) << shift
        if not (b & 0x80):
            return result, off
        shift += 7


def dex_strings(data):
    string_ids_size, string_ids_off = struct.unpack_from("<II", data, 56)
    out = []
    for i in range(string_ids_size):
        off = struct.unpack_from("<I", data, string_ids_off + 4 * i)[0]
        _, p = uleb(data, off)
        end = data.index(b"\x00", p)
        out.append(data[p:end].decode("utf-8", "replace"))
    return out


def apk_strings(path):
    strings = []
    dex_only = []
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if name.startswith("classes") and name.endswith(".dex"):
                part = dex_strings(z.read(name))
                strings.extend(part)
                dex_only.extend(part)
        for name in z.namelist():
            if name.endswith(".json") or name.endswith(".txt"):
                try:
                    strings.append(z.read(name).decode("utf-8", "replace"))
                except Exception:
                    pass
    return strings, dex_only


def latest_apk(dest="/tmp/latest.apk"):
    url = "https://api.github.com/repos/%s/releases?per_page=5" % REPO
    with urllib.request.urlopen(url, timeout=60) as r:
        releases = json.load(r)
    for rel in releases:
        for asset in rel.get("assets", []):
            if asset["name"].endswith(".apk"):
                with urllib.request.urlopen(asset["browser_download_url"], timeout=300) as r, open(dest, "wb") as f:
                    f.write(r.read())
                print("نزّلت %s من %s" % (asset["name"], rel["tag_name"]))
                return dest
    raise SystemExit("FAIL: لا يوجد أصل APK في أي إصدار")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apk", default=None)
    args = ap.parse_args()
    path = args.apk or os.environ.get("APK_PATH") or latest_apk()
    if not os.path.exists(path):
        print("FAIL: الملف غير موجود:", path)
        return 1
    strings, dex_only = apk_strings(path)
    joined = "\n".join(strings)

    # 1) «الظهور» كاسم صلاة: مسموح فقط داخل جملة صلاحية «فوق التطبيقات»
    bad = [s for s in strings if "الظهور" in s and "فوق التطبيقات" not in s and "draw over" not in s]
    check("لا «الظهور» كاسم صلاة", not bad, "; ".join(s[:60] for s in bad[:3]))

    # 2) رقم إصدار بأربعة أجزاء في أي نص
    four = sorted({m.group(0) for s in strings for m in [re.search(r"\b10\.0\.0\.\d+\b", s)] if m})
    check("لا رقم إصدار بأربعة أجزاء", not four, ", ".join(four[:5]))

    # 3) الأسهم مرسومة: لا ‹ › في نصوص الـAPK
    # الحرف المفرد مسموح: IconText يحوّل ‹ › إلى أشكال مرسومة. الممنوع حرف داخل تسمية واجهة.
    guille = [s for s in dex_only if ("‹" in s or "›" in s) and len(s.strip()) > 2]
    check("الأسهم مرسومة لا حروف", not guille, "; ".join(s[:40] for s in guille[:3]))

    # 4) سويتش قفل الصلاة: صندوق ثابت + نص الصف
    check("سويتش قفل الصلاة في صندوق ثابت", "setSwitchMinWidth" in joined, "setSwitchMinWidth")
    check("نص صف قفل التطبيقات موجود", "قفل التطبيقات وقت الصلاة" in joined, "")

    # 5) حاوية الضبط تُخفى عند مغادرة التبويب
    check("دورة حياة التبويب تُخفي الحاوية", "onHide" in joined and "setVisibility" in joined, "onHide + setVisibility")

    # 6) رقم الإصدار يُقرأ من الحزمة لا نصًا ثابتًا
    check("قراءة الإصدار من PackageInfo", "getPackageInfo" in joined, "getPackageInfo")

    width = max(len(n) for n, _, _ in CHECKS)
    for name, ok, detail in CHECKS:
        print(("PASS" if ok else "FAIL"), name.ljust(width), detail)
    print()
    if FAILS:
        print("بوابة الواجهة فشلت: %d من %d" % (len(FAILS), len(CHECKS)))
        return 1
    print("بوابة الواجهة سليمة: %d فحص على %s" % (len(CHECKS), os.path.basename(path)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
