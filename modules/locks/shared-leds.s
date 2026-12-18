| Selection-specific bridge. Preserve entry registers for each real owner.
.include "remix.inc"
.text
.global lks_shared_leds
lks_shared_leds:
 tst.l 0x80000012
 beq 1f
 .if LKS_CHORDS
 jmp ch_kbd_pass
 .else
 jmp lk_leds
 .endif
1:
 move.l %d0,-(%sp)
 move.l 0x460d16f0,%d0
 cmpi.l #6,%d0
 beq 2f
 move.l (%sp)+,%d0
 .if LKS_BP
 jmp ot_led_hook
 .else
 jmp lk_leds
 .endif
2:
 move.l (%sp)+,%d0
 jmp lk_leds

.if LKS_CHORDS
.global lks_shared_list,lks_shared_bar
lks_shared_list:
 tst.l 0x80000012
 bne 1f
 move.l #lks_mode_names,%d6
 jmp 0x40035a00
1: jmp ch_lbl_list
lks_shared_bar:
 tst.l 0x80000012
 bne 1f
 movea.l #lks_mode_names,%a0
 jmp 0x4003604c
1: jmp ch_lbl_bar
.endif
