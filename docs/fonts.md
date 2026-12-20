# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `tools/fonts.py` (`FONT_8X8`, `FONT_8X16`, `FONT_TINY`) | Drawn for this project (custom 95-glyph printable ASCII 8x8, 8x16 & narrow 4x7 SNES bitmap fonts) | MIT (same as repo) | yes | BG3 2bpp match/battle/map tilemaps, Options 4bpp OAM 8x8 & 8x16 text, Plaza/Cats 4bpp pre-rendered 16x16 OAM strips, narrow item names & cat breeds, stage plates | - |
