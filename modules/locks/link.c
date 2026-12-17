typedef unsigned U;
typedef unsigned char C;
#define W(a) (*(volatile U *)(a))
#define B(a) (*(volatile C *)(a))
extern U nl_linked(U) __attribute__((weak)), nl_owner(U) __attribute__((weak)),
    nl_chain(U) __attribute__((weak));
extern U lk_target_override, lk_background, PAD_HELD;
extern C lk_bank[];
extern void lk_midi_pad(U, U), lk_release_one(U);
U bl_owner(U t) { return nl_owner ? nl_owner(t) : t; }
U bl_linked(U t) { return nl_linked ? nl_linked(t) : 0; }
U bl_map_chain(U v) { return nl_chain ? nl_chain(v) : 0; }
extern void lk_record_begin(U), lk_record_end(void);
extern U lk_record_step;
extern void nl_record_sync(U) __attribute__((weak));
U bl_pad(U pad, U edge) {
  if (!nl_owner || W(0x80000012) || W(0x460d1736) || W(0x460d16f0) != 6)
    return 0;
  U t = B(0x100b14cc), o = bl_owner(t), e = o + 1;
  while (e < 8 && bl_linked(e))
    e++;
  if (e == o + 1)
    return 0;
  U prior = lk_target_override, bg = lk_background, held = PAD_HELD,
    c = bl_map_chain(1);
  if (edge)
    lk_record_begin(o);
  for (U k = o; k < e; k++) {
    lk_target_override = k;
    lk_background = k == t ? bg : 1;
    if (!edge)
      PAD_HELD = held;
    lk_midi_pad(pad, edge);
    if (edge && k == o && lk_record_step < 64 && nl_record_sync)
      nl_record_sync(o);
  }
  if (!edge)
    PAD_HELD = held & ~(1u << (pad & 15));
  else
    lk_record_end();
  lk_target_override = prior;
  lk_background = bg;
  bl_map_chain(c);
  return 1;
}
U bl_has(U t, U pad) {
  if (t > 7 || pad > 15)
    return 0;
  U o = bl_owner(t), e = o + 1;
  while (e < 8 && bl_linked(e))
    e++;
  for (U k = o; k < e; k++)
    for (U j = 0; j < 30; j++)
      if (lk_bank[pad * 256 + k * 32 + j] != 255)
        return 1;
  return 0;
}
static C clip[8][32];
static U count __attribute__((section(".data"))) = 0;
void bl_clip(U key, U pad, U t) {
  U o = bl_owner(t), e = o + 1;
  while (e < 8 && bl_linked(e))
    e++;
  if (e == o + 1 && key != 0x29)
    return;
  for (U k = o; k < e; k++)
    for (U j = 0; j < 32; j++) {
      C *v = &lk_bank[pad * 256 + k * 32 + j];
      if (key == 0x29)
        clip[k - o][j] = *v;
      else if (key == 0x28)
        *v = 255;
      else if (key == 0x27 && k - o < count)
        *v = clip[k - o][j];
    }
  if (key == 0x29)
    count = e - o;
}
void bl_edit_release(U t) {
  U o = bl_owner(t), e = o + 1;
  while (e < 8 && bl_linked(e))
    e++;
  for (U k = o; k < e; k++)
    lk_release_one(k);
}
