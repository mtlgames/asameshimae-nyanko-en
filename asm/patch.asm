; Asameshimae Nyanko (SNES) English translation engine patch (Phase 5)
; Assembled with: tools/asar/asar.exe --fix-checksum=off asm/patch.asm <rom>
;
; Memory map (LoROM, expanded 1 MiB -> 2 MiB, header $7FD7 = $0B):
;   Bank $20 ($100000): Engine routines, opt8 width table, relocated OAM lists & tile-strings
;   Bank $21 ($108000): Relocated LZ block 053583 (plaza / cats / options)
;   Bank $22 ($110000): Relocated LZ block 06BA4E (island map + stage plates)
;   Bank $23 ($118000): Reserved for relocated LZ block 063B33 (result screens)

asar 1.90
lorom

; ---- Header: expand ROM size 1 MiB ($0A) -> 2 MiB ($0B) ----
org $00FFD7
    db $0B

; ---- Relocated LZ block pointers ----
; 00:9046: plaza/cats/options block 053583 (orig $0A:B583 -> $21:8000)
org $009046
    lda #$21 : pha
    lda #$80 : pha
    lda #$00 : pha

; 00:923A: island map block 06BA4E (orig $0D:BA4E -> $22:8000)
org $00923A
    lda #$22 : pha
    lda #$80 : pha
    lda #$00 : pha

; 00:9521: result screens block 063B33 (orig $0C:BB33 -> $23:8000)
org $009521
    lda #$23 : pha
    lda #$80 : pha
    lda #$00 : pha

; ---- Bank $20 addresses for relocated OAM lists & pointer tables ----
!BANK_OAM       = $20
!TBL_BREED      = $208100   ; 4 x u16 (replaces 0F:BE14)
!TBL_OPT_DESC   = $208110   ; 5 x u16 (replaces 0F:BE7C)
!TBL_OPT_SUB    = $20811A   ; 5 x u16 (replaces 0F:BE86)
!TBL_TSTR       = $208130   ; 19 x u16 (replaces 0F:C1D9)

; Fixed 256-byte slots in bank $20 for direct bank-00 OAM list callers
!OAM_PLAZA_TITLE = $8200    ; replaces 0F:BD24
!OAM_PLAZA_MAIN  = $8300    ; replaces 0F:BD4D
!OAM_PLAZA_START = $8400    ; replaces 0F:BDAE
!OAM_CATS_HEAD   = $8500    ; replaces 0F:BDE3
!OAM_OPT_BOXES   = $8600    ; replaces 0F:C0D1
!OAM_OPT_COM     = $8700    ; replaces 0F:C152
!OAM_OPT_RULES   = $8800    ; replaces 0F:C17B
!OAM_OPT_SOLO    = $8900    ; replaces 0F:C1B8

; ---- Repoint Plaza / Cats direct OAM pointers & bank ----
org $00B156
    lda.b #!OAM_CATS_HEAD&$FF
    sta $89
    lda.b #!OAM_CATS_HEAD>>8
    sta $8A

org $00B1C7
    lda.l !TBL_BREED,x
    sta $89
    lda.l !TBL_BREED+1,x
    sta $8A

org $00B1E3
    lda.b #!OAM_PLAZA_TITLE&$FF
    sta $89
    lda.b #!OAM_PLAZA_TITLE>>8
    sta $8A

org $00B1F6
    lda.b #!OAM_PLAZA_MAIN&$FF
    sta $89
    lda.b #!OAM_PLAZA_MAIN>>8

org $00B1FE
    lda.b #!OAM_PLAZA_START&$FF
    sta $89
    lda.b #!OAM_PLAZA_START>>8

org $00B2D6
    lda.b #!BANK_OAM
    sta $8B

; ---- Repoint Options description / subheader / value pointers & banks ----
org $00B328
    lda.l !TBL_OPT_DESC,x
    sta $89
    lda.l !TBL_OPT_DESC+1,x
    sta $8A

org $00B33C
    lda.l !TBL_OPT_SUB,x
    sta $89
    lda.l !TBL_OPT_SUB+1,x
    sta $8A
    lda.b #!BANK_OAM
    sta $8B

; Preview values on options hover (offset deltas from 0F:C1D9 preserved at !TBL_TSTR)
org $00B382
    lda.l !TBL_TSTR+$00,x : sta $89 : lda.l !TBL_TSTR+$01,x
org $00B39E
    lda.l !TBL_TSTR+$22,x : sta $89 : lda.l !TBL_TSTR+$23,x
org $00B3BB
    lda.l !TBL_TSTR+$12,x : sta $89 : lda.l !TBL_TSTR+$13,x
