typedef unsigned U;
typedef unsigned char C;
#define B(a) (*(volatile C *)(a))
#define W(a) (*(volatile U *)(a))
extern void lk_midi_pad(U, U);
extern U PAD_HELD, EDIT_HELD, LAST_PAD[], lk_target_override, lk_background;
static C owned[2048] __attribute__((section(".data"))) = {0};
static U last[8] __attribute__((section(".data"))) = {~0u, ~0u, ~0u, ~0u,
                                                      ~0u, ~0u, ~0u, ~0u};
static void one(U t, U n, U on) {
  U h = PAD_HELD, e = EDIT_HELD, l = LAST_PAD[t], o = lk_target_override,
    b = lk_background;
  if (e && t == B(0x100b14cc))
    return;
  lk_background = 1;
  lk_target_override = t;
  EDIT_HELD = 0;
  lk_midi_pad(n, on);
  PAD_HELD = h;
  LAST_PAD[t] = l;
  EDIT_HELD = e;
  lk_target_override = o;
  lk_background = b;
}
extern U bl_linked(U), bl_owner(U), bl_map_chain(U);
extern void lk_record_begin(U), lk_record_end(void),
    nl_record_sync(U) __attribute__((weak));
extern U lk_record_step;
static void pad(U t, U n, U on) {
  U o = bl_owner(t), e = o + 1;
  while (e < 8 && bl_linked(e))
    e++;
  U c = bl_map_chain(1);
  if (on)
    lk_record_begin(o);
  for (U k = o; k < e; k++) {
    one(k, n, on);
    if (on && k == o && lk_record_step < 64 && nl_record_sync)
      nl_record_sync(o);
  }
  if (on)
    lk_record_end();
  bl_map_chain(c);
}
U lkm_on(U mask, U ch, const C *m) {
  U n = m[0], hit = 0, groups = 0;
  if (ch > 15 || n > 127 || !m[1] || B(0x8000004b) != 3)
    return mask;
  for (U t = 0; t < 8; t++)
    if (B(0x80000063 + t) == 6 &&
        ((mask & (1u << t)) || ((mask & 256) && t == B(0x80000000)))) {
      U g = 1u << bl_owner(t);
      if (!(groups & g)) {
        pad(t, (n + 80) & 15, 1);
        groups |= g;
      }
      last[t] = (ch << 7) | n;
      last[bl_owner(t)] = (ch << 7) | n;
      hit |= 1u << t;
    }
  if (!hit)
    return mask;
  owned[128 * ch + n] |= hit;
  U out = mask & ~hit;
  if (mask & 256)
    out &= ~256u;
  if (!(out & 511))
    *(volatile unsigned short *)(0x46c78d70 + 2 * (128 * ch + n)) = 0x2000;
  return out;
}
void lkm_off(const C *m) {
  U ch = m[0] & 15, n = m[1] & 127, bits = owned[128 * ch + n], groups = 0;
  owned[128 * ch + n] = 0;
  for (U t = 0; t < 8; t++)
    if ((bits & (1u << t)) && last[bl_owner(t)] == ((ch << 7) | n)) {
      last[t] = ~0u;
      U g = 1u << bl_owner(t);
      if (!(groups & g)) {
        pad(t, (n + 80) & 15, 0);
        last[bl_owner(t)] = ~0u;
        groups |= g;
      }
    }
}

extern C lb_rx_internal __attribute__((weak));
static unsigned short private_map[2048]
    __attribute__((section(".data"))) = {[0 ... 2047] = 65535};
static U private_time[2048]
    __attribute__((section(".data"))) = {[0 ... 2047] = 0xffffffffu},
    private_count[16] __attribute__((section(".data"))) = {0};
static U depth __attribute__((section(".data"))) = 0,
               active __attribute__((section(".data"))) = 0, index, ch, smap,
               stime, scount;
void lkm_life_enter(const C *m) {
  if (depth++)
    return;
  active = 0;
  if (!&lb_rx_internal || !lb_rx_internal)
    return;
  U type = m[0] & 240;
  if (type != 128 && type != 144)
    return;
  ch = m[0] & 15;
  index = 128 * ch + (m[1] & 127);
  smap = *(volatile unsigned short *)(0x46c78d70 + 2 * index);
  stime = W(0x46c803d6 + 4 * index);
  scount = W(0x46c7fe4c + 4 * ch);
  *(volatile unsigned short *)(0x46c78d70 + 2 * index) = private_map[index];
  W(0x46c803d6 + 4 * index) = private_time[index];
  W(0x46c7fe4c + 4 * ch) = private_count[ch];
  active = 1;
}
void lkm_life_leave(void) {
  if (!depth || --depth || !active)
    return;
  private_map[index] = *(volatile unsigned short *)(0x46c78d70 + 2 * index);
  private_time[index] = W(0x46c803d6 + 4 * index);
  private_count[ch] = W(0x46c7fe4c + 4 * ch);
  *(volatile unsigned short *)(0x46c78d70 + 2 * index) = smap;
  W(0x46c803d6 + 4 * index) = stime;
  W(0x46c7fe4c + 4 * ch) = scount;
  active = 0;
}
