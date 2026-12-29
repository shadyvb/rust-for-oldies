{
const API = "https://play.rust-lang.org/execute";
const COUNT = 22;
const SHORT = ["How to read this", "Getting started", "Guessing game", "Common concepts", "Ownership", "Structs",
  "Enums and matching", "Packages and modules", "Collections", "Error handling", "Generics, traits, lifetimes", "Tests",
  "CLI project", "Iterators and closures", "Cargo and crates.io", "Smart pointers", "Concurrency", "Async", "OOP features",
  "Patterns", "Advanced features", "Web server", "Best practices"];
const $ = (s, r = document) => r.querySelector(s);
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
const store = {
  get(k){ try{ return JSON.parse(localStorage.getItem("rb2:" + k)); }catch(e){ return null; } },
  set(k, v){ try{ v === null ? localStorage.removeItem("rb2:" + k) : localStorage.setItem("rb2:" + k, JSON.stringify(v)); }catch(e){} }
};
const playUrl = code => "https://play.rust-lang.org/?version=stable&mode=debug&edition=2024&code=" + encodeURIComponent(code);
const pad = n => String(n).padStart(2, "0");
const OFFLINE = "Couldn’t reach the Rust Playground. Pages shown inside Claude can’t call other sites, so ";

async function runRemote(code, tests){
  const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 20000);
  try{
    const r = await fetch(API, {method:"POST", signal:ctl.signal, headers:{"Content-Type":"application/json"},
      body: JSON.stringify({channel:"stable", mode:"debug", edition:"2024", crateType: tests ? "lib" : "bin", tests:!!tests, code, backtrace:false})});
    if(!r.ok) throw new Error("HTTP " + r.status);
    return await r.json();
  } finally { clearTimeout(t); }
}
const cleanStderr = s => s.split("\n").filter(l => !/^\s*(Compiling|Finished|Running|warning: unused)/.test(l)).join("\n").trim();
const modeFor = lang => ({rust:"rust", rs:"rust", toml:"toml", sh:"shell", bash:"shell", console:"shell", shell:"shell"})[lang] || null;
const editor = (host, value, opts = {}) => CodeMirror(host, Object.assign({value, mode:"rust", lineNumbers:false, viewportMargin:Infinity, indentUnit:4}, opts));
const outShow = (out, text, note, err) => { out.hidden = false; out.className = "outp" + (err ? " err" : ""); out.innerHTML = (note ? '<span class="note">' + esc(note) + '</span>' : '') + esc(text); };

/* ---------- code samples ---------- */
function initBlock(el, b, key){
  const runnable = b.kind === "run" || b.kind === "error";
  const label = b.kind === "error" ? "Expected to fail to compile" : runnable ? "Editable" : "Read only";
  el.classList.toggle("static", !runnable);
  el.setAttribute("role", "group"); el.setAttribute("aria-label", b.title);
  el.innerHTML = '<div class="th"><b>' + esc(b.title) + '</b><span>' + esc(b.sub) + '</span></div><div class="ed"></div><div class="bar">' +
    (runnable ? '<button class="go" title="Run (Ctrl+Enter)">Run</button><button data-a="reset">Reset</button>' +
      '<a class="btn" target="_blank" rel="noopener">Open in Playground</a>'
      : '<button data-a="copy">Copy</button>') +
    '<span class="kind' + (b.kind === "error" ? " err" : runnable ? "" : " static") + '">' + label + '</span></div><pre class="outp" hidden></pre>';
  if(!runnable){
    editor($(".ed", el), b.code, {mode: modeFor(b.lang), readOnly: true});
    const cb = $('[data-a=copy]', el);
    cb.addEventListener("click", async () => { try{ await navigator.clipboard.writeText(b.code); cb.textContent = "Copied"; }catch(e){ cb.textContent = "Select and copy"; } setTimeout(() => cb.textContent = "Copy", 1800); });
    return;
  }
  const skey = "code2:" + key;
  const cm = editor($(".ed", el), store.get(skey) ?? b.code);
  const out = $(".outp", el), link = $("a.btn", el), go = $("button.go", el);
  cm.setOption("extraKeys", {"Ctrl-Enter": () => go.click(), "Cmd-Enter": () => go.click()});
  const sync = () => { const v = cm.getValue(); link.href = playUrl(v); store.set(skey, v === b.code ? null : v); };
  cm.on("change", sync); link.href = playUrl(cm.getValue());
  go.addEventListener("click", async () => {
    outShow(out, "Compiling…", ""); const code = cm.getValue(); go.disabled = true;
    try{
      const r = await runRemote(code, false), se = cleanStderr(r.stderr || "");
      outShow(out, (r.stdout || "") + (se ? (r.stdout ? "\n" : "") + se : ""), r.success ? "" : "Didn’t compile, or panicked:", !r.success);
    }catch(e){
      if(code === b.code) outShow(out, b.out, OFFLINE + "this is the output captured from rustc 1.97 when the site was built.", b.kind === "error");
      else outShow(out, "", OFFLINE + "your edited version can’t run here. Open in Playground runs it live.");
    } finally { go.disabled = false; }
  });
  $('[data-a=reset]', el).addEventListener("click", () => { cm.setValue(b.code); out.hidden = true; });
}

