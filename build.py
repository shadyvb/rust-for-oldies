#!/usr/bin/env python3
"""Build site/data/chNN.json from src/chNN.md (exported book text) + data/chNN.authored.json.
Usage: python3 -I build.py /home/user/book
"""
import json, re, subprocess, sys, html, pathlib

ROOT = pathlib.Path(sys.argv[1])
SRC, AUTH, OUT = ROOT / "src", ROOT / "data", ROOT / "site" / "data"
OUT.mkdir(parents=True, exist_ok=True)

SHORT = ["How to read this", "Getting started", "Guessing game", "Common concepts", "Ownership", "Structs",
         "Enums and matching", "Packages and modules", "Collections", "Error handling",
         "Generics, traits, lifetimes", "Tests", "CLI project", "Iterators and closures",
         "Cargo and crates.io", "Smart pointers", "Concurrency", "Async", "OOP features", "Patterns",
         "Advanced features", "Web server"]

ICONS = {
    "gotcha": '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 2.8L18 16.6H2z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M10 8v4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/><circle cx="10" cy="14.4" r="1.05" fill="currentColor"/></svg>',
    "design": '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 2.5l1.9 5.6 5.6 1.9-5.6 1.9L10 17.5l-1.9-5.6L2.5 10l5.6-1.9z" fill="currentColor"/></svg>',
    "compare": '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M3 7h12.5M12 3.5L15.5 7 12 10.5M17 13H4.5M8 9.5L4.5 13 8 16.5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg>',
}
LABELS = [  # (regex on the bold label, css kind, shown label)
    (r"Gotcha", "gotcha", "Gotcha"),
    (r"Design note", "design", "Design note"),
    (r"PHP\s*/\s*JS comparison|PHP / JS|PHP note|JS note", "compare", "PHP / JS comparison"),
]

PERM = '''<section class="perm" data-widget="perm" aria-labelledby="permTitle">
<h3 id="permTitle">Step through it: what each variable may do</h3>
<p class="legend">R = read, W = write, O = own. A borrow takes permissions away from the owner until the borrow’s last use.</p>
<div class="grid"><ol class="permLines"></ol><div class="chips permChips"></div></div>
<p class="say permSay" aria-live="polite"></p>
<div class="ctl"><button class="permPrev">Previous</button><button class="permNext go">Next step</button><span class="step permStep"></span></div>
</section>'''


def split_fences(md):
    lines, out, blocks, i = md.split("\n"), [], [], 0
    while i < len(lines):
        m = re.match(r"^(\s*)(```+|~~~+)\s*([\w+-]*)\s*$", lines[i])
        if m:
            fence, lang, j, body = m.group(2), m.group(3), i + 1, []
            while j < len(lines) and not lines[j].strip().startswith(fence):
                body.append(lines[j]); j += 1
            blocks.append({"lang": lang, "text": "\n".join(body)})
            out += ["", f"@@BLOCK{len(blocks)-1}@@", ""]
            i = j + 1
            continue
        out.append(lines[i]); i += 1
    return "\n".join(out), blocks


def pandoc(md):
    r = subprocess.run(["pandoc", "-f", "gfm", "-t", "html5", "--wrap=none"], input=md, capture_output=True, text=True, check=True)
    return r.stdout


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"<[^>]+>", "", s).lower()).strip("-")[:40]


# Site-only wording: the doc was written for one reader; the site speaks to any experienced PHP/JS engineer.
SITE_REPL = [
    ("The Rust Book for a PHP/JS principal engineer", "Rust for PHP and JS engineers"),
    ("keeps only what is new to someone with 20 years of PHP and JavaScript", "keeps only what is new to an experienced PHP or JavaScript developer"),
    ("for the trade-off discussions you’d have as a principal.", "for the trade-off discussions a senior engineer or tech lead has."),
    ("## The plan for the full book", "## What each chapter covers"),
    ("`rust-analyzer` (you already have it)", "`rust-analyzer`"),
    ("In WordPress both would be a bare `int`.", "In a typical PHP codebase both would be a bare `int`."),
    ("Shadi Sharaf", "Sam Taylor"),
    ("Shadi", "Sam"),
]
def site_text(s):
    for a, b in SITE_REPL:
        s = s.replace(a, b)
    return s

def site_obj(o):
    if isinstance(o, str): return site_text(o)
    if isinstance(o, list): return [site_obj(x) for x in o]
    if isinstance(o, dict): return {k: site_obj(v) for k, v in o.items()}
    return o


