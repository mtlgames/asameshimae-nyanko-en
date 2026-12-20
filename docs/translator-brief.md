# Translator brief - Asameshimae Nyanko (SNES, 1994)

You translate part of the Japanese text of Asameshimae Nyanko into English for a fan patch. It is a cute board game
for kids: two players (the Blue Cat and the Red Cat) call cats onto marks on a board on Breakfast Island, battle
with rock-paper-scissors cat moves, and use items. There is no story; every string is a menu, sign, prompt bubble,
HUD label or result banner. Tone: short, cheerful, exclamation-heavy.
Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the next. Do all translation yourself; do not dispatch subagents.
Read files over ~4 KB in parts (Read with offset/limit); a whole read of a big file may come back cut.

## Read first
1. `glossary.md` - rulings, style rules and every binding term (short file; read it whole).
2. `build/terms_<batch>.txt` - the glossary rows this batch uses.
3. `docs/re/graphics.md` (rows G1-G24) - where each sign and label appears, if you need screen context.

## Input: `work/tl/<batch>.tsv`
`id<TAB>speaker<TAB>form<TAB>limit<TAB>Japanese`. Here the speaker column is empty and the form column is the
box group (e.g. `prompt_box`, `oam_opt_desc`, `gfx_opt_btn`). The limit column is the measured box: `8ch x 2` = 8
fixed-width characters per line, 2 lines; `126px/line` = proportional pixels per line; `(8x8)`, `(8x16)`, `(gfx)`
say which font. `\n` in the Japanese is a forced line break: put `\n` in your English where your lines break
(you may move it, add one up to the box's line count, or drop it). Rows whose id starts `gfx_` are text drawn as
graphics (title prompt, signs, buttons, headings): give the English text that will be redrawn there, as short and
punchy as the original, Title Case for buttons and headings.

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc)
`id<TAB>English`, every input id once, same order (or `<batch>.out.json`, `{"id": "English"}`). Plain ASCII: straight
quotes, `...`. Write `\n` as the two characters backslash-n where a line breaks.

## Validate
Run `python -X utf8 tools/batches.py check <batch>` from the repo root and fix every reported id until it prints OK.
Dry-run a long line with `python -X utf8 tools/batches.py fit "text\nmore" --box <group>` or `--id <id>`: it gives
the exact width per line against that box. These boxes are tiny: find the wording that fits, don't abbreviate.

## Style
- Faithful: keep the information and order of ideas; adapt idiom, not meaning; add nothing, skip nothing. Adapt
  wordplay so the joke still lands (no translator notes).
- The cats' ヨ/ネ/だよ endings are friendly and bouncy ("Can't call there!", "Your turn!"), never rude.
- Use names and terms exactly as in the glossary. Never abbreviate to fit (no "Pwd", "Amer. SH"). If a line can't fit
  the limit without losing meaning, keep the meaning and report it as `LONG: id`.
- Punctuation: 「」 -> "...", 【】 -> drop the brackets, ・・・ -> `...`, ！？ -> `!?`, !! stays !!.
- Placeholders and control codes: copy every one exactly ({cat}, {cat1}, {cat2}, {item}, Ⓐ Ⓑ Ⓧ Ⓨ). A placeholder
  prints "Blue Cat" or "Red Cat" (or an item name): no a/an right before it, and the grammar must work for both.
- Option values (opt_val_*) are one short word each shown after a setting label: Level (Normal, ..., Genius),
  Music (on/off), Battle Animation (on/off), etc. Pick words that read naturally after their label.

## Consistency
Never edit `glossary.md`. For a recurring name or term not in it, pick a form, use it consistently, and report it.

## Report (reply with only this)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `LONG: id - note`.
