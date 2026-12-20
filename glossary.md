# Glossary - Asameshimae Nyanko (SNES)

Binding for every translator and reviewer. Agents propose additions in reports; only the controller edits this file.

## Rulings (asked of the user once; options and reasons in docs/decisions.md)
- Honorifics: kept, hyphenated (D1). Name order: Western (D1). The game has no named characters: players are the Blue Cat and the Red Cat.
- Romanisation source: official English where it exists, else earlier fan patch, else Hepburn without macrons (D2). No official English or earlier patch exists.
- Credits: English (D3). Title logo あさめしまえにゃんこ stays Japanese (no official English logo, D5); the title is "Asameshimae Nyanko" wherever it is written in Latin letters.
- Register / flavour: a cute, playful kids' board game. Short, bouncy, exclamation-heavy lines; the cats' sentence-final ヨ/ネ/だよ are cheerful, not rude. Light jokes fine.
- Abbreviations: none. Full names and terms everywhere; when text doesn't fit, report LONG and the box gets engine work (D4).

## Style rules
- Punctuation map: 「」 -> "...", 『』 -> '...', 【】 -> nothing (item name heading line, Title Case), ・・・ -> ..., ！？ -> !?, !! stays !!.
- Button glyphs Ⓐ Ⓑ Ⓧ Ⓨ: keep the same glyph in the English (the font has them as codes; copy them exactly).
- Menus and buttons: Title Case. Prompts and speech bubbles: sentence case.
- {cat}, {cat1}, {cat2} print the player's colour label (Blue Cat / Red Cat); {item} prints an item name.

## Characters
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| あおネコ | Blue Cat | | player 1 side | Blue Neko |
| あかネコ | Red Cat | | player 2 side | Red Neko |

## Places
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| ブレックファウス島 | Breakfast Island | | the board-game island; the name puns on the title (asameshi = breakfast) | Breckfaus, Brekfaus |
| ひろば | Plaza | | the hub menu screen | Square |
| やねのうえ | Rooftop | | stage 1 | |
| こうえん | Park | | stage 2 | |
| きりかぶ | Tree Stump | | stage 3 | |
| いかだ | Raft | | stage 4 | |
| かだん | Flower Bed | | stage 5 | |
| はすいけ | Lotus Pond | | stage 6 | |
| けいこく | Ravine | | stage 7 | |
| おしろ | Castle | | stage 8 | |
| かめのうえ | Turtle Back | | special stage ("on the turtle"; plate row is 80px) | Turtle's Back |

## Items / skills / terms
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| アメショー | American Shorthair | | breed | Amesho |
| アビ | Abyssinian | | breed | Abi |
| ミケ | Calico | | breed (mike-neko) | Mike |
| ペルシャ | Persian | | breed | |
| かつおぶし | Dried Bonito | | item: wakes a cat or calls it back (top box rows are 12ch) | Bonito Flakes |
| スーパーボール | Super Ball | | item: sends a cat out to play | |
| ふわふわマット | Fluffy Mat | | item: puts a cat to sleep | |
| さかなのほね | Fish Bone | | item: the cat can't be battled | |
| ネコかん | Cat Food | | item (canned cat food): wins a battle for sure | |
| マタタビ | Catnip | | item: wins over the opponent's cat | Silvervine |
| スズつきくびわ | Bell Collar | | item | |
| ねこパンチ | Cat Punch | | battle move (X) | Neko Punch |
| ねこキック | Cat Kick | | battle move (Y) | Neko Kick |
| ねこっとび | Cat Leap | | battle move (B) | |
| パスワード | Password | | | |
| ステージ | Stage | | | |
| ひきわけ | Draw | | battle/match result | Tie |
| せんこう | First Move | | who plays first (roulette heading) | |
| さきにプレイ | First Move | | Rules option: who plays first (same rule as せんこう) | Play First |
| アニメ | Animation | | COM option: battle animation On/Off | Battle Scenes |
| まだら | Mixed | | Cat Lineup (ねこのならび) start formation: blue and pink cats alternate in a 4x4 checker, vs ふつう Normal's 2x2 quadrants (`options_edit` scene). Not a COM level (those are Normal/Smart/Genius) | Fickle, Spotty (read as a COM level), Spotted (49 px, over the 42 px box) |
| あそび・ねる | Play/Sleep | | Rules option | |

## Decisions from earlier batches
- b001 ひとりであさにゃん / ふたりであさにゃん / いろいろかえてみる -> Play Alone / Play Together / Change Things (plaza menu; あさにゃん is the title's nickname, not carried)
- b001 デスにゃんこ -> Death Kitty (fence graffiti: edgy "Death" + cute にゃんこ)
- b001 {cat1}/{cat2} and Ⓐ print an icon at the line's left edge, and the pickup box's {item} slot is fixed on row 0: `batches.py check` enforces both
- b001 つぎも ガンバレ! -> Keep It Up / Next Stage! (stage-clear screen, not a loss)
