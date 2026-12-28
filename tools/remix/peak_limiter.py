"""Stereo block peak limiter shared by SHATTER and RESONATOR.

The effect writes its mixed block first. A second pass applies one linked
attenuation, computed from that same block, so the first transient is covered.
No makeup gain. Its default ceiling range is 0.75 to 0.25 FS; callers may
choose a lower floor. Quiet input below the active ceiling retains unity gain.

collect=False: the module's sample loop measures the block's peak itself and
leaves it in the peak cell, so its source has no LIMIT_COLLECT line and the
left and right cells are unused.
"""


def source(prefix, threshold, level, gain, left, right, peak, start, knob,
           min_ceiling=0.25, smooth_bypass=False, collect=True):
    span_word = round((0.75 - min_ceiling) * (1 << 23))
    ceiling_note = ("ceiling range 0.75 to 0.25 FS" if min_ceiling == 0.25
                    else f"ceiling span {0.75 - min_ceiling:.3f} FS")
    drop_note = ("LIM*0.5/128, max ceiling 0.25 FS" if min_ceiling == 0.25
                 else f"LIM*{0.75 - min_ceiling:.2f}/128, min ceiling {min_ceiling:.2f} FS")
    def cell(offset):
        return f"x:(r7+${offset:02x})"
    t, e, g, l, r, p, s = map(cell, (threshold, level, gain, left, right, peak, start))
    threshold_code = f"""        move    x:(r6+${knob:x}),a
        and     #>$7f00,a
        beq     {prefix}off
        asl     #$8,a,a
        move    a,x0
        move    #>${span_word:06x},y1            ; {ceiling_note}
        mpy     x0,y1,a
        move    #>$600000,b            ; 0.75 FS base ceiling
        sub     a,b                     ; {drop_note}
        move    b,{t}
        bra     {prefix}ready
{prefix}off:
        clr     a
        move    a,{t}
        move    a,{e}                 ; clear release while bypassed
{prefix}ready:
"""
    prepare = f"""        move    r0,{s}
"""
    if collect:
        prepare += f"""        clr     a
        move    a,{p}
"""
    measure = f"""        move    {l},a
        abs     a
        move    a,x1
        move    {r},a
        abs     a
        cmp     x1,a
        tlt     x1,a
        move    {p},b
        cmp     b,a
        tlt     b,a
        move    a,{p}
"""
    if smooth_bypass:
        bypass = f"""{prefix}zzrelease:
; LIM off: return a previous attenuation to unity over the limiter release.
        move    {g},x0
        move    #>$7f4f10,y1
        mpy     x0,y1,a
        add     #>$00b0ef,a
        move    #>$7f0000,x0
        cmp     x0,a
        move    #>$7fffff,x0
        tge     x0,a
        move    a,{g}
        cmp     x0,a
        beq     {prefix}done
        move    {s},r0
        move    {g},y1
        do      n7,>{prefix}zzscale
        move    x:(r0),x0
        mpy     x0,y1,a
        move    a,x:(r0)+
        move    x:(r0),x0
        mpy     x0,y1,a
        move    a,x:(r0)+
{prefix}zzscale:
        nop
"""
        bypass_branch = f"        beq     {prefix}zzrelease\n"
    else:
        bypass = ""
        bypass_branch = f"        beq     {prefix}done\n"
    active_bypass_skip = (f"        bra     {prefix}done\n"
                          if smooth_bypass else "")
    finish = f"""        move    {t},a
        tst     a
{bypass_branch.rstrip()}
; Block envelope: immediate attack, approximately 63 ms release at 15 frames.
        move    {e},x0
        move    #>$7f4f10,y1
        mpy     x0,y1,a
        move    {p},b
        cmp     b,a
        tlt     b,a
        move    a,{e}
        move    {t},b
        cmp     b,a
        ble     {prefix}done
; g = ceiling / max(current block peak, released envelope), always < 1.
        move    a,x0
        move    b,y1
        move    y1,a
        andi    #$fe,ccr
        do      #$18,>{prefix}quot
        div     x0,a
{prefix}quot:
        move    a0,{g}
        move    {s},r0
        move    {g},y1
        do      n7,>{prefix}scale
        move    x:(r0),x0
        mpy     x0,y1,a
        move    a,x:(r0)+
        move    x:(r0),x0
        mpy     x0,y1,a
        move    a,x:(r0)+
{prefix}scale:
        nop
{active_bypass_skip}{bypass}
{prefix}done:
"""
    return {"; LIMIT_THRESHOLD": threshold_code,
            "; LIMIT_PREPARE": prepare,
            **({"; LIMIT_COLLECT": measure} if collect else {}),
            "; LIMIT_FINISH": finish}
