 .text
.global lk_icon_track,lk_icon_grid
lk_icon_track:
 move.l 0x460d16f0,%d0
 cmpi.l #6,%d0
 bcc 1f
 move.l -24(%a6,%d0.l*4),%a3
 jmp 0x400358d6
1: cmpi.l #7,%d0
 beq 2f
 lea ico_locked,%a3
 jmp 0x400358d6
2: lea ico_fold,%a3
 jmp 0x400358d6
lk_icon_grid:
 move.l 0x460d16f0,%d0
 cmpi.l #6,%d0
 bcc 1f
 move.l -24(%a6,%d0.l*4),-(%sp)
 jmp 0x4003cf8e
1: cmpi.l #7,%d0
 beq 2f
 pea ico_locked
 jmp 0x4003cf8e
2: pea ico_fold
 jmp 0x4003cf8e