/* ---------- permissions step-through (chapter 4) ---------- */
function initPerm(sec){
  const P = {
    lines: ["let mut v = vec![1, 2, 3];", "let first = &v[0];", "v.push(4);", "println!(\"{first}\");"],
    steps: [
      {at:0, v:"RWO", first:"", say:"v owns the vector and is declared mut, so it can read, write and own."},
      {at:1, v:"R·O", lost:"W", first:"R·O", say:"first borrows v. While that borrow is alive, v loses W: nobody may change what first points at."},
      {at:2, bad:true, v:"R·O", lost:"W", first:"R·O", say:"push needs W on v, but v lost W to first, which is used again on the next line. The compiler stops here: error E0502."},
      {at:3, v:"R·O", lost:"W", first:"R·O", say:"This is first’s last use. Move the println above the push and v gets W back in time, and the code compiles."}
    ]
  };
  let ps = 0;
  const draw = () => {
    const s = P.steps[ps];
    $(".permLines", sec).innerHTML = P.lines.map((l, i) => '<li class="' + (i === s.at ? (s.bad ? "bad" : "now") : "") + '">' + esc(l) + '</li>').join("");
    const chip = (name, p, lost) => '<div><span class="who">' + name + '</span>' + ["R","W","O"].map((k, i) => {
      const has = p[i] === k, gone = lost && lost.includes(k) && !has;
      return '<span class="' + (has ? "y" : gone ? "lost" : "") + '" title="' + k + '">' + k + '</span>'; }).join("") + '</div>';
    $(".permChips", sec).innerHTML = chip("v", s.v, s.lost) + (s.first ? chip("first", s.first) : "");
    $(".permSay", sec).textContent = s.say;
    $(".permPrev", sec).disabled = ps === 0;
    $(".permNext", sec).textContent = ps === P.steps.length - 1 ? "Start again" : "Next step";
    $(".permStep", sec).textContent = "Step " + (ps + 1) + " of " + P.steps.length;
  };
  $(".permPrev", sec).addEventListener("click", () => { ps = Math.max(0, ps - 1); draw(); });
  $(".permNext", sec).addEventListener("click", () => { ps = ps === P.steps.length - 1 ? 0 : ps + 1; draw(); });
  draw();
}

/* ---------- quiz ---------- */
function initQuiz(host, n, Q){
  host.innerHTML = Q.map((q, i) => '<div class="quiz" data-q="' + i + '"><div><b>Question ' + (i + 1) + ' of ' + Q.length + ':</b> does this compile?</div><div class="qed"></div><div class="opts">' +
    q.opts.map((o, j) => '<button data-j="' + j + '">' + esc(o) + '</button>').join("") + '</div><p class="why" aria-live="polite">Pick an answer. A right answer turns green and explains why; a wrong one turns red and you can try again.</p></div>').join("");
  host.querySelectorAll(".quiz").forEach(box => {
    const i = +box.dataset.q, q = Q[i];
    editor($(".qed", box), q.code, {readOnly:"nocursor"});
    const why = $(".why", box);
    const answer = (j, revealed) => {
      const btn = $('[data-j="' + j + '"]', box);
      if(j === q.ok){
        box.querySelectorAll(".opts button").forEach(b => b.disabled = true); btn.disabled = false; btn.className = "right";
        why.className = "why ok"; why.textContent = (revealed ? "The answer is “" + q.opts[q.ok] + "”. " : "Correct. ") + q.why;
        if(!revealed) store.set("q:" + n + ":" + i, j);
      } else {
        btn.className = "wrong"; btn.disabled = true; why.className = "why bad";
        why.innerHTML = "Not quite: it isn’t “" + esc(q.opts[j]) + "”. Read it line by line and try another answer, or <button type=\"button\" class=\"reveal\">show the answer</button>.";
        $(".reveal", why).addEventListener("click", () => answer(q.ok, true));
      }
    };
    box.querySelectorAll(".opts button").forEach(b => b.addEventListener("click", () => answer(+b.dataset.j)));
    if(store.get("q:" + n + ":" + i) === q.ok) answer(q.ok);
  });
}

