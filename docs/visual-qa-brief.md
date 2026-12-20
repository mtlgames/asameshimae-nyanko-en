# Visual-QA reviewer brief - Asameshimae Nyanko (SNES)

You review contact sheets from a translated build's QA tour and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- A chunk file: one `id<TAB>path` line per sheet. Read every sheet in it; none may be skipped.
- Your verdict file: `work/qa/verdicts/<chunk>.tsv`.
- Optional: the original ROM's sheets (`work/qa/tour_jp/`, same ids) and `glossary.md`.

## How to look
- Read each sheet whole first. If you can't read a line letter by letter, the sheet is too small: `issue`
  "unreadable at sheet scale", so it gets re-shot, rather than a guess at the text.
- When something looks wrong, compare left (English build) with right (original Japanese). If the original shows the
  same thing, it is the game's own behaviour: `ok`, with a note.
- Check every Yes/No prompt, selection box, menu row, button, banner, and speech bubble closely for alignment, clipping,
  stray pixels, or leftover Japanese.

## Judge
An `issue` is any of:
- Japanese still visible (except the intentionally kept Japanese title logo `あさめしまえにゃんこ`, see below);
- text overflowing a box, clipped by a frame, or running off screen;
- text off-centre where the original centres it: an option in its selection box or cursor brackets, a label, a bubble;
- garbage tiles, wrong or missing glyphs, a strike or stray pixels across letters;
- broken line breaks: a word split mid-line, a page ending mid-sentence, a one-word last line;
- an empty box where text belongs;
- layout defects: a cursor or icon covering a letter; two choices joined on one line or under one cursor; a page whose
  first row is blank; text left over from the previous entry or screen (a name plate or line end not erased); a
  credits or list line cut at a page edge; Japanese pixels left beside English;
- a list whose entries open a detail view with no opened entry on the sheet (`issue`: "detail view not toured");
- a name that differs from `glossary.md`.

A defect that repeats across lines or sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor"
or "nit" is never a reason for `ok`: a systematic defect is the most important kind to report.

Standing non-bugs, `ok`:
- text still typing out, a box mid-fade or mid-scroll, a cursor caught mid-blink;
- a map or scene still loading after a warp;
- anything identical in the original's sheet;
- Title screen logo `あさめしまえにゃんこ` is intentionally kept in Japanese per owner ruling D5 (only the `Press Start!!`
  prompt below it is translated); the tiny `あさめしまえにゃんこ` logo printed on the green battle stadium fence next to
  `ZAMUSE` and `J-FORCE` is the same kept game title logo;
- In match HUD boxes (bottom-left and bottom-right), `Blue` / `Red`, the cat icon + `×24`, `8 POINT`, and `ITEM X`
  are all English/numeric (no Japanese remains; note the small cat icon next to `×24` is a sprite icon, not kana);
- When a cat leaves the board to play (`cat_out` / Super Ball), the narrow vertical signpost placed on its tile shows
  `"Out"` rotated 90 degrees sideways (reading bottom-to-top) to fit the vertical signpost, matching JP's vertical `外出中`;
- Options COM description `Set COM level, music and animation.` uses `COM` intentionally (D4 / `docs/polish.md` waiver:
  JP itself writes `COMレベル` and the OAM budget is 31 glyphs);
- Plaza main menu's third option is `Change Things` (intentional playful wording per `docs/polish.md`);
- On the Special Stage unlock screen (`win_special`), the heading `Special Stage! Enter the Password!` sits above the
  `Password!!` wooden signboard displaying the 4-icon password (intentional per `docs/polish.md`);
- In match play, `TIME`, `POINT`, `ITEM`, and `PAUSE` are already English in the original ROM;
- During `msgview`, `topview`, and `battleview` string-viewer tours, the underlying gameplay board/roulette/item
  background stays frozen while the viewer cycles every message through the game's own box; judge the text box itself.
- On the Password entry screen (`password`), the 4 icons are cat/fish/mouse/paw picture symbols, not text.

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
