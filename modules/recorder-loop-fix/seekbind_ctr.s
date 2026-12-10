| FLEX seek-bind B (second cave, paired with A) -- hooked on the bind's
| per-voice counter bump (0x4000f834: addql #1,(144,a2) / movel a0,(152,a2),
| 8 bytes). Leave the counter alone only where seek-bind A continues the
| voice: a same-sample re-bind of a FLEX recorder buffer (+0x14 = 1, slot
| byte +0x15 >= 128) whose recorder re-armed since the voice's last bind
| (0x46c7fa84[slot-128] differs from the voice's +0x58, which the bind
| updates only later, at 0x4000f8c8). Every other bind bumps it as stock
| does, so the frame builder sends a re-trigged voice as new (#1394).
| Always replays the store. d0 and d1 are free here (the bind reloads both
| at 0x4000f83c); a1 is kept. Entry: (sp) = return, bind's sp@N = (N+4,sp);
| the slot is the bind's sp@68, as stock reads it at 0x4000f888.
        .text
        .globl  rlf_seekbind_ctr
rlf_seekbind_ctr:
seekB:  movel   %a0,(152,%a2)
        tstb    (59,%sp)
        beqs    bump
        tstb    (21,%a2)
        bges    bump
        moveb   (20,%a2),%d0
        cmpib   #1,%d0
        bnes    bump
        movel   (72,%sp),%d0
        addil   #-128,%d0
        movel   %a1,-(%sp)
        lea     0x46c7fa84,%a1
        movel   (0,%a1,%d0:l:4),%d0
        movel   (%sp)+,%a1
        cmpl    (88,%a2),%d0
        bnes    keep
bump:   addql   #1,(144,%a2)
keep:   rts
