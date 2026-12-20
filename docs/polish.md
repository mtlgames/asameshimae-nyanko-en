# Polish pass

Minor review findings, deferred to one pass. `- [ ] id - note`; tick `[x]` when fixed or `waived: reason`.

- [x] oam_plaza_main - reviewer b001: "Change Things" vague, suggested "Settings". waived: いろいろかえてみる is playful ("try changing stuff"); the Options screen heading right after it says "Pick Your Settings!!".
- [x] opt_val_spotted - reviewer b001: Fickle -> Spotty (fixed in b001.fix.tsv).
- [x] gfx_18_win_next_heading - reviewer b001: -> Keep It Up / Next Stage! (fixed).
- [x] oam_opt_sub_rules, oam_opt_edit_rules - reviewer b001: Play First -> First Move (fixed).
- [x] gfx_03_plaza_graffiti - reviewer b001: Death Cat -> Death Kitty (fixed).
- [x] waived: "Set computer level, music and animation." is 35 non-space chars, over the 31-glyph OAM budget, and the JP itself says COMレベル. `oam_opt_desc_com@0F:BEE2` - Set COM level, music and animation - Uses `COM` while its button (`gfx_07_opt_btn_com`) says `Computer` and D4 prefers avoiding abbreviations (though JP itself writes `COMレベル`) - `Set computer level,\nmusic and animation.` (if box width allows; otherwise `COM` is acceptable)
- [x] waived: the noun phrase reads naturally as a menu description and the story pass already passed this chapter. `oam_opt_desc_solo@0F:C063` - Settings for playing alone - Uses a noun phrase whereas the other five `oam_opt_desc_*` lines all use imperative verbs (`Set ...`, `Choose ...`, `Go back ...`), even though JP shares the same `〜のせっていをします` phrasing as `oam_opt_desc_rules` - `Set options for\nplaying alone.`
- [x] waived: "Next up: battle!" is a normal spoken callout, and an edit now re-opens the passed story chapter. `prompt_08_next_battle@04:B580` - "Next is battle!" - The colon in `Next up:\nbattle!` reads slightly like a title card compared to the rabbit mascot's spoken voice across the rest of the prompt box - `Next up,\nbattle!` (or `Battle's\nup next!`)
- [x] waived: the reviewer marks it optional and clear as is; "Your cat" says whose cat the item protects. `topbox_09_desc_fishbone@01:8958` - "Fish Bone: can no longer be battled" - Shifts from the impersonal third-person verb-phrase structure used by the other five item descriptions (`Wakes...`, `Sends...`, `Puts...`, `Wins...`, `Wins over...`) to second-person `Your cat\ncan't be\nbattled.`; mechanically clear as-is, so optional - `Fish Bone\nKeeps a cat\nsafe from\nbattles.`