org $00B3DB
    lda.l !TBL_TSTR+$1A,x : sta $89 : lda.l !TBL_TSTR+$1B,x
org $00B3FC
    lda.l !TBL_TSTR+$1E,x : sta $89 : lda.l !TBL_TSTR+$1F,x
org $00B41F
    lda.l !TBL_TSTR+$04,x : sta $89 : lda.l !TBL_TSTR+$05,x
org $00B443
    lda.l !TBL_TSTR+$0A,x : sta $89 : lda.l !TBL_TSTR+$0B,x
org $00B466
    lda.l !TBL_TSTR+$0E,x : sta $89 : lda.l !TBL_TSTR+$0F,x

; ---- Repoint Options edit subscreens ----
; Formation edit checkboxes (0F:C0D1 -> !OAM_OPT_BOXES)
org $00B4AA
    lda.b #!OAM_OPT_BOXES&$FF : sta $89
    lda.b #!OAM_OPT_BOXES>>8  : sta $8A
    lda.b #!BANK_OAM          : sta $8B
org $00B4D8
    lda.l !TBL_TSTR+$00,x : sta $89 : lda.l !TBL_TSTR+$01,x

; Solo edit ("Which side?")
org $00B507
    lda.b #!OAM_OPT_SOLO&$FF : sta $89
    lda.b #!OAM_OPT_SOLO>>8  : sta $8A
org $00B523
    lda.l !TBL_TSTR+$22,x : sta $89 : lda.l !TBL_TSTR+$23,x

; Rules edit (adjust row-0 start X $D0->$C4, step $28->$24 so "Random" fits cleanly inside box)
org $00B552
    lda.b #!OAM_OPT_RULES&$FF : sta $89
    lda.b #!OAM_OPT_RULES>>8  : sta $8A
org $00B565
    lda #$BE
org $00B56E
    lda.l !TBL_TSTR+$12,x : sta $89 : lda.l !TBL_TSTR+$13,x
org $00B5AC
    sbc #$24
org $00B5C1
    lda.l !TBL_TSTR+$1A,x : sta $89 : lda.l !TBL_TSTR+$1B,x
org $00B60E
    lda.l !TBL_TSTR+$1E,x : sta $89 : lda.l !TBL_TSTR+$1F,x

; COM edit (adjust row-0 start X $C0->$C6, step $28->$30 so "Normal / Smart / Genius" have generous even gaps)
org $00B64C
    lda.b #!OAM_OPT_COM&$FF : sta $89
    lda.b #!OAM_OPT_COM>>8  : sta $8A
org $00B65F
    lda #$C0
org $00B668
    lda.l !TBL_TSTR+$04,x : sta $89 : lda.l !TBL_TSTR+$05,x
org $00B6A0
    sbc #$30
org $00B6B5
    lda.l !TBL_TSTR+$0A,x : sta $89 : lda.l !TBL_TSTR+$0B,x
org $00B704
    lda.l !TBL_TSTR+$0E,x : sta $89 : lda.l !TBL_TSTR+$0F,x

; Lone "Normal"/"Mixed" under the lineup description: start X $74->$69 so the English value centres
org $00B373
    lda #$69

; ---- $00:B744 tile_str_opt writer: bank $20 + proportional X advance ----
org $00B744
    lda.b #!BANK_OAM
    sta $8B

; Hook 00:B769 (7 bytes: A5 58 18 69 08 85 58) -> JSL tile_str_adv + 3 NOPs
org $00B769
    jsl tile_str_adv
    nop : nop : nop

; ---- $00:B773 oam_opt writer: bank $20, 8x8 sprite size ($00 instead of $AA), start at sprite 0 ----
org $00B773
oam_opt_init:
    lda.b #!BANK_OAM    ; 2B: set $8B = bank $20
    sta $8B             ; 2B
    ldx #$0F            ; 2B: loop 16 bytes $0411..$0420 (sprites 0..63 size bits ONLY)
.clr:
    stz $0411,x         ; 3B: sprites 0..63 = 8x8 (allows 8x16 stacked pairs & 8x8 ASCII)
    dex                 ; 1B
    bpl .clr            ; 2B (total 12B, ends at $00:B77E)
    ldx #$00            ; $00:B77F: start at sprite 0 (up to 63 sprites = 252 bytes)

; ---- Bank $20 engine code ----
!OPT8_WIDTHS = $208040  ; 128-byte pixel advance table written by tools/insert.py

org $208000
tile_str_adv:
    ; Called in M=8, X=8 mode after INY at 00:B761. Last tile byte is at [$89], y-1.
    dey
    lda [$89],y
    iny
    phx
    tax
    lda.l !OPT8_WIDTHS,x
    plx
    clc
    adc $58
    sta $58
    rtl

assert pc() <= $208040
