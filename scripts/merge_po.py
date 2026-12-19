#!/usr/bin/env python3
"""
Ban dich tieng Viet bo sung cho giao dien 9Office.

LibreOffice tieng Viet moi dich ~62% giao dien (Writer chi ~38%), nen 9Office kem
ban dich bo sung trong l10n/vi/ (cung cau truc voi translations/source/vi/ cua LibreOffice).

  # gop vao ma nguon truoc khi build (build.sh tu goi):
  python3 scripts/merge_po.py --src <core>

  # (sau do tu dung lai ban dich co san cho cac chuoi trung nhau giua cac module; tat bang --no-tm)

  # xuat cac chuoi CHUA dich ra l10n/todo/ de dich tiep:
  python3 scripts/merge_po.py --src <core> --export-todo l10n/todo

Khop theo (msgctxt, msgid). Chay lai nhieu lan van an toan.
"""
import argparse
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LANG = "vi"


def unq(lines):
    out = ""
    for ln in lines:
        m = re.match(r'^\s*(?:msgctxt|msgid|msgstr)?\s*"(.*)"\s*$', ln)
        if not m:
            continue
        s = m.group(1)
        out += re.sub(r'\\(.)', lambda x: {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(x.group(1), "\\" + x.group(1)), s)
    return out


def q(s):
    return '"%s"' % s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t")


def parse(text):
    """Tra ve list block; moi block: dict(lines, ctxt, id, str, fuzzy, idx_str_start, idx_str_end)."""
    blocks = []
    for raw in re.split(r"\n\s*\n", text):
        lines = raw.split("\n")
        b = {"lines": lines, "ctxt": None, "id": None, "str": None, "fuzzy": False, "plural": False}
        cur = None
        parts = {"msgctxt": [], "msgid": [], "msgstr": []}
        span = {}
        for i, ln in enumerate(lines):
            if ln.startswith("#,") and "fuzzy" in ln:
                b["fuzzy"] = True
            if ln.startswith("msgid_plural") or ln.startswith("msgstr["):
                b["plural"] = True
            m = re.match(r"^(msgctxt|msgid|msgstr)\s", ln)
            if m:
                cur = m.group(1)
                span[cur] = [i, i]
                parts[cur].append(ln)
            elif ln.startswith('"') and cur:
                parts[cur].append(ln)
                span[cur][1] = i
            else:
                cur = None
        if parts["msgid"]:
            b["ctxt"] = unq(parts["msgctxt"]) if parts["msgctxt"] else ""
            b["id"] = unq(parts["msgid"])
            b["str"] = unq(parts["msgstr"])
            b["span"] = span.get("msgstr")
        blocks.append(b)
    return blocks


def rebuild(b, new_str):
    lines = list(b["lines"])
    s, e = b["span"]
    lines[s:e + 1] = ["msgstr " + q(new_str)]
    out = []
    for ln in lines:
        if ln.startswith("#,") and "fuzzy" in ln:
            flags = [f.strip() for f in ln[2:].split(",") if f.strip() and f.strip() != "fuzzy"]
            if flags:
                out.append("#, " + ", ".join(flags))
            continue
        out.append(ln)
    return "\n".join(out)


def plural_str0(b):
    """msgstr[0] cua block so nhieu (tieng Viet chi co 1 dang so nhieu: nplurals=1)."""
    out, on = [], False
    for ln in b["lines"]:
        if ln.startswith("msgstr[0]"):
            on = True
            out.append(ln[len("msgstr[0]"):])
        elif on and ln.startswith('"'):
            out.append(ln)
        else:
            on = False
    return unq(out)


def rebuild_plural(b, new_str):
    out, skip = [], False
    for ln in b["lines"]:
        if ln.startswith("msgstr["):
            if not skip:
                out.append("msgstr[0] " + q(new_str))
            skip = True
            continue
        if skip and ln.startswith('"'):
            continue
        skip = False
        if ln.startswith("#,") and "fuzzy" in ln:
            flags = [f.strip() for f in ln[2:].split(",") if f.strip() and f.strip() != "fuzzy"]
            if flags:
                out.append("#, " + ", ".join(flags))
            continue
        out.append(ln)
    return "\n".join(out)


def fix_header(blocks):
    """Mot so file cua LibreOffice (vd. sdext) chua co ai dich nen header thieu Plural-Forms;
    msgfmt bao loi neu co ban dich so nhieu ma header khong khai bao -> them vao."""
    for b in blocks:
        if b["id"] == "" and b["str"] is not None:
            lines = b["lines"]
            body = "\n".join(lines)
            add = []
            if "Plural-Forms:" not in body:
                add.append('"Plural-Forms: nplurals=1; plural=0;\\n"')
            if '"Language:' not in body:
                add.append('"Language: %s\\n"' % LANG)
            if add:
                last = max(i for i, ln in enumerate(lines) if ln.startswith('"'))
                lines[last + 1:last + 1] = add
            return


def load_overlay(path):
    m = {}
    for b in parse(open(path, encoding="utf-8").read()):
        if not b["id"]:
            continue
        if b["plural"]:
            s0 = plural_str0(b)
            if s0:
                m[(b["ctxt"], b["id"])] = ("plural", s0)
        elif b["str"]:
            m[(b["ctxt"], b["id"])] = b["str"]
    return m


def merge(src):
    tdir = os.path.join(src, "translations", "source", LANG)
    odir = os.path.join(ROOT, "l10n", LANG)
    if not os.path.isdir(odir):
        print("Khong co ban dich bo sung (l10n/%s) -- bo qua" % LANG)
        return 0
    if not os.path.isdir(tdir):
        print("[LOI] khong thay %s (chua tai submodule translations?)" % tdir)
        return 1
    tot_new = tot_same = tot_miss = 0
    for dp, _, files in os.walk(odir):
        for f in sorted(files):
            if not f.endswith(".po"):
                continue
            rel = os.path.relpath(os.path.join(dp, f), odir)
            target = os.path.join(tdir, rel)
            ov = load_overlay(os.path.join(dp, f))
            if not os.path.exists(target):
                print("  [!] %s: khong co trong translations (bo qua %d chuoi)" % (rel, len(ov)))
                tot_miss += len(ov)
                continue
            text = open(target, encoding="utf-8", newline="").read()
            crlf = "\r\n" in text
            if crlf:
                text = text.replace("\r\n", "\n")
            blocks = parse(text)
            used = set()
            new = same = 0
            need_plural_hdr = False
            for i, b in enumerate(blocks):
                k = (b["ctxt"], b["id"])
                if b["id"] and b["plural"] and isinstance(ov.get(k), tuple):
                    used.add(k)
                    if plural_str0(b) == ov[k][1] and not b["fuzzy"]:
                        same += 1
                        continue
                    blocks[i]["lines"] = rebuild_plural(b, ov[k][1]).split("\n")
                    new += 1
                    need_plural_hdr = True
                    continue
                if b["id"] and not b["plural"] and k in ov and not isinstance(ov[k], tuple):
                    used.add(k)
                    if b["str"] == ov[k] and not b["fuzzy"]:
                        same += 1
                        continue
                    blocks[i]["lines"] = rebuild(b, ov[k]).split("\n")
                    new += 1
            if need_plural_hdr:
                fix_header(blocks)
            if new:
                out = "\n\n".join("\n".join(b["lines"]) for b in blocks)
                if crlf:
                    out = out.replace("\n", "\r\n")
                with open(target, "w", encoding="utf-8", newline="") as fh:
                    fh.write(out)
            miss = len(ov) - len(used)
            print("  %-45s +%d moi, %d da co, %d khong khop" % (rel, new, same, miss))
            tot_new += new
            tot_same += same
            tot_miss += miss
    print("Ban dich bo sung: %d chuoi moi, %d da co, %d khong khop (chuoi da doi o ban LibreOffice nay)"
          % (tot_new, tot_same, tot_miss))
    return 0


def _norm(s):
    return s.replace("~", "").replace("_", "")


def tm_fill(src):
    """Chuoi CHUA dich nhung cung cau tieng Anh da duoc dich o module khac -> dung lai ban dich do
    (ban dich pho bien nhat). Giu dong nhat thuat ngu voi phan LibreOffice da dich."""
    tdir = os.path.join(src, "translations", "source", LANG)
    if not os.path.isdir(tdir):
        return 1
    files = []
    for dp, _, fs in os.walk(tdir):
        for f in sorted(fs):
            rel = os.path.relpath(os.path.join(dp, f), tdir)
            if f.endswith(".po") and not rel.startswith("helpcontent2"):
                files.append(os.path.join(dp, f))
    exact, loose = {}, {}
    parsed = {}
    for p in files:
        text = open(p, encoding="utf-8", newline="").read()
        parsed[p] = text
        for b in parse(text.replace("\r\n", "\n")):
            if b["id"] and b["str"] and not b["fuzzy"] and not b["plural"]:
                exact.setdefault(b["id"], {}).setdefault(b["str"], 0)
                exact[b["id"]][b["str"]] += 1
                loose.setdefault(_norm(b["id"]), {}).setdefault(_norm(b["str"]), 0)
                loose[_norm(b["id"])][_norm(b["str"])] += 1
    best = lambda d: max(d.items(), key=lambda kv: kv[1])[0]
    n_exact = n_loose = 0
    for p in files:
        text = parsed[p]
        crlf = "\r\n" in text
        blocks = parse(text.replace("\r\n", "\n"))
        changed = False
        for i, b in enumerate(blocks):
            if not b["id"] or b["plural"] or (b["str"] and not b["fuzzy"]):
                continue
            new = None
            if b["id"] in exact:
                new = best(exact[b["id"]])
                n_exact += 1
            elif _norm(b["id"]) in loose and _norm(b["id"]) != b["id"]:
                t = best(loose[_norm(b["id"])])
                mark = "~" if "~" in b["id"] else "_"
                new = mark + t
                n_loose += 1
            elif _norm(b["id"]) in loose:
                new = best(loose[_norm(b["id"])])
                n_loose += 1
            if new is not None:
                blocks[i]["lines"] = rebuild(b, new).split("\n")
                changed = True
        if changed:
            out = "\n\n".join("\n".join(b["lines"]) for b in blocks)
            if crlf:
                out = out.replace("\n", "\r\n")
            with open(p, "w", encoding="utf-8", newline="") as fh:
                fh.write(out)
    print("Dung lai ban dich co san cho chuoi trung: %d (giong het) + %d (khac ky tu tat ~/_)" % (n_exact, n_loose))
    return 0


def export_todo(src, outdir):
    tdir = os.path.join(src, "translations", "source", LANG)
    n_files = n_str = 0
    for dp, _, files in os.walk(tdir):
        for f in sorted(files):
            if not f.endswith(".po"):
                continue
            rel = os.path.relpath(os.path.join(dp, f), tdir)
            if rel.startswith("helpcontent2"):
                continue
            todo = []
            for b in parse(open(os.path.join(dp, f), encoding="utf-8").read()):
                if b["id"] and not b["plural"] and (not b["str"] or b["fuzzy"]):
                    todo.append(b)
            if not todo:
                continue
            p = os.path.join(outdir, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8", newline="\n") as fh:
                fh.write('msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset=UTF-8\\n"\n\n')
                for b in todo:
                    if b["ctxt"]:
                        fh.write("msgctxt %s\n" % q(b["ctxt"]))
                    fh.write("msgid %s\nmsgstr %s\n\n" % (q(b["id"]), q("")))
            n_files += 1
            n_str += len(todo)
    print("Da xuat %d chuoi chua dich (%d file) vao %s" % (n_str, n_files, outdir))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--export-todo")
    ap.add_argument("--no-tm", action="store_true", help="khong dung lai ban dich co san cho chuoi trung")
    a = ap.parse_args()
    src = os.path.abspath(a.src)
    if a.export_todo:
        sys.exit(export_todo(src, a.export_todo))
    rc = merge(src)
    if rc == 0 and not a.no_tm:
        rc = tm_fill(src)
    sys.exit(rc)
