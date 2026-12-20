# Playtest report lines and rulings

Release-candidate playtest, 2026-12-21 (agent playtesters, `work/qa/playtest/ch1.md`, `ch2.md`).

| Report | Ruling |
|---|---|
| Option values: yellow highlight flush against the first letter | Fixed: leading space inside the highlight (`tools/insert.py`). |
| Held-item icon over the "Use it on which cat?" style item boxes | Original behaviour: the Japanese prompt sits under the same icon. Lowering the text left the box top blank (visual QA), so left as is. |
| Held-item icon over the item description title | Original behaviour: `00:E38A` draws the icon on a second BG layer when an item is picked up and it stays over the next box; the Japanese title is covered too. Left as is. |
| Held-item icon over the rabbit prompts "You can call cats to marks!" / "You can't call any cat here!" | Original behaviour (same layer). Left as is: the three-line English needs all the rows. |
| Credits read "MUSIC PROGRMMER" | Original game's own English typo, kept. |