def build(n):
    md = site_text((SRC / f"ch{n:02d}.md").read_text())
    lines = md.split("\n")
    title = re.sub(r"^#\s*", "", lines[0]).strip()
    body = lines[1:]
    # drop the doc-only bits: read checkbox, back link, byline chip line
    body = [l for l in body if not re.match(r"^\s*- \[[ xX]\] I.ve read chapter", l)
            and not re.match(r"^\s*Back to How to read", l)
            and not re.match(r"^\w{3} \d{1,2}, \d{4} · @", l)]
    md = "\n".join(body)
    official = ""
    m = re.search(r"\s*\[Official chapter\]\((https://[^)]+)\)", md)
    if m:
        official = m.group(1); md = md[:m.start()] + md[m.end():]
    md, fences = split_fences(md)
    auth = site_obj(json.loads((AUTH / f"ch{n:02d}.authored.json").read_text())) if n else {"blocks": []}
    assert len(auth["blocks"]) == len(fences), (n, len(auth["blocks"]), len(fences))
    h = pandoc(md)

    # code blocks -> placeholders the page renders
    h = re.sub(r"<p>@@BLOCK(\d+)@@</p>", lambda m: f'<div class="play" data-b="{m.group(1)}"></div>', h)

    # chapter title is the page title; first paragraph is the lede
    lede = ""
    m = re.match(r"\s*<p>(.*?)</p>", h, re.S)
    if m:
        lede, h = m.group(1), h[m.end():]

    # h2 numbering and ids, collect the on-this-page list
    toc, used = [], set()
    def h2(inner):
        num = re.match(r"(\d+\.\d+)\s+(.*)", inner, re.S)
        label = re.sub(r"<[^>]+>", "", inner)
        hid = ("s" + num.group(1).replace(".", "-")) if num else slug(inner) or "sec"
        while hid in used: hid += "x"
        used.add(hid)
        toc.append({"id": hid, "label": html.unescape(label)})
        shown = f'<span class="n">{num.group(1)}</span> {num.group(2)}' if num else inner
        return f'<h2 id="{hid}">{shown}</h2>'
    h = re.sub(r'<h2(?: id="[^"]*")?>(.*?)</h2>', lambda m: h2(m.group(1)), h)
    h = re.sub(r'<h3 id="[^"]*">', "<h3>", h)

    # callout paragraphs: <p><strong>Gotcha, topic.</strong> text</p> (labels may hold <code>)
    def parse_label(inner):
        plain = re.sub(r"<[^>]+>", "", inner).strip()
        for rx, kind, shown in LABELS:
            mm = re.match(r"(" + rx + r")\s*(?:,\s*|:|\.|$)", plain)
            if mm:
                # topic = inner html after the label word and its comma
                topic = re.sub(r"^\s*(?:" + rx + r")\s*[,:.]?\s*", "", inner, count=1)
                ended = bool(re.search(r"[.:]\s*$", topic))
                topic = re.sub(r"[.:,]\s*$", "", topic).strip()
                return kind, shown, topic, ended
        return None
    def callout(m):
        got = parse_label(m.group(1))
        if not got: return m.group(0)
        kind, shown, topic, ended = got
        rest = m.group(2).lstrip(" :")
        if topic:
            cap = topic[0].upper() + topic[1:] if not topic.startswith("<") else topic
            text = f"<b>{cap}{'.' if ended else ''}</b> {rest}"
        else:
            text = rest[:1].upper() + rest[1:] if rest[:1].isalpha() else rest
        return f'<aside class="callout {kind}"><p class="lab">{ICONS[kind]}{shown}</p><p>{text}</p></aside>'
    h = re.sub(r"<p><strong>(.{2,200}?)</strong>(.*?)</p>", callout, h, flags=re.S)
    # list items that open with a callout label get a marker class
    def li(m):
        got = parse_label(m.group(1))
        return f'<li class="li-{got[0]}"><strong>{m.group(1)}</strong>' if got else m.group(0)
    h = re.sub(r"<li><strong>(.{2,200}?)</strong>", li, h)

    # tables sit as wider islands; plan table links chapters
    h = re.sub(r"<table>", '<div class="scroll island"><table>', h); h = h.replace("</table>", "</table></div>")
    if n == 0:
        h = re.sub(r"<td>(\d{1,2})\. ([^<]+)</td>", lambda m: f'<td><a href="#ch-{int(m.group(1))}">{m.group(1)}. {m.group(2)}</a></td>', h)
        h = h.replace("one tab per chapter. Click a chapter’s name in the table to open it. Each chapter ends with an “I’ve read” checkbox and a link back here.",
                      "one page per chapter. Click a chapter’s name in the table to open it. Each chapter has runnable samples, a short quiz and an exercise.")

    # ch4: the permissions step-through follows the E0502 sample (block 3)
    if n == 4:
        h = h.replace('<div class="play" data-b="3"></div>', '<div class="play" data-b="3"></div>\n' + PERM, 1)

    # quiz + exercise go before the Practice paragraph (Rustlings pointer stays after)
    practice = ""
    if n:
        pm = re.search(r'<aside class="callout [a-z]+">.*?Practice.*?</aside>|<p><strong>Practice:?</strong>.*?</p>', h, re.S)
        if pm:
            practice, h = pm.group(0), h[:pm.start()] + "@@PRACTICE@@" + h[pm.end():]
        else:
            h += "@@PRACTICE@@"
        practice = re.sub(r"^<p><strong>Practice:?</strong>:?\s*", "<p>", practice)
        practice = practice.replace("<p>", '<p class="rustlings"><b>Also practise with Rustlings:</b> ', 1) if practice.startswith("<p>") else practice
        tail = ('<h2 id="check">Check yourself</h2><div class="quizzes"></div>'
                '<h2 id="practice">Practice</h2><section class="ex" aria-labelledby="exTitle"></section>' + practice)
        h = h.replace("@@PRACTICE@@", tail)
        toc += [{"id": "check", "label": "Check yourself"}, {"id": "practice", "label": "Practice"}]

    blocks = []
    for i, (f, a) in enumerate(zip(fences, auth["blocks"])):
        kind = a["kind"]
        code = a["code"] if kind in ("run", "error") else f["text"]
        blocks.append({"kind": kind, "lang": f["lang"] or a.get("lang", ""), "title": a["title"], "sub": a["sub"],
                       "code": code, "out": a.get("out", ""), "crates": a.get("crates", [])})
    data = {"n": n, "title": title, "short": SHORT[n], "lede": lede, "html": h, "toc": toc, "official": official,
            "blocks": blocks, "quiz": auth.get("quiz", []), "exercise": auth.get("exercise")}
    (OUT / f"ch{n:02d}.json").write_text(json.dumps(data, ensure_ascii=False))
    return data


if __name__ == "__main__":
    total = 0
    for n in range(22):
        d = build(n)
        total += len(d["blocks"])
        print(n, len(d["blocks"]), len(d["toc"]), len(d["html"]))
    print("blocks", total)