/* ---------- exercise ---------- */
function initExercise(sec, n, EX){
  const T = EX.tasks;
  sec.innerHTML = '<div class="head"><h3 id="exTitle">' + esc(EX.title) + '</h3><div>' + esc(EX.intro) + (/hidden tests/i.test(EX.intro) ? '' : ' Hidden tests check each task.') + '</div><ul class="tasks"></ul></div>' +
    '<div class="exEd"></div><div class="bar"><button class="go" data-a="check" title="Check (Ctrl+Enter)">Check</button><button data-a="hint">Hint</button><button data-a="sol">Show solution</button><button data-a="reset">Reset</button><a class="btn" target="_blank" rel="noopener">Open in Playground</a></div><div class="hints"></div><pre class="outp" hidden></pre>';
  const cm = editor($(".exEd", sec), store.get("ex:" + n) ?? EX.starter);
  const out = $(".outp", sec), link = $("a.btn", sec), check = $('[data-a=check]', sec), hintBtn = $('[data-a=hint]', sec);
  cm.setOption("extraKeys", {"Ctrl-Enter": () => check.click(), "Cmd-Enter": () => check.click()});
  const fullCode = () => cm.getValue() + "\n" + EX.tests;
  const setTasks = res => { $(".tasks", sec).innerHTML = T.map((t, i) => '<li><i class="' + (res ? (res[i] ? "ok" : "fail") : "") + '"></i>Task ' + (i + 1) + ': ' + esc(t) + '</li>').join(""); };
  setTasks(store.get("exres:" + n));
  cm.on("change", () => { link.href = playUrl(fullCode()); store.set("ex:" + n, cm.getValue()); });
  link.href = playUrl(fullCode());
  check.addEventListener("click", async () => {
    outShow(out, "Running the hidden tests…", ""); check.disabled = true;
    try{
      const r = await runRemote(fullCode(), true), all = (r.stdout || "") + "\n" + (r.stderr || "");
      const compiled = /running \d+ tests?/.test(all);
      const res = T.map((_, i) => {
        const names = [...all.matchAll(new RegExp("test tests::task_" + (i + 1) + "_\\S* \\.\\.\\. (ok|FAILED)", "g"))];
        return names.length > 0 && names.every(m => m[1] === "ok");
      });
      setTasks(compiled ? res : T.map(() => false)); store.set("exres:" + n, compiled ? res : null);
      const passed = res.filter(Boolean).length;
      if(!compiled) outShow(out, cleanStderr(r.stderr || ""), "It doesn’t compile yet. The first error is usually the one to fix:", true);
      else outShow(out, res.map((ok, i) => (ok ? "pass  " : "FAIL  ") + "Task " + (i + 1) + ": " + T[i]).join("\n"),
        passed === T.length ? "All tasks pass. Nice work." : passed + " of " + T.length + " tasks pass.", passed < T.length);
    }catch(e){
      outShow(out, "", OFFLINE + "the hidden tests can’t run here. Open in Playground opens your code with the tests, and its Test button runs them.");
    } finally { check.disabled = false; }
  });
  let hintN = 0;
  hintBtn.addEventListener("click", () => {
    if(hintN >= EX.hints.length) return;
    const p = document.createElement("p"); p.className = "hint"; p.textContent = EX.hints[hintN++]; $(".hints", sec).append(p);
    if(hintN >= EX.hints.length) hintBtn.disabled = true;
  });
  $('[data-a=sol]', sec).addEventListener("click", () => outShow(out, EX.solution, "One solution. The hidden tests pass with it on rustc 1.97:"));
  $('[data-a=reset]', sec).addEventListener("click", () => { cm.setValue(EX.starter); store.set("ex:" + n, null); out.hidden = true; setTasks(null); store.set("exres:" + n, null); $(".hints", sec).innerHTML = ""; hintN = 0; hintBtn.disabled = false; });
}

