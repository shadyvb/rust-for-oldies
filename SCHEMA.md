# Per-chapter data for the interactive site

Source of truth for chapter text: /home/user/book/src/chNN.md (exported from the Claude Doc; do NOT edit these).
Write one file per chapter: /home/user/book/data/chNN.authored.json (NN two digits), and copy it to
/mnt/project-files/rust-site-build/ after each chapter so the work survives.

```json
{
  "n": 4,
  "blocks": [
    {
      "i": 0,                       // index of the fenced code block in chNN.md, counting from 0, top to bottom (every ``` fence pair counts, any language)
      "lang": "rust",               // the fence's language as written (rust, toml, text, sh, console, "" ...)
      "kind": "run",                // run | error | static  (see below)
      "title": "Moving a String",   // short title, sentence case, says what the reader is about to see
      "sub": "Assigning a String to a second variable moves it. This fails to compile on purpose.",  // one sentence setting expectations
      "code": "# fn main() {\nlet s1 = ...\n# }",  // see rules below
      "out": "captured output",     // run: program stdout (+stderr if it panics); error: rustc's error output; static: ""
      "crates": ["rand"]            // optional: external crates the code needs (only rand or tokio; Playground has both)
    }
  ],
  "quiz": [                         // exactly 2 questions, "does it compile, and why?" style
    {"code": "...", "opts": ["Yes, it compiles", "No: E0382, ...", "No: E0502, ..."], "ok": 0, "why": "one or two sentences: why"}
  ],
  "exercise": {
    "title": "Exercise 4.1: borrow, don't take",
    "intro": "One sentence: what to fix.",
    "tasks": ["greet borrows its argument", "..."],          // 2 to 4 tasks; task K maps to test fn names starting task_K_
    "starter": "Rust source the reader edits; // Task K: comments explain each task",
    "tests": "\n#[cfg(test)]\nmod tests {\n    use super::*;\n    #[test]\n    fn task_1_...() { ... }\n}\n",
    "solution": "a correct solution (same items as starter)",
    "hints": ["Task 1: ...", "Task 2: ...", "..."]           // one hint per task, nudge first, no full answer
  }
}
```

## Block rules
- The page shows `code` with hidden lines removed. Hidden lines start with "# " (hash space) or are exactly "#". Rust attributes like `#[derive]` / `#![...]` are not hidden.
- For kind run/error: the visible text (code minus hidden lines) MUST equal the original block text in chNN.md exactly (character for character, same comments). Only add hidden lines.
- Hidden lines may appear ONLY before the first visible line and after the last visible line (the page's editor re-wraps edited code that way). So if a block is a mix of items (fn, struct, impl, use) and statements, wrap EVERYTHING in a hidden `# fn main() {` ... `# }` (Rust allows items inside a function body). Add hidden driver lines at the end (e.g. `# println!("{x:?}");`) so a run prints something meaningful.
- kind run: compiles with rustc 1.97 --edition 2024 (or cargo with the listed crate for rand 0.10.1 / tokio 1) and runs; put its exact stdout in out (cap very long output at ~40 lines). Programs that read stdin, sleep for long, loop forever or open sockets: make them static, or add hidden lines only if the visible text stays identical and the program still means the same thing.
- kind error: the block is meant to fail to compile; verify it fails with the error code the chapter text claims; out = rustc's stderr with the file name shown as src/main.rs.
- kind static: everything else (toml, shell, file trees, text diagrams, multi-file projects, test runs, cheat sheets, fragments that can't stand alone even with hidden wrapping). code = the original block text exactly. Still give it a title and sub.
- Titles/subs: plain, specific, no marketing; say if a block fails on purpose.

## Quiz and exercise rules
- Quiz questions test this chapter's key idea; code is short (3 to 8 lines, visible as-is, the page wraps nothing: write them as statements meant for inside fn main, or complete programs). Verify each answer by compiling (wrap in fn main yourself to test). Wrong options should be plausible. Use real error codes.
- Exercise: Rustlings-style but ORIGINAL (do not copy Rustlings or the Book). The starter must FAIL (compile error or failing tests) and starter+tests with the solution swapped in must PASS: verify both with `rustc --edition 2024 --test`. Tests are hidden from the reader; keep them focused, one or more test fns per task named task_K_.... Std only (except chapter 17 may need none; prefer std-only async-free exercises even there, e.g. futures concepts via traits, or skip async runtime). Keep starter under ~40 lines.
- Write everything in plain, direct English for a senior PHP/JS engineer.
