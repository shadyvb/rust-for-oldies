# Rust for PHP and JS engineers

A condensed, interactive version of the official Rust Book for engineers who already know PHP or JavaScript well: the same 21 chapters at about a quarter of the length plus a closing chapter on best practices, with PHP / JS comparisons, gotchas, runnable code samples, a "does it compile?" quiz and an exercise with hidden tests in every chapter.

## Layout

- `src/chNN.md`: chapter text (exported from the source doc).
- `data/chNN.authored.json`: per-chapter interactive data: code sample titles, runnable versions with hidden lines, captured output, quiz and exercise. Format in `SCHEMA.md`.
- `build.py`: builds `site/data/chNN.json` from the two above (needs Python 3 and pandoc): `python3 build.py .`
- `site/`: the static site (`index.html`, `style.css`, `app.js`, `data/`). No build step for the front end; serve the folder as is.

## Running code

Run and Check send code to the public Rust Playground (`play.rust-lang.org/execute`). Where it can't be reached, Run falls back to output captured from rustc 1.97 at build time, and Open in Playground runs edited code live.

## Credits

Condensed from [The Rust Programming Language](https://doc.rust-lang.org/stable/book/) (MIT or Apache-2.0). Quizzes and exercises are original. Not affiliated with or endorsed by the Rust Foundation.
