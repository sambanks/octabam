/* LOCKS scope engine. No KITS private symbols, file calls or fixed RAM.
 * A host or ColdFire adapter supplies the active 4096-byte pad bank.
 * File serialization and STORE event registration belong to store-adapter.s.
 */
typedef unsigned U;
typedef unsigned char C;
#define BYTES 4096u
#define PARTS 64u
#define KITS 255u
#define SCOPES (PARTS + KITS)
extern C lk_bank[BYTES];
static C working[SCOPES][BYTES], saved[SCOPES][BYTES];
static C work_valid[SCOPES], save_valid[SCOPES];
static U bindings[PARTS], active = SCOPES, dirty;
/* .bss is not cleared by the firmware loader. This sentinel must be loaded. */
static U initialized __attribute__((section(".data"))) = 0;

static void copy(C *d, const C *s) {
  for (U i = 0; i < BYTES; i++)
    d[i] = s[i];
}
static void empty(C *d) {
  for (U i = 0; i < BYTES; i++)
    d[i] = 255;
}
static void flush(void) {
  if (active < SCOPES && dirty) {
    copy(working[active], lk_bank);
    work_valid[active] = 1;
    dirty = 0;
  }
}
void lks_reset(void) {
  for (U i = 0; i < SCOPES; i++)
    work_valid[i] = save_valid[i] = 0;
  for (U i = 0; i < PARTS; i++)
    bindings[i] = i;
  active = SCOPES;
  dirty = 0;
  initialized = 1;
}
extern U kits_companion_key(U, U) __attribute__((weak));
static void init(void) {
  if (!initialized)
    lks_reset();
}
U lks_select(U bank, U part) {
  init();
  if (bank >= 16 || part >= 4)
    return 0;
  U slot = 4 * bank + part;
  if (kits_companion_key) {
    U kit = kits_companion_key(bank, part);
    bindings[slot] = kit < KITS ? PARTS + kit : slot;
  }
  U key = bindings[slot];
  if (key != active) {
    flush();
    active = key;
    if (work_valid[key])
      copy(lk_bank, working[key]);
    else
      empty(lk_bank);
  }
  return 1;
}
void lks_edit(void) {
  init();
  if (active < SCOPES)
    dirty = 1;
}
void lks_part_save(U bank, U part) {
  if (!lks_select(bank, part))
    return;
  flush();
  copy(saved[active], lk_bank);
  save_valid[active] = 1;
}
void lks_part_reload(U bank, U part) {
  if (!lks_select(bank, part))
    return;
  if (save_valid[active])
    copy(lk_bank, saved[active]);
  else
    empty(lk_bank);
  dirty = 1;
  flush();
}
void lks_part_clear(U bank, U part) {
  if (!lks_select(bank, part))
    return;
  empty(lk_bank);
  dirty = 1;
  flush();
}
void lks_scope_stage(U kit, U bank, U part) {
  init();
  if (kit >= KITS || bank >= 16 || part >= 4)
    return;
  flush();
  bindings[bank * 4 + part] = PARTS + kit;
  /* Staging another playing Part must not change the editor's active bank. */
}
void lks_scope_save(U kit, U bank, U part) {
  init();
  if (kit >= KITS || bank >= 16 || part >= 4)
    return;
  U slot = bank * 4 + part, key = PARTS + kit, previous = bindings[slot];
  if (active == previous) {
    copy(working[key], lk_bank);
    work_valid[key] = 1;
  } else if (work_valid[previous]) {
    copy(working[key], working[previous]);
    work_valid[key] = 1;
  } else {
    empty(working[key]);
    work_valid[key] = 1;
  }
  copy(saved[key], working[key]);
  save_valid[key] = 1;
  bindings[slot] = key;
  if (active == previous) {
    active = key;
    dirty = 0;
  }
}
void lks_scope_clone(U from, U to) {
  init();
  if (from >= KITS || to >= KITS || from == to)
    return;
  flush();
  from += PARTS;
  to += PARTS;
  if (work_valid[from]) {
    copy(working[to], working[from]);
    work_valid[to] = 1;
  } else
    work_valid[to] = 0;
  if (save_valid[from]) {
    copy(saved[to], saved[from]);
    save_valid[to] = 1;
  } else
    save_valid[to] = 0;
  if (active == to) {
    if (work_valid[to])
      copy(lk_bank, working[to]);
    else
      empty(lk_bank);
  }
}
void lks_scope_reload(U kit, U bank, U part) {
  lks_scope_stage(kit, bank, part);
  lks_part_reload(bank, part);
}
/* Sparse, endian-stable sidecar payload. Import validates the entire file
 * before touching live state. STORE owns the disk calls and refusal dialog. */
