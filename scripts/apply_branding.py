#!/usr/bin/env python3
"""
Ap thuong hieu + cai dat mac dinh 9Office len ma nguon LibreOffice core.

  python3 scripts/apply_branding.py --src <thu-muc-core>          # ap (chay lai nhieu lan van an toan)
  python3 scripts/apply_branding.py --src <thu-muc-core> --check  # chi kiem tra, khong sua

Nguyen tac:
  * Moi thay doi tim dung 1 cho trong file goc. Khong thay -> bao LOI va dung lai
    (nghia la phien ban LibreOffice khac voi ban da kiem tra, KHONG doan bua).
  * Da sua roi -> bao "DA CO" va bo qua (chay lai bao nhieu lan cung duoc).
  * Gia tri lay tu branding/branding.json.

File LibreOffice bi sua van giu giay phep MPL-2.0 cua LibreOffice.
"""
import argparse
import filecmp
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CFG = json.load(open(os.path.join(ROOT, "branding", "branding.json"), encoding="utf-8"))
P = CFG["product"]
LO = CFG["libreoffice"]
D = CFG["defaults"]

SRC = None
CHECK = False
ERRORS = []
COUNT = {"ok": 0, "skip": 0}
BUF = {}       # rel -> noi dung sau khi sua (trong bo nho)
GIT_OK = None


def log(kind, rel, what):
    print("  [%s] %s: %s" % (kind, rel, what))


def path(rel):
    return os.path.join(SRC, *rel.split("/"))


def pristine(rel):
    """Noi dung GOC cua file (tu git HEAD). Moi lan chay deu sua tu ban goc -> khong bao gio
    sua chong 2 lan, doi gia tri trong branding.json roi chay lai van dung."""
    global GIT_OK
    if GIT_OK is None:
        GIT_OK = subprocess.call(["git", "-C", SRC, "rev-parse", "HEAD"], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL) == 0
        if not GIT_OK:
            print("  [!] khong dung duoc git trong %s -> sua tren file hien tai" % SRC)
    if GIT_OK:
        try:
            data = subprocess.check_output(["git", "-C", SRC, "show", "HEAD:" + rel], stderr=subprocess.DEVNULL)
            return data.decode("utf-8")
        except subprocess.CalledProcessError:
            pass
    with open(path(rel), "r", encoding="utf-8", newline="") as fh:
        return fh.read()


def read(rel):
    if rel not in BUF:
        BUF[rel] = pristine(rel)
    return BUF[rel]


def write(rel, text):
    BUF[rel] = text


def flush():
    changed = same = 0
    for rel, text in sorted(BUF.items()):
        with open(path(rel), "r", encoding="utf-8", newline="") as fh:
            disk = fh.read()
        if disk == text:
            same += 1
            continue
        changed += 1
        if CHECK:
            ERRORS.append("%s: file tren dia khac ban can co (chua ap hoac ap ban cu)" % rel)
            log("CAN SUA", rel, "noi dung chua dung")
        else:
            with open(path(rel), "w", encoding="utf-8", newline="") as fh:
                fh.write(text)
    return changed, same


def nl(text):
    return "\r\n" if "\r\n" in text else "\n"


def fail(rel, what):
    ERRORS.append("%s: %s" % (rel, what))
    log("LOI", rel, what)


def done(rel, what, changed):
    if changed:
        COUNT["ok"] += 1
        log("OK", rel, what)
    else:
        COUNT["skip"] += 1
        log("DA CO", rel, what + " (ban goc da dung san)")


# ------------------------------------------------------------------ primitives
def replace_once(rel, old, new, what):
    """Thay `old` (phai xuat hien dung 1 lan) bang `new`. Neu `new` da co -> bo qua."""
    t = read(rel)
    n = nl(t)
    old = old.replace("\n", n)
    new = new.replace("\n", n)
    if new in t and (old not in t or old in new):
        return done(rel, what, False)
    c = t.count(old)
    if c != 1:
        return fail(rel, "%s -- tim thay %d cho (can dung 1)" % (what, c))
    write(rel, t.replace(old, new))
    done(rel, what, True)


def find_unique(t, s, rel, what):
    c = t.count(s)
    if c != 1:
        fail(rel, "%s -- moc '%s' xuat hien %d lan" % (what, s, c))
        return -1
    return t.index(s)


