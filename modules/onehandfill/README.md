# `onehandfill` -- ONEHANDFILL

Hold **[PAGE]** on its own to play FILL, and let go to stop it. It is the same as **[UP]** + **[PAGE]**, with one hand. On the MKI the key is labelled **[SCALE]**.

## Use

| gesture | what it does |
|---|---|
| **[PAGE]** alone, held | FILL while held (this module) |
| **[UP]** + **[PAGE]** | FILL while **[PAGE]** is held (stock) |
| **[DOWN]** + **[PAGE]** | FILL from the next pattern cycle; at once when stopped (stock) |
| **[UP]** + **[DOWN]** + **[PAGE]** | FILL latched until **[UP]** + **[PAGE]**, or **[PAGE]** alone, ends it (stock) |
| **[FUNC]** + **[PAGE]** | SCALE SETUP (stock) |

**[PAGE]** alone plays FILL where stock's **[PAGE]** alone does nothing or only steps the chromatic keyboard: with GRID RECORDING off, and with the trig keys in TRACKS, CHROMATIC or QUICK MUTE mode. In CHROMATIC stock's **[PAGE]** steps the keyboard's page, which it gives up for FILL; use the other combos or leave CHROMATIC for that. Everywhere else **[PAGE]** keeps its stock function:

- in GRID RECORDING it changes the pattern page;
- with the trig keys in SLOTS, SLICES or DELAY CONTROL mode it does what stock does there, such as stepping the slot or slice pages.

**[PAGE]** alone also ends a latched FILL, at its release, as **[UP]** + **[PAGE]** does.

## How it works

Stock's PAGE handler is `0x4004ffc4` (key, pressed), the same in the MKI and MKII key tables. At `0x40050002` it reads **[UP]** held (`0x46c7ddb6`) into d2, and at `0x40050008` **[DOWN]** held (`0x46c7dbee`) into d4:

| UP | DOWN | press | release |
|---|---|---|---|
| held | -- | FILL on (`0x400a53fc`), momentary flag `0x460d1a8c` = 1 | FILL off (`0x400a5408`) while the flag is set |
| -- | held | `0x400a5460`: every track's FILL pending to the next cycle (`0x46107969`), or active now (`0x46107959`) when stopped | -- |
| held | held | FILL on, flag 0: latched | -- |
| -- | -- | the trig mode's PAGE, `0x4004fd74` (`0x40048890` in GRID RECORDING, `0x460d1736` set) | the same |

`0x4004fd74` switches on the trig mode `0x460d16f0`. In TRACKS (0) and QUICK MUTE (4) it returns at once (`0x4004ffba`). In CHROMATIC (1) it steps the keyboard's page.

The module replaces the read of **[UP]** with a jump to `ohf_up` (six bytes, `jmp`), which resumes at `0x40050008`. `ohf_up` loads stock's **[UP]** word into d2, unless all of these hold:

- **[UP]** and **[DOWN]** are not held;
- GRID RECORDING is off;
- **[FUNC]** is not held (key `0x2d` in the held-key rows `0x46100b18`);
- the trig mode is TRACKS, CHROMATIC or QUICK MUTE.

In that case it sets d2 to 1, as if **[UP]** were held, so stock's own **[UP]** + **[PAGE]** path runs. It does this for the press and for that press's release. `ohf_own` marks a press it took, so a release whose press was stock's stays stock's, whatever key was let go in between.

**[FUNC]** + **[PAGE]** never reaches `0x4004ffc4`: FUNC's key layer takes it, so the **[FUNC]** test is a guard only. With SEQ in the remix, **[TRACK]** + **[PAGE]** is SEQ's: its detour at the handler's entry runs before this one.

## Gate

`tools/verify/verify_onehandfill.py` runs the image under the port, on the MKI and the MKII panel. It checks:

- **[PAGE]** alone in TRACKS, CHROMATIC and QUICK MUTE: FILL while held and off at release, without reaching the trig mode's PAGE;
- the three other trig modes (SLOTS, SLICES, DELAY CONTROL): FILL off, and stock's PAGE reached on press and release;
- **[UP]**, **[DOWN]** and **[UP]** + **[DOWN]** + **[PAGE]**;
- the release orders;
- GRID RECORDING;
- **[FUNC]** + **[PAGE]**.
