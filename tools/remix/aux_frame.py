"""Bind the per-frame engine to the addresses from this payload's link."""


def bind(source, tag, engine, entries):
    base = 0x36500 if tag == "A" else 0x36600
    for offset in (0, 0xa0, 0xb3, 0xc0, 0xff):
        source = source.replace(f"${0x36500 + offset:x}", f"${base + offset:x}")
    # The engine has no dry input. DEL and REV must stay zero so it
    # cannot register a phantom sender. Pack page two like the DSP record.
    knobs = [p.default or 0 for p in engine.params]
    words = {i: knobs[i] << 16 for i in range(2, 6)}
    for i in range(3):
        words[12 + i] = knobs[6 + 2*i] << 16 | knobs[7 + 2*i] << 8
    preset = "\n".join(f"        move    #>${word:x},a\n        move    a,x:>${base+0xa0+i:x}"
                       for i, word in words.items())
    return (source.replace("; AUX_PRESET", preset)
            .replace("$fab101", f"${entries[0]:x}").replace("$fab102", f"${entries[1]:x}"))