def set_prop(rel, prop, value, anchor=None, stop=None, what=None):
    """Dat <value> cua <prop oor:name="prop"> dau tien sau `anchor`
    (va truoc `stop` neu co). Them <value> neu prop chua co gia tri."""
    what = what or "%s = %s" % (prop, value)
    t = read(rel)
    n = nl(t)
    start = 0
    if anchor:
        start = find_unique(t, anchor, rel, what)
        if start < 0:
            return
    key = '<prop oor:name="%s"' % prop
    i = t.find(key, start)
    if i < 0:
        return fail(rel, what + " -- khong thay prop")
    if stop:
        j = t.find(stop, start + (len(anchor) if anchor else 0))
        if j >= 0 and j < i:
            return fail(rel, what + " -- prop nam ngoai khoi '%s'" % (anchor,))
    if not anchor and t.count(key) != 1:
        return fail(rel, what + " -- prop xuat hien %d lan, can moc" % t.count(key))
    e = t.find("</prop>", i)
    block = t[i:e]
    esc = value.replace("&", "&amp;").replace("<", "&lt;")
    m = re.search(r"<value(\s[^>]*)?/>|<value(\s[^>]*)?>(.*?)</value>", block, re.S)
    if m:
        attrs = m.group(1) or m.group(2) or ""
        if "install:module" in attrs or "xml:lang" in attrs:
            return fail(rel, what + " -- gia tri co dieu kien (%s), khong sua tu dong" % attrs.strip())
        if m.group(3) is not None and m.group(3) == esc:
            return done(rel, what, False)
        newblock = block[:m.start()] + "<value>%s</value>" % esc + block[m.end():]
    else:
        # chen truoc </prop>, thut dong theo dong <prop
        line_start = t.rfind("\n", 0, i) + 1
        indent = re.match(r"[ \t]*", t[line_start:i]).group(0)
        tail = block.rstrip()
        newblock = tail + n + indent + "  <value>%s</value>" % esc + n + indent
    write(rel, t[:i] + newblock + t[e:])
    done(rel, what, True)


def copy_file(src_abs, rel, what):
    dst = path(rel)
    if not os.path.isdir(os.path.dirname(dst)):
        return fail(rel, what + " -- thu muc dich khong ton tai")
    if os.path.exists(dst) and filecmp.cmp(src_abs, dst, shallow=False):
        COUNT["skip"] += 1
        return
    if CHECK:
        ERRORS.append("%s: chua thay hinh" % rel)
        return log("CAN SUA", rel, what)
    shutil.copyfile(src_abs, dst)
    COUNT["ok"] += 1
    log("OK", rel, what)


def create_file(rel, content, what):
    dst = path(rel)
    if os.path.exists(dst):
        with open(dst, "r", encoding="utf-8") as fh:
            if fh.read() == content:
                COUNT["skip"] += 1
                return log("DA CO", rel, what)
    if CHECK:
        ERRORS.append("%s: chua tao" % rel)
        return log("CAN SUA", rel, what)
    with open(dst, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)
    COUNT["ok"] += 1
    log("OK", rel, what)


def pt_to_mm100(pt):
    return int(round(pt * 2540.0 / 72.0))


# ------------------------------------------------------------------ cac nhom thay doi
def check_version():
    with open(path("configure.ac"), encoding="utf-8") as fh:
        t = fh.read()
    m = re.search(r"AC_INIT\(\[LibreOffice\],\[([0-9.]+)\]", t)
    v = m.group(1) if m else "?"
    print("Ma nguon LibreOffice phien ban %s (repo nay da kiem tra voi %s)" % (v, LO["version"]))
    if v != LO["version"]:
        print("  [!] Khac phien ban -- van thu ap, neu co LOI thi can cap nhat scripts/apply_branding.py")