/* ---------- shell: chapter list, rail, routing ---------- */
const toc = $("#toc"), tocBtn = $("#tocBtn"), main = $("#content"), rail = $("#rail"), where = $("#where");
function drawToc(n){
  $("ol", toc).innerHTML = SHORT.map((s, i) => '<li class="' + (i === n ? "on" : "") + '"' + (i === n ? ' aria-current="page"' : '') +
    '><a href="#' + (i ? "ch-" + i : "home") + '">' + (i ? i + ". " : "") + esc(s) + '</a></li>').join("");
}
const setOpen = open => { toc.classList.toggle("open", open); tocBtn.setAttribute("aria-expanded", String(open)); };
tocBtn.addEventListener("click", () => setOpen(!toc.classList.contains("open")));
toc.addEventListener("click", e => { if(e.target.closest("a")) setOpen(false); });
document.addEventListener("keydown", e => { if(e.key === "Escape" && toc.classList.contains("open")){ setOpen(false); tocBtn.focus(); } });
document.addEventListener("click", e => { if(toc.classList.contains("open") && !toc.contains(e.target) && !tocBtn.contains(e.target)) setOpen(false); });
matchMedia("(min-width:1080px)").addEventListener("change", e => { if(e.matches) setOpen(false); });
$("#skip").addEventListener("click", () => { main.setAttribute("tabindex", "-1"); main.focus(); });

let railLinks = [], railTargets = [];
function drawRail(d){
  const items = d.toc || [];
  rail.hidden = !items.length;
  $("ol", rail).innerHTML = items.map(t => '<li><a href="' + esc(hashFor(d.n, t.id)) + '" data-to="' + esc(t.id) + '">' + esc(t.label) + '</a></li>').join("");
  railLinks = [...rail.querySelectorAll("a")];
  railTargets = railLinks.map(a => document.getElementById(a.dataset.to)).filter(Boolean);
  markRail();
}
const smooth = () => matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
rail.addEventListener("click", e => { const a = e.target.closest("a[data-to]"); if(!a) return; e.preventDefault(); history.replaceState(null, "", a.getAttribute("href")); document.getElementById(a.dataset.to)?.scrollIntoView({behavior: smooth()}); });
function markRail(){
  if(!railTargets.length) return;
  let cur = railTargets[0];
  for(const x of railTargets) if(x.getBoundingClientRect().top < innerHeight * 0.35) cur = x;
  railLinks.forEach(l => l.setAttribute("aria-current", String(l.dataset.to === cur.id)));
}
let raf = 0;
addEventListener("scroll", () => { if(!raf) raf = requestAnimationFrame(() => { raf = 0; markRail(); }); }, {passive:true});

