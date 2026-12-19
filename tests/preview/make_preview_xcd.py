#!/usr/bin/env python3
"""
Chi dung de XEM TRUOC tren Linux: sinh 1 file .xcd chua cung cac cai dat mac dinh
ma scripts/apply_branding.py dua vao ma nguon, de thu tren LibreOffice da cai san
(chep vao <LibreOffice>/share/registry/ roi mo len). Ban build Windows that KHONG dung file nay.

  python3 tests/preview/make_preview_xcd.py > 9office-preview.xcd
"""
import json
import os
from xml.sax.saxutils import escape

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CFG = json.load(open(os.path.join(ROOT, "branding", "branding.json"), encoding="utf-8"))
P, D = CFG["product"], CFG["defaults"]


def prop(name, value, typ=None):
    t = ' oor:type="%s"' % typ if typ else ""
    return '<prop oor:name="%s" oor:op="fuse"%s><value>%s</value></prop>' % (name, t, escape(str(value)))


def node(name, *children, op="fuse"):
    return '<node oor:name="%s" oor:op="%s">%s</node>' % (escape(name), op, "".join(children))


def comp(package, name, *children):
    return '<oor:component-data oor:package="%s" oor:name="%s">%s</oor:component-data>\n' % (
        package, name, "".join(children))


def mm100(pt):
    return int(round(pt * 2540.0 / 72.0))


out = ['<?xml version="1.0" encoding="UTF-8"?>\n<oor:data xmlns:xs="http://www.w3.org/2001/XMLSchema" '
       'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:oor="http://openoffice.org/2001/registry">\n'
       '<dependency file="main"/>\n']
out.append(comp("org.openoffice", "Setup",
                node("Product", prop("ooName", P["name"]), prop("WhatsNew", "false")),
                node("Office", node("Factories",
                     node("com.sun.star.text.TextDocument", prop("ooSetupFactoryDefaultFilter", D["save_formats"]["writer"])),
                     node("com.sun.star.sheet.SpreadsheetDocument", prop("ooSetupFactoryDefaultFilter", D["save_formats"]["calc"])),
                     node("com.sun.star.presentation.PresentationDocument", prop("ooSetupFactoryDefaultFilter", D["save_formats"]["impress"]))))))
out.append(comp("org.openoffice.Office", "Linguistic",
                node("General", prop("UILocale", D["ui_locale"]), prop("DefaultLocale", D["document_locale"]))))
out.append(comp("org.openoffice.Office", "Common",
                node("Misc", prop("ShowDonation", "false"), prop("ShowTipOfTheDay", "false")),
                node("Save", node("Document", prop("WarnAlienFormat", "false"))),
                node("Help", node("StartCenter", prop("InfoURL", P["website"])))))
out.append(comp("org.openoffice.Office.UI", "Infobar",
                node("Enabled", prop("Donate", "false"), prop("GetInvolved", "false"), prop("WhatsNew", "false"))))
out.append(comp("org.openoffice.Office", "Writer",
                node("DefaultFont", *[prop(p, D["font"]) for p in ("Standard", "Heading", "List", "Caption", "Index")],
                     prop("StandardHeight", mm100(D["font_size_pt"])), prop("HeadingHeight", mm100(D["heading_size_pt"])),
                     prop("ListHeight", mm100(D["font_size_pt"])), prop("CaptionHeight", mm100(D["caption_size_pt"])),
                     prop("IndexHeight", mm100(D["font_size_pt"])))))
hide = {"Writer": ["standardbar", "textobjectbar"], "Calc": ["standardbar", "formatobjectbar"],
        "Impress": ["standardbar", "toolbar", "commontaskbar"], "Draw": ["standardbar", "toolbar"]}
out.append(comp("org.openoffice.Office.UI", "ToolbarMode",
                node("Applications", *[node(a, prop("Active", "notebookbar.ui")) for a in hide])))
for app, bars in hide.items():
    out.append(comp("org.openoffice.Office.UI", app + "WindowState",
                    node("UIElements", node("States", *[node("private:resource/toolbar/" + b, prop("Visible", "false"))
                                                       for b in bars]))))
out.append(comp("org.openoffice.Office", "Commands",
                node("Execute", node("Disabled", *[node("n9o%d" % i, prop("Command", c), op="replace")
                                                   for i, c in enumerate(D["disabled_commands"], 1)]))))
out.append("</oor:data>\n")
print("".join(out), end="")
