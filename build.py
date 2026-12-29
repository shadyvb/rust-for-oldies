#!/usr/bin/env python3
"""Build site/data/chNN.json from src/chNN.md (exported book text) + data/chNN.authored.json.
Usage: python3 -I build.py /home/user/book
"""
import hashlib, json, re, subprocess, sys, html, pathlib

ROOT = pathlib.Path(sys.argv[1])
SRC, AUTH, OUT = ROOT / "src", ROOT / "data", ROOT / "site" / "data"
OUT.mkdir(parents=True, exist_ok=True)

SHORT = ["How to read this", "Getting started", "Guessing game", "Common concepts", "Ownership", "Structs",
         "Enums and matching", "Packages and modules", "Collections", "Error handling",
         "Generics, traits, lifetimes", "Tests", "CLI project", "Iterators and closures",
         "Cargo and crates.io", "Smart pointers", "Concurrency", "Async", "OOP features", "Patterns",
         "Advanced features", "Web server", "Best practices"]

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
    md_split = md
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
    write_md(n, data, md_split)
    return data


# ---------- plain Markdown copies for AI agents ----------
BASE = "https://shadyvb.github.io/rust-for-oldies/"
MD = ROOT / "site" / "md"
MD.mkdir(parents=True, exist_ok=True)

def link(n, part=""):
    return BASE + "#" + (f"ch-{n}" if n else "home") + (f"/{part}" if part else "")

def fence(lang, text):
    ticks = "````" if "```" in text else "```"
    return f"{ticks}{lang}\n{text}\n{ticks}"

def write_md(n, d, md_split):
    out = [f"# {d['title']}", "", f"Part of *Rust for PHP and JS engineers*, a condensed Rust Book with PHP and JS comparisons. "
           f"Interactive version with runnable code: {link(n)}"]
    if d["official"]:
        out.append(f"Official Rust Book chapter: {d['official']}")
    out.append("")
    heads = [t["id"] for t in d["toc"] if t["id"] not in ("check", "practice")]
    hi = 0
    for line in md_split.split("\n"):
        m = re.match(r"^@@BLOCK(\d+)@@$", line.strip())
        if m:
            i = int(m.group(1)); b = d["blocks"][i]
            out.append(f"**Sample {i + 1}: {b['title']}** ({link(n, f'sample-{i + 1}')})")
            out.append(""); out.append(b["sub"]); out.append("")
            out.append(fence(b["lang"], b["code"]))
            if b["kind"] == "run" and b["out"].strip():
                out += ["", "Output:", "", fence("text", b["out"].rstrip("\n"))]
            elif b["kind"] == "error" and b["out"].strip():
                out += ["", "This sample fails to compile on purpose. Compiler output:", "", fence("text", b["out"].rstrip("\n"))]
            continue
        out.append(line)
        if re.match(r"^## ", line) and hi < len(heads):
            out += ["", f"Link to this section: {link(n, heads[hi])}"]
            hi += 1
    if n and d.get("quiz"):
        out += ["", "## Check yourself", "", f"Link to this section: {link(n, 'check')}", ""]
        for k, q in enumerate(d["quiz"], 1):
            out += [f"**Question {k}: does this compile?**", "", fence("rust", q["code"]), ""]
            out += [f"{chr(65 + j)}. {o}" for j, o in enumerate(q["opts"])]
            out += ["", f"Answer: {chr(65 + q['ok'])}. {q['why']}", ""]
    ex = d.get("exercise")
    if n and ex:
        out += ["", "## Practice", "", f"Link to this section: {link(n, 'practice')}", "", f"### {ex['title']}", "", ex["intro"], ""]
        out += [f"{k}. {t}" for k, t in enumerate(ex["tasks"], 1)]
        out += ["", "Starter code:", "", fence("rust", ex["starter"].rstrip("\n")), "",
                "Tests that check it (hidden on the site):", "", fence("rust", ex["tests"].strip("\n")), "", "Hints:", ""]
        out += [f"- {h}" for h in ex["hints"]]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip() + "\n"
    (MD / f"ch{n:02d}.md").write_text(text)
    return text

def write_llms():
    chapters = [(n, json.loads((OUT / f"ch{n:02d}.json").read_text())) for n in range(23)]
    idx = ["# Rust for PHP and JS engineers", "",
           "> The official Rust Book, chapter for chapter, at about a quarter of the length, plus a closing chapter on best practices, for engineers who already know PHP or JavaScript. "
           "Each chapter has PHP and JS comparisons, gotchas, runnable samples, a short quiz and an exercise.", "",
           f"Interactive site: {BASE}", "",
           "Each chapter below is plain Markdown. Every section and code sample in it carries a link to the same spot on the interactive site.",
           f"The whole book in one file: {BASE}llms-full.txt", "", "## Chapters", ""]
    for n, d in chapters:
        desc = html.unescape(re.sub('<[^>]+>', '', d['lede'])) or "How the book is organised, what each chapter covers, and how to use it with Rustlings."
        if len(desc) > 200: desc = desc[:197].rsplit(" ", 1)[0] + "…"
        idx.append(f"- [{('How to read this' if not n else str(n) + '. ' + d['short'])}]({BASE}md/ch{n:02d}.md): {desc}")
    (ROOT / "site" / "llms.txt").write_text("\n".join(idx) + "\n")
    full = "\n\n---\n\n".join((MD / f"ch{n:02d}.md").read_text() for n, _ in chapters)
    (ROOT / "site" / "llms-full.txt").write_text(full)


if __name__ == "__main__":
    total = 0
    for n in range(23):
        d = build(n)
        total += len(d["blocks"])
        print(n, len(d["blocks"]), len(d["toc"]), len(d["html"]))
    print("blocks", total)
    write_llms()
    # version the script and stylesheet URLs so a deploy shows at once
    site = ROOT / "site"; v = hashlib.sha1((site / "app.js").read_bytes() + (site / "style.css").read_bytes()).hexdigest()[:8]
    ix = (site / "index.html").read_text()
    ix = re.sub(r'src="app\.js(\?v=\w+)?"', f'src="app.js?v={v}"', ix)
    ix = re.sub(r'href="style\.css(\?v=\w+)?"', f'href="style.css?v={v}"', ix)
    (site / "index.html").write_text(ix)
