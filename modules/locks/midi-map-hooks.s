.text
.globl lkm_on_hook,lkm_off_hook
lkm_on_hook:
 lea -60(%sp),%sp
 movem.l %d0-%d7/%a0-%a6,(%sp)
 move.l %a3,-(%sp)
 move.l %d4,-(%sp)
 move.l %d3,-(%sp)
 jsr lkm_on
 lea 12(%sp),%sp
 move.l %d0,12(%sp)
 movem.l (%sp),%d0-%d7/%a0-%a6
 lea 60(%sp),%sp
 tst.w %d3
 beq 1f
 move.b 0x8000004b,%d5
 beq 1f
 jmp 0x4000e356
1: jmp 0x4000e792
.macro LIFE_ENTER
 lea -60(%sp),%sp
 movem.l %d0-%d7/%a0-%a6,(%sp)
 move.l 64(%sp),-(%sp)
 jsr lkm_life_enter
 addq.l #4,%sp
 movem.l (%sp),%d0-%d7/%a0-%a6
 lea 60(%sp),%sp
.endm
.macro LIFE_LEAVE
 lea -60(%sp),%sp
 movem.l %d0-%d7/%a0-%a6,(%sp)
 jsr lkm_life_leave
 movem.l (%sp),%d0-%d7/%a0-%a6
 lea 60(%sp),%sp
 rts
.endm
.globl lkm_life_on
lkm_life_on:
 LIFE_ENTER
 move.l 8(%sp),-(%sp)
 move.l 8(%sp),-(%sp)
 bsr lkm_native_on
 addq.l #8,%sp
 LIFE_LEAVE
lkm_native_on:
 lea -44(%sp),%sp
 movem.l %d2-%d7/%a2-%a6,(%sp)
 jmp 0x4000e020
lkm_off_hook:
 LIFE_ENTER
 lea -60(%sp),%sp
 movem.l %d0-%d7/%a0-%a6,(%sp)
 move.l 64(%sp),-(%sp)
 jsr lkm_off
 addq.l #4,%sp
 movem.l (%sp),%d0-%d7/%a0-%a6
 lea 60(%sp),%sp
 move.l 8(%sp),-(%sp)
 move.l 8(%sp),-(%sp)
 bsr lkm_native_off
 addq.l #8,%sp
 LIFE_LEAVE
lkm_native_off:
 lea -44(%sp),%sp
 movem.l %d2-%d7/%a2-%a6,(%sp)
 jmp 0x4000dba0

.text
.globl lkm_menu_read,lkm_menu_write_up,lkm_menu_write_down
lkm_menu_read:
 mvs.b (%a0)+,%d0
 cmpi.l #6,%d0
 bne 1f
 moveq #4,%d0
 bra 2f
1: cmpi.l #4,%d0
 blt 2f
 addq.l #1,%d0
2: move.l %d0,(%a1)+
 cmpa.l #0x8000006b,%a0
 jmp 0x4007c39a
lkm_menu_write_up:
 bsr lkm_menu_raw
 lea 0x80000062,%a0
 jmp 0x4007c2f4
lkm_menu_write_down:
 bsr lkm_menu_raw
 lea 0x80000062,%a0
 jmp 0x4007c350
lkm_menu_raw:
 cmpi.l #4,%d0
 bne 1f
 moveq #6,%d0
 rts
1: cmpi.l #5,%d0
 blt 2f
 subq.l #1,%d0
2: rts
