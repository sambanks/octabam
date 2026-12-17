/* NEIGHBOR LINK: no RECEIVE, machine rename, colours or DSP changes. */
typedef unsigned U;
typedef unsigned char C;
#define W(a) (*(volatile U *)(a))
#define B(a) (*(volatile C *)(a))
static U chain __attribute__((section(".data"))) = 0;
U nl_chain(U v) {
  U old = chain;
  chain = v;
  return old;
}
U nl_linked(U t) {
  U b = W(0x46c82456), p = B(0x80000003);
  return t > 0 && t < 8 && b >= 0x40000000 && b < 0x41000000 && p < 4 &&
         B(b + 6322 * p + 0x8eda2 + t) == 3 &&
         B(b + 6322 * p + 0x8ef6c + 30 * t) == 1;
}
U nl_owner(U t) {
  while (nl_linked(t))
    t--;
  return t;
}
extern U nl_voice_native(U, U, U, U);
U nl_trigger(U t, U n, U f, U s) {
  if (t >= 8 || chain)
    return t;
  if (!W(0x80000012) && !W(0x460d1736) && W(0x460d16f0) == 6)
    return t;
  U o = nl_owner(t);
  chain = 1;
  for (U k = o + 1; k < 8 && nl_linked(k); k++)
    if (k != t)
      nl_voice_native(k, n, f, s);
  if (o != t)
    nl_voice_native(o, n, f, s);
  chain = 0;
  return t;
}
static C snapshot[8][80];
static U identity[8] __attribute__((section(".data"))) = {0};
void nl_tick(void) {
  if (W(0x80000012))
    return;
  U b = W(0x46c82456), pat = B(0x80000004), t = B(0x100b14cc),
    part = B(0x80000003);
  if (b < 0x40000000 || b >= 0x41000000 || pat > 15 || part > 3)
    return;
  U p = b + 36568 * pat, owner = 0;
  for (U k = 1; k < 8; k++) {
    if (!nl_linked(k)) {
      identity[k] = 0;
      owner = k;
      continue;
    }
    U src = p + 2330 * owner, dst = p + 2330 * k, key = p + part, back = 0;
    if (identity[k] == key) {
      U same = 1;
      for (U i = 0; i < 80; i++)
        if (B(src + i) != B(dst + i) || B(src + i) != snapshot[k][i]) {
          same = 0;
          break;
        }
      if (same)
        continue;
      if (t == k)
        for (U i = 0; i < 80; i++)
          if (B(dst + i) != snapshot[k][i]) {
            back = 1;
            break;
          }
    }
    for (U i = 0; i < 80; i++) {
      C v = B(src + i);
      if (back) {
        C changed = B(dst + i) ^ snapshot[k][i];
        v = (v & ~changed) | (B(dst + i) & changed);
        B(src + i) = v;
        B(0x1001614e + 36568 * pat + 2330 * owner + i) = v;
      }
      B(dst + i) = v;
      snapshot[k][i] = v;
    }
    if (back) {
      W(b + 0x9b332) = 1;
      W(0x100f8598) = 1;
    }
    identity[k] = key;
  }
}

/* Live recording is owner-first; publish its mask before child p-lock writes.
 * This is one-way, so child edits cannot create an extra owner trig mid-hit. */
void nl_record_sync(U o) {
  U b = W(0x46c82456), pat = B(0x80000004), part = B(0x80000003);
  if (o >= 8 || b < 0x40000000 || b >= 0x41000000 || pat > 15 || part > 3)
    return;
  U p = b + 36568 * pat, src = p + 2330 * o;
  for (U k = o + 1; k < 8 && nl_linked(k); k++) {
    U dst = p + 2330 * k;
    for (U i = 0; i < 80; i++) {
      C v = B(src + i);
      B(dst + i) = v;
      B(0x1001614e + 36568 * pat + 2330 * k + i) = v;
      snapshot[k][i] = v;
    }
    identity[k] = p + part;
  }
  W(b + 0x9b332) = 1;
  W(0x100f8598) = 1;
}