static U read32(const C *p) {
  return (U)p[0] << 24 | (U)p[1] << 16 | (U)p[2] << 8 | p[3];
}
static void write32(C *p, U v) {
  p[0] = v >> 24;
  p[1] = v >> 16;
  p[2] = v >> 8;
  p[3] = v;
}
static U crc(const C *p, U n) {
  U c = ~0u;
  for (U i = 0; i < n; i++) {
    c ^= p[i];
    for (U j = 0; j < 8; j++)
      c = c & 1 ? (c >> 1) ^ 0xedb88320u : c >> 1;
  }
  return ~c;
}
U lks_encode(C *out, U cap) {
  init();
  flush();
  U size = 16 + PARTS * 4;
  for (U k = 0; k < SCOPES; k++)
    if (work_valid[k] || save_valid[k])
      size += 8 + BYTES * (!!work_valid[k] + !!save_valid[k]);
  if (!out || cap < size)
    return size;
  write32(out, 0x4c4b5331);
  write32(out + 4, 1);
  write32(out + 8, size);
  U at = 16;
  for (U k = 0; k < PARTS; k++, at += 4)
    write32(out + at, bindings[k]);
  for (U k = 0; k < SCOPES; k++)
    if (work_valid[k] || save_valid[k]) {
      write32(out + at, k);
      write32(out + at + 4, !!work_valid[k] | (!!save_valid[k] << 1));
      at += 8;
      if (work_valid[k]) {
        copy(out + at, working[k]);
        at += BYTES;
      }
      if (save_valid[k]) {
        copy(out + at, saved[k]);
        at += BYTES;
      }
    }
  write32(out + 12, crc(out + 16, size - 16));
  return size;
}
U lks_decode(const C *in, U size) {
  if (!in || size < 16 + PARTS * 4 || read32(in) != 0x4c4b5331 ||
      read32(in + 4) != 1 || read32(in + 8) != size ||
      read32(in + 12) != crc(in + 16, size - 16))
    return 0;
  for (U k = 0; k < PARTS; k++)
    if (read32(in + 16 + 4 * k) >= SCOPES)
      return 0;
  U at = 16 + PARTS * 4, last = 0, records = 0;
  while (at < size) {
    if (size - at < 8)
      return 0;
    U key = read32(in + at), flags = read32(in + at + 4);
    if (key >= SCOPES || !flags || flags > 3 || (records && key <= last))
      return 0;
    U n = 8 + BYTES * ((flags & 1) + !!(flags & 2));
    if (n > size - at)
      return 0;
    last = key;
    records++;
    at += n;
  }
  lks_reset();
  for (U k = 0; k < PARTS; k++)
    bindings[k] = read32(in + 16 + 4 * k);
  at = 16 + PARTS * 4;
  while (at < size) {
    U key = read32(in + at), flags = read32(in + at + 4);
    at += 8;
    if (flags & 1) {
      copy(working[key], in + at);
      work_valid[key] = 1;
      at += BYTES;
    }
    if (flags & 2) {
      copy(saved[key], in + at);
      save_valid[key] = 1;
      at += BYTES;
    }
  }
  return 1;
}
/* KITS' list clipboard is a snapshot, not a reference to the source Kit. */
static C kit_clip[BYTES], undo_work[BYTES], undo_saved[BYTES];
static U kit_clip_valid __attribute__((section(".data"))) = 0;
static U undo_key = SCOPES, undo_work_valid, undo_saved_valid;
static void refresh_active(U key) {
  if (active == key) {
    if (work_valid[key])
      copy(lk_bank, working[key]);
    else
      empty(lk_bank);
    dirty = 0;
  }
}
void lks_scope_clip(U kit) {
  if (kit >= KITS)
    return;
  init();
  flush();
  U key = PARTS + kit;
  if (active == key && work_valid[key])
    copy(kit_clip, working[key]);
  else if (save_valid[key])
    copy(kit_clip, saved[key]);
  else
    empty(kit_clip);
  kit_clip_valid = 1;
  undo_key = SCOPES;
}
void lks_scope_edit(U kit, U operation) {
  if (kit >= KITS || (operation != 1 && operation != 2) ||
      (operation == 1 && !kit_clip_valid))
    return;
  init();
  flush();
  U key = PARTS + kit;
  undo_key = key;
  undo_work_valid = work_valid[key];
  undo_saved_valid = save_valid[key];
  if (undo_work_valid)
    copy(undo_work, working[key]);
  if (undo_saved_valid)
    copy(undo_saved, saved[key]);
  if (operation == 1) {
    copy(working[key], kit_clip);
    copy(saved[key], kit_clip);
    work_valid[key] = save_valid[key] = 1;
  } else {
    work_valid[key] = save_valid[key] = 0;
  }
  refresh_active(key);
}
void lks_scope_undo(U kit) {
  if (kit >= KITS || PARTS + kit != undo_key)
    return;
  flush();
  U key = PARTS + kit;
  C temp;
  for (U i = 0; i < BYTES; i++) {
    temp = working[key][i];
    working[key][i] = undo_work[i];
    undo_work[i] = temp;
    temp = saved[key][i];
    saved[key][i] = undo_saved[i];
    undo_saved[i] = temp;
  }
  U old = work_valid[key];
  work_valid[key] = undo_work_valid;
  undo_work_valid = old;
  old = save_valid[key];
  save_valid[key] = undo_saved_valid;
  undo_saved_valid = old;
  refresh_active(key);
}