def upstream_fixes():
    """Ban va lay tu LibreOffice ban moi hon (bo sung cho 26.8.3)."""
    print("== Ban va tu LibreOffice ban moi hon")
    # tdf#174154 (commit 379f34e7, co trong 27.2): Git for Windows 2.56+ dung moi truong UCRT64
    # (/ucrt64/bin) thay MINGW64 -> configure khong nhan ra che do WSL helper, bao
    # "no Visual Studio 2022 installation found".
    replace_once("configure.ac",
                 "if test -n \"$WSL_DISTRO_NAME\" && $(echo $PATH |grep -q -e mingw64 -e clangarm64); then",
                 "if test -n \"$WSL_DISTRO_NAME\" && $(echo $PATH |grep -q -e mingw64 -e ucrt64 -e clangarm64); then",
                 "tdf#174154: nhan Git Bash UCRT64 (Git for Windows 2.56+)")
    t = read("autogen.sh")
    old = "$ENV{PATH} =~ /mingw64/"
    if "mingw64|ucrt64" in t:
        done("autogen.sh", "tdf#174154: nhan Git Bash UCRT64", False)
    elif t.count(old) == 3:
        write("autogen.sh", t.replace(old, "$ENV{PATH} =~ /mingw64|ucrt64/"))
        done("autogen.sh", "tdf#174154: nhan Git Bash UCRT64 (3 cho)", True)
    else:
        fail("autogen.sh", "tdf#174154 -- tim thay %d cho '%s' (can 3)" % (t.count(old), old))

    # poppler 26.11 (thu vien doc PDF di kem) viet theo C++23, trong khi LibreOffice dich no bang
    # -std:c++20 -> MSVC 2022 bao loi C2760 o Annot.cc ("lambda khong co ()").
    # 1) dich rieng poppler bang -std:c++latest (giong cach poppler tu build voi MSVC, CMake C++23)
    replace_once("external/poppler/StaticLibrary_poppler.mk",
                 "$(eval $(call gb_StaticLibrary_add_cxxflags,poppler,\\\n\t/Zc:wchar_t- \\\n))",
                 "$(eval $(call gb_StaticLibrary_add_cxxflags,poppler,\\\n\t/Zc:wchar_t- \\\n\t-std:c++latest \\\n))",
                 "poppler: dich bang -std:c++latest (poppler 26.x can C++23)")
    # 2) va sua cu phap "[..] -> T {" thanh "[..]() -> T {" ngay khi giai nen (an toan voi moi MSVC)
    with open(os.path.join(ROOT, "branding", "upstream", "cxx23-lambda.pl"), encoding="utf-8") as fh:
        create_file("external/poppler/cxx23-lambda.pl", fh.read(), "script sua lambda C++23 cho MSVC")
    t = read("external/poppler/UnpackedTarball_poppler.mk")
    hook = ("\n# 9Office: poppler 26.x dung lambda kieu C++23 \"[..] -> T {\"; them \"()\" cho MSVC\n"
            "$(eval $(call gb_UnpackedTarball_set_post_action,poppler,\\\n"
            "\t$(PERL) $(SRCDIR)/external/poppler/cxx23-lambda.pl \\\n))\n")
    anchor = "# vim: set noet sw=4 ts=4:"
    if "cxx23-lambda.pl" in t:
        done("external/poppler/UnpackedTarball_poppler.mk", "poppler: sua lambda C++23 khi giai nen", False)
    elif t.count(anchor) == 1:
        write("external/poppler/UnpackedTarball_poppler.mk", t.replace(anchor, hook.lstrip("\n") + "\n" + anchor))
        done("external/poppler/UnpackedTarball_poppler.mk", "poppler: sua lambda C++23 khi giai nen", True)
    else:
        fail("external/poppler/UnpackedTarball_poppler.mk", "khong thay dong cuoi '%s'" % anchor)


def overlay():
    print("== Hinh anh (icon, anh bo cai MSI)")
    base = os.path.join(ROOT, "branding", "overlay")
    for dp, _, files in os.walk(base):
        for f in sorted(files):
            a = os.path.join(dp, f)
            rel = os.path.relpath(a, base).replace(os.sep, "/")
            copy_file(a, rel, "thay hinh")


