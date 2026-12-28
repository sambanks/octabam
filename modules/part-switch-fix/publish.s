| The tick owns a1 from the return at 0x400a45a8 until the next
| lea into a1. There are no calls while it builds the audio mask.
| The frame interrupt saves and restores a1. Its first nonzero read
| of the flags can consume them, so publish the whole mask at once.
        .text
        .globl psf_publish
psf_publish:
        move.b  %d0,0x46c7ff62         | displaced Part store, bank already written
        move.l  %a1,0x46c7fa80
        jmp     0x400a4692             | moveq #1,d4 sets the flags for the MIDI path
