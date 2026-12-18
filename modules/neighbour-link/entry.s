.include "remix.inc"
.text
.global nl_voice,nl_voice_native,nl_lights
nl_voice:
 lea -16(%sp),%sp
 movem.l %d0-%d1/%a0-%a1,(%sp)
 move.l 32(%sp),-(%sp)
 move.l 32(%sp),-(%sp)
 move.l 32(%sp),-(%sp)
 move.l 32(%sp),-(%sp)
 jsr nl_trigger
 lea 16(%sp),%sp
 move.l %d0,20(%sp)
 movem.l (%sp),%d0-%d1/%a0-%a1
 lea 16(%sp),%sp
nl_voice_native:
 .if NL_BP
 jmp ot_live_req_hook
 .endif
 lea -24(%sp),%sp
 movem.l %d2-%d6/%a2,(%sp)
 jmp 0x40005038
nl_lights:
 lea -60(%sp),%sp
 movem.l %d0-%d7/%a0-%a6,(%sp)
 jsr nl_tick
 movem.l (%sp),%d0-%d7/%a0-%a6
 lea 60(%sp),%sp
 lea -68(%sp),%sp
 movem.l %d2-%d6/%a2-%a5,(%sp)
 jmp 0x40043fe4