const cache = {};
async function load(n){
  if(cache[n]) return cache[n];
  const r = await fetch("data/ch" + pad(n) + ".json");
  if(!r.ok) throw new Error("HTTP " + r.status);
  return cache[n] = await r.json();
}
const parseHash = () => { const m = location.hash.match(/^#(?:ch-(\d{1,2})|home)(?:\/([A-Za-z0-9-]+))?$/); const n = m && m[1] ? +m[1] : 0; return {n: n >= 0 && n <= COUNT ? n : 0, part: m && m[2] || ""}; };
const routeNum = () => parseHash().n;
const SITE = location.origin + location.pathname;
const hashFor = (n, part) => "#" + (n ? "ch-" + n : "home") + (part ? "/" + part : "");
const CANON = "https://shadyvb.github.io/rust-for-oldies/";
const mdUrl = n => CANON + "md/ch" + pad(n) + ".md";
const flash = (btn, text) => { const old = btn.dataset.label || btn.textContent; btn.dataset.label = old; btn.textContent = text; setTimeout(() => { btn.textContent = old; }, 1600); };
async function copyText(text, btn){ try{ await navigator.clipboard.writeText(text); flash(btn, "Copied"); }catch(e){ flash(btn, "Couldn’t copy"); } }
const ICON_LINK = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M8.5 11.5a3.5 3.5 0 0 0 5 0l2.5-2.5a3.5 3.5 0 0 0-5-5l-1 1M11.5 8.5a3.5 3.5 0 0 0-5 0L4 11a3.5 3.5 0 0 0 5 5l1-1" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg>';
const ICON_ASK = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M3.5 4.5h13v8.5h-6l-3.5 3v-3h-3.5z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M10 6.6l.7 1.9 1.9.7-1.9.7-.7 1.9-.7-1.9-1.9-.7 1.9-.7z" fill="currentColor"/></svg>';
function askUrl(n, title, part, label){
  const where = n ? "chapter " + n + " (" + title + "), section “" + label + "”" : "the introduction, section “" + label + "”";
  const prompt = "I’m learning Rust with “Rust for PHP and JS engineers”, a condensed Rust Book for developers who know PHP and JavaScript. " +
    "I’m reading " + where + ".\n\nThe chapter as Markdown: " + mdUrl(n) + "\nThe section on the site: " + CANON + hashFor(n, part) +
    "\n\nPlease read that section, then help me understand it. Use PHP or JavaScript comparisons where they help. My question: ";
  return "https://claude.ai/new?q=" + encodeURIComponent(prompt);
}

function opening(d){
  const n = d.n;
  if(!n){
    return '<div class="opening"><h1>Rust for PHP and JS engineers</h1>' +
      '<p class="lede">The official Rust Book, chapter for chapter, at about a quarter of the length, plus a closing chapter on best practices. It keeps only what’s new to engineers who already know PHP or JavaScript well, and every chapter has code you can run, a short quiz and an exercise.</p>' +
      '<p class="meta">22 chapters, 62 runnable samples, 44 quiz questions and 22 exercises.</p>' +
      '<div class="btnrow"><a class="btn go" href="#ch-1">Start with chapter 1</a></div>' +
      '<p class="aimeta">For AI agents: <a href="llms.txt">llms.txt</a> lists every chapter as Markdown, and <a href="llms-full.txt">llms-full.txt</a> is the whole book in one file. Every section has a link button and an Ask Claude button.</p></div>' +
      '<h2 id="chapters">Chapters</h2><ol class="chlist">' + SHORT.slice(1).map((s, i) => '<li><a href="#ch-' + (i + 1) + '"><span class="num">' + (i + 1) + '</span><span>' + esc(s) + '</span></a></li>').join("") + '</ol>';
  }
  const runs = d.blocks.filter(b => b.kind !== "static").length;
  const title = d.title.replace(/^Chapter \d+:\s*/, "");
  return '<div class="opening"><h1>' + esc(title) + '</h1>' + (d.lede ? '<p class="lede">' + d.lede + '</p>' : '') +
    '<p class="meta">Chapter ' + n + ' of ' + COUNT + '. ' + (runs ? runs + (runs === 1 ? " runnable sample" : " runnable samples") + ", a quiz and an exercise." : "A quiz and an exercise.") + '</p>' +
    '<p class="aimeta">For AI agents: <a href="md/ch' + pad(n) + '.md">this chapter as Markdown</a> · <button type="button" class="mdcopy">Copy chapter as Markdown</button></p></div>';
}

function footer(d){
  const n = d.n, prev = n > 0 ? (n === 1 ? ["home", "How to read this"] : ["ch-" + (n - 1), (n - 1) + ". " + SHORT[n - 1]]) : null;
  const next = n < COUNT ? ["ch-" + (n + 1), (n + 1) + ". " + SHORT[n + 1]] : null;
  return '<nav class="pager" aria-label="Chapters">' + (prev ? '<a class="prev" href="#' + prev[0] + '"><span>Previous</span>' + esc(prev[1]) + '</a>' : '') +
    (next ? '<a class="next" href="#' + next[0] + '"><span>Next</span>' + esc(next[1]) + '</a>' : '') + '</nav>';
}

let shown = -1;
function decorate(d){
  const n = d.n, title = d.title.replace(/^Chapter \d+:\s*/, "");
  main.querySelectorAll("h2[id]").forEach(h => {
    const label = h.textContent.trim(), tools = document.createElement("span");
    tools.className = "htools";
    tools.innerHTML = '<a class="hlink" href="' + esc(hashFor(n, h.id)) + '" title="Copy a link to this section" aria-label="Copy a link to “' + esc(label) + '”">' + ICON_LINK + '</a>' +
      '<a class="hask" href="' + esc(askUrl(n, title, h.id, label)) + '" target="_blank" rel="noopener" title="Open a Claude chat about this section">' + ICON_ASK + '<span>Ask Claude</span></a>';
    h.append(tools);
  });
  main.querySelectorAll(".play[data-b]").forEach(el => {
    const part = "sample-" + (+el.dataset.b + 1); el.id = part;
    const bar = $(".bar", el), b = document.createElement("button");
    b.type = "button"; b.className = "lnk"; b.title = "Copy a link to this sample"; b.innerHTML = ICON_LINK + "<span>Link</span>";
    b.addEventListener("click", () => { history.replaceState(null, "", hashFor(n, part)); copyText(SITE + hashFor(n, part), b); });
    bar.insertBefore(b, $(".kind", bar));
  });
  const md = $(".mdcopy", main);
  if(md) md.addEventListener("click", async () => { try{ const r = await fetch("md/ch" + pad(n) + ".md"); if(!r.ok) throw 0; copyText(await r.text(), md); }catch(e){ flash(md, "Couldn’t copy"); } });
}
main.addEventListener("click", e => {
  const a = e.target.closest("a.hlink"); if(!a) return;
  e.preventDefault(); history.replaceState(null, "", a.getAttribute("href"));
  copyText(SITE + a.getAttribute("href"), a);
});
const goTo = part => { const el = part && document.getElementById(part); if(el) el.scrollIntoView({behavior: "auto"}); else window.scrollTo(0, 0); };
async function route(){
  const {n, part} = parseHash();
  if(n === shown && $(".opening", main)){ if(part) document.getElementById(part)?.scrollIntoView({behavior: smooth()}); else window.scrollTo(0, 0); return; }
  drawToc(n);
  where.textContent = n ? "Chapter " + n + " of " + COUNT : "Contents";
  shown = -1;
  main.innerHTML = '<p class="loading">Loading…</p>';
  let d;
  try{ d = await load(n); }
  catch(e){ main.innerHTML = '<div class="opening"><h1>This chapter didn’t load</h1><p class="lede">Reload the page to try again.</p></div>'; return; }
  if(routeNum() !== n) return;
  document.title = (n ? n + ". " + SHORT[n] + " · " : "") + "Rust for PHP and JS engineers";
  main.innerHTML = opening(d) + d.html + footer(d);
  $("#credit").innerHTML = (n > 21 ? 'Not a chapter of the official Book: drawn from the <a href="https://nnethercote.github.io/perf-book/">Rust Performance Book</a>, the <a href="https://rust-lang.github.io/api-guidelines/">Rust API Guidelines</a> and <a href="https://rust-unofficial.github.io/patterns/">Rust Design Patterns</a>, with sources listed at the end' : d.official ? 'Condensed from <a href="' + esc(d.official) + '">The Rust Programming Language, chapter ' + n + '</a>' : 'Condensed from <a href="https://doc.rust-lang.org/stable/book/">The Rust Programming Language</a>') +
    ' (MIT or Apache-2.0). Not affiliated with or endorsed by the Rust Foundation. Code runs on the public <a href="https://play.rust-lang.org/">Rust Playground</a>. Exercises and quizzes are original to this site. Plain text for AI agents: <a href="llms.txt">llms.txt</a>.';
  main.querySelectorAll(".play[data-b]").forEach(el => { const i = +el.dataset.b; initBlock(el, d.blocks[i], n + ":" + i); });
  const perm = $('[data-widget=perm]', main); if(perm) initPerm(perm);
  const qz = $(".quizzes", main); if(qz && d.quiz?.length) initQuiz(qz, n, d.quiz);
  const ex = $("section.ex", main); if(ex && d.exercise) initExercise(ex, n, d.exercise);
  decorate(d);
  drawRail(d);
  shown = n;
  goTo(parseHash().part);
}
addEventListener("hashchange", route);
route();
}