def ui_defaults():
    print("== Cai dat mac dinh (giao dien, ngon ngu, phong chu, dinh dang luu)")
    X = "officecfg/registry/schema/org/openoffice/"
    U = "officecfg/registry/data/org/openoffice/"

    # Ngon ngu giao dien + ngon ngu tai lieu (kiem tra chinh ta tieng Viet)
    set_prop(X + "Office/Linguistic.xcs", "UILocale", D["ui_locale"])
    set_prop(X + "Office/Linguistic.xcs", "DefaultLocale", D["document_locale"])

    # Tat quyen gop, meo moi ngay, canh bao luu dinh dang khac ODF
    set_prop(X + "Office/Common.xcs", "ShowDonation", "false")
    set_prop(X + "Office/Common.xcs", "ShowTipOfTheDay", "false")
    set_prop(X + "Office/Common.xcs", "WarnAlienFormat", "false")
    for p in ("Donate", "GetInvolved", "WhatsNew"):
        set_prop(X + "Office/UI/Infobar.xcs", p, "false")
    set_prop(X + "Setup.xcs", "WhatsNew", "false", what="WhatsNew = false (khong hien hop thoai chao/what's new cua LibreOffice)")

    # Giao dien sang/toi: mac dinh LibreOffice la "Tu dong" (theo che do toi cua Windows).
    # 9Office ep giao dien sang; nguoi dung van doi duoc trong Cong cu > Tuy chon > Giao dien.
    mode = D.get("appearance", "light")
    modes = {"auto": ("0", "COLOR_SCHEME_LIBREOFFICE_AUTOMATIC", "tu dong theo Windows"),
             "light": ("1", "COLOR_SCHEME_LIBREOFFICE_LIGHT", "sang"),
             "dark": ("2", "COLOR_SCHEME_LIBREOFFICE_DARK", "toi")}
    if mode not in modes:
        fail("branding/branding.json", "appearance = '%s' (chi nhan auto/light/dark)" % mode)
    else:
        num, scheme, name = modes[mode]
        set_prop(X + "Office/Common.xcs", "ApplicationAppearance", num,
                 what="ApplicationAppearance = %s (giao dien %s)" % (num, name))
        set_prop(U + "Office/UI.xcu", "CurrentColorScheme", scheme,
                 anchor='<node oor:name="ColorScheme">', stop='<node oor:name="ColorSchemes">',
                 what="CurrentColorScheme = %s" % scheme)

    # Luu mac dinh .docx / .xlsx / .pptx
    for node, filt in (("com.sun.star.text.TextDocument", D["save_formats"]["writer"]),
                       ("com.sun.star.sheet.SpreadsheetDocument", D["save_formats"]["calc"]),
                       ("com.sun.star.presentation.PresentationDocument", D["save_formats"]["impress"])):
        set_prop(U + "Setup.xcu", "ooSetupFactoryDefaultFilter", filt,
                 anchor='<node oor:name="%s" oor:op="replace"' % node, stop="</node>",
                 what="%s luu mac dinh: %s" % (node.split(".")[-1], filt))

    # Phong chu mac dinh Writer (nhom Western)
    anchor = '<group oor:name="DefaultFont">'
    for p in ("Standard", "Heading", "List", "Caption", "Index"):
        set_prop(X + "Office/Writer.xcs", p, D["font"], anchor=anchor, stop="</group>",
                 what="DefaultFont/%s = %s" % (p, D["font"]))
    sizes = {"StandardHeight": D["font_size_pt"], "HeadingHeight": D["heading_size_pt"],
             "ListHeight": D["font_size_pt"], "CaptionHeight": D["caption_size_pt"],
             "IndexHeight": D["font_size_pt"]}
    for p, pt in sizes.items():
        set_prop(X + "Office/Writer.xcs", p, str(pt_to_mm100(pt)), anchor=anchor, stop="</group>",
                 what="DefaultFont/%s = %spt" % (p, pt))

    # Don vi do mac dinh: cm (ke ca khi Windows dat vung en-US dung inch)
    set_prop(X + "Office/Writer.xcs", "MeasureUnit", "2", what="Writer: don vi do = cm")
    for mod in ("Calc", "Impress", "Draw"):
        set_prop(X + "Office/%s.xcs" % mod, "NonMetric", "2", anchor='<group oor:name="MeasureUnit">',
                 stop="</group>", what="%s: don vi do = cm" % mod)

    # Giao dien dang Tab (ribbon) cho Writer/Calc/Impress/Draw
    if D.get("tabbed_ui"):
        tm = U + "Office/UI/ToolbarMode.xcu"
        hide = {
            "Writer": ["standardbar", "textobjectbar"],
            "Calc": ["standardbar", "formatobjectbar"],
            "Impress": ["standardbar", "toolbar", "commontaskbar"],
            "Draw": ["standardbar", "toolbar"],
        }
        for app, bars in hide.items():
            set_prop(tm, "Active", "notebookbar.ui", anchor='<node oor:name="%s" oor:op="replace">' % app,
                     stop="<node oor:name=\"Modes\">", what="%s: giao dien Tab" % app)
            ws = U + "Office/UI/%sWindowState.xcu" % app
            for b in bars:
                set_prop(ws, "Visible", "false",
                         anchor='<node oor:name="private:resource/toolbar/%s" oor:op="replace">' % b,
                         stop="</node>", what="%s: an thanh cong cu %s (da co tab)" % (app, b))

    # Nut "Website" trong hop thoai Gioi thieu
    replace_once("postprocess/CustomTarget_registry.mk",
                 "-e 's,$${STARTCENTER_INFO_URL},https://www.libreoffice.org/,g' \\",
                 "-e 's,$${STARTCENTER_INFO_URL},%s,g' \\" % P["website"],
                 "nut Website -> %s" % P["website"])


COMMANDS_XCU = """<?xml version="1.0" encoding="UTF-8"?>
<!--
 * 9Office: cac lenh bi an trong menu (quyen gop / tham gia / phan hoi cho
 * cong dong LibreOffice, khong phu hop ban phan phoi rieng).
 *
 * This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/.
-->
<!DOCTYPE oor:component-data SYSTEM "../../../../component-update.dtd">
<oor:component-data xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" oor:name="Commands" oor:package="org.openoffice.Office">
  <node oor:name="Execute">
    <node oor:name="Disabled">
%s    </node>
  </node>
</oor:component-data>
"""


def disabled_commands():
    print("== An cac lenh Quyen gop / Tham gia / Gui phan hoi")
    items = ""
    for i, c in enumerate(D["disabled_commands"], 1):
        items += ('      <node oor:name="n9o%d" oor:op="replace">\n'
                  '        <prop oor:name="Command">\n          <value>%s</value>\n        </prop>\n'
                  "      </node>\n" % (i, c))
    create_file("officecfg/registry/data/org/openoffice/Office/Commands.xcu", COMMANDS_XCU % items,
                "tao Commands.xcu (%s)" % ", ".join(D["disabled_commands"]))
    replace_once("officecfg/Configuration_officecfg.mk",
                 "\torg/openoffice/Office/Canvas.xcu \\\n",
                 "\torg/openoffice/Office/Canvas.xcu \\\n\torg/openoffice/Office/Commands.xcu \\\n",
                 "dang ky Commands.xcu")
    replace_once("postprocess/CustomTarget_registry.mk",
                 "\t$(postprocess_XCU)/Office/Calc.xcu \\\n",
                 "\t$(postprocess_XCU)/Office/Calc.xcu \\\n\t$(postprocess_XCU)/Office/Commands.xcu \\\n",
                 "dua Commands.xcu vao main.xcd")


def code_changes():
    print("== Ma nguon C++")
    replace_once("i18nutil/source/utility/paper.cxx",
                 "    return PaperInfo::getDefaultPaperForLocale(aSysLocale);\n}",
                 "    // 9Office: kho giay mac dinh luon la A4 (Viet Nam), ke ca khi Windows dat vung en-US\n"
                 "    (void)aSysLocale;\n"
                 "    return PaperInfo(PAPER_A4);\n}",
                 "kho giay mac dinh A4")
    replace_once("cui/source/dialogs/about.cxx",
                 "    return aCopyrightString;\n}",
                 "    // 9Office: thong bao nguon ma theo giay phep MPL-2.0\n"
                 "    aCopyrightString += u\"\\n%s source code: %s\"_ustr;\n\n"
                 "    return aCopyrightString;\n}" % (P["name"], P["source_url"]),
                 "hop thoai Gioi thieu: dong ma nguon")


def installer():
    print("== Bo cai MSI")
    lst = "instsetoo_native/util/openoffice.lst.in"
    replace_once(lst, "            WINDOWSBASISROOTNAME LibreOffice\n",
                 "            WINDOWSBASISROOTNAME %s\n" % P["name"],
                 "thu muc cai: C:\\Program Files\\%s" % P["name"])
    replace_once(lst, "\nLibreOffice\n{\n", "\n%s\n{\n" % P["name"],
                 "ten muc san pham trong openoffice.lst = %s" % P["name"])
    for kind in ("downloadname    LibreOffice_{productversion}_{os}_install_{languages}",
                 "langpackdownloadname    LibreOffice_{productversion}_languagepack_{os}_install_{languages}",
                 "helppackdownloadname    LibreOffice_{productversion}_helppack_{os}_install_{languages}"):
        replace_once(lst, "        %s\n" % kind,
                     "        %s\n" % kind.replace("LibreOffice_", P["name"] + "_"),
                     "ten file: " + kind.split()[0])

    replace_once("instsetoo_native/inc_openoffice/windows/msi_templates/codes.txt",
                 '[UPGRADECODE]\nen-US = "{4B17E523-5D91-4E69-BD96-7FD81CFA81BB}"',
                 '[UPGRADECODE]\nen-US = "%s"' % LO["msi_upgrade_code"],
                 "UpgradeCode rieng (khong dung/ghi de LibreOffice that)")

    replace_once("solenv/bin/modules/installer/windows/msiglobal.pm",
                 "my $sourcestring = $componentname . \"_\" . $allvariables->{'PRODUCTVERSION'};",
                 "my $sourcestring = $allvariables->{'PRODUCTNAME'} . \"_\" . $componentname . \"_\" . $allvariables->{'PRODUCTVERSION'}; # 9Office: GUID component rieng",
                 "GUID component rieng theo ten san pham")

    replace_once("instsetoo_native/inc_openoffice/windows/msi_templates/Property.idt",
                 "VC_REDIST\t1\n",
                 "VC_REDIST\t1\nUI_LANGS\ten_US,%s\n" % LO["ui_langs"].replace("-", "_"),
                 "luon cai giao dien en-US + %s (UI_LANGS)" % LO["ui_langs"])

    replace_once("scp2/source/ooo/registryitem_ooo.scp",
                 '    Value = "The Document Foundation for the LibreOffice Community";',
                 '    Value = "%s";' % P["vendor"],
                 "Publisher trong Programs and Features")
    replace_once("scp2/source/ooo/folderitem_ooo.ulf",
                 'en-US = "LibreOffice, the office productivity suite provided by The Document Foundation. See https://www.documentfoundation.org"',
                 'en-US = "%s - %s (%s). Based on LibreOffice."' % (P["name"], "office suite", P["website"]),
                 "tooltip shortcut")
    ulf = "instsetoo_native/inc_openoffice/windows/msi_languages/Property.ulf"
    for key, old, new in (("OOO_ARPCONTACTTEMPLATE", "LibreOffice Community", P["vendor"]),
                          ("OOO_ARPHELPLINKTEMPLATE", "https://www.libreoffice.org/get-help", P["website"]),
                          ("OOO_ARPURLINFOABOUTTEMPLATE", "https://www.libreoffice.org/", P["website"]),
                          ("OOO_ARPURLUPDATEINFOTEMPLATE", "https://www.libreoffice.org/download", P["website"])):
        replace_once(ulf, '[%s]\nen-US = "%s"' % (key, old), '[%s]\nen-US = "%s"' % (key, new), key)


def main():
    global SRC, CHECK
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="thu muc ma nguon LibreOffice core")
    ap.add_argument("--check", action="store_true", help="chi kiem tra da ap du chua")
    a = ap.parse_args()
    SRC = os.path.abspath(a.src)
    CHECK = a.check
    if not os.path.isfile(path("configure.ac")) or not os.path.isdir(path("officecfg")):
        sys.exit("Khong phai thu muc LibreOffice core: %s" % SRC)
    check_version()
    upstream_fixes()
    overlay()
    ui_defaults()
    disabled_commands()
    code_changes()
    installer()
    changed, same = flush() if not ERRORS else (0, 0)
    print()
    if ERRORS:
        print("CO %d VAN DE:" % len(ERRORS))
        for e in ERRORS:
            print("  - " + e)
        sys.exit(1)
    print("Xong: %d thay doi; %d file vua ghi, %d file da dung san (khong phai build lai)."
          % (COUNT["ok"], changed, same))


if __name__ == "__main__":
    main()
