/* STORE-side streaming I/O. Native file objects are private to LOCKS.
 * This translation unit includes the independently tested scope engine. */
#include "persistence.c"
#ifdef LOCKS_HOST
#include <stdio.h>
static FILE *file;
static char project[256] = ".";
static int open_file(const char *p, const char *m) {
  file = fopen(p, m);
  return file ? 0 : -1;
}
static U rd(C *p, U n) { return fread(p, 1, n, file) == n; }
static U wr(const C *p, U n) { return fwrite(p, 1, n, file) == n; }
static void close_file(void) { fclose(file); }
static const char *directory(void) { return project; }
#else
static C file[4120];
static int open_file(const char *p, const char *m) {
  return ((int (*)(void *, const char *, const char *, void *, U))0x40016864u)(
      file, p, m, file + 24, 4096);
}
static U rd(C *p, U n) {
  return ((U (*)(void *, void *, U))0x40016564u)(file, p, n) == 1;
}
static U wr(const C *p, U n) {
  return ((U (*)(void *, const void *, U))0x400166b8u)(file, p, n) == 1;
}
static void close_file(void) { ((void (*)(void *))0x4001677cu)(file); }
static const char *directory(void) {
  return ((const char *(*)(U, U))0x40025230u)(0, 0);
}
#endif
static C chunk[4096], header[16], bound[PARTS * 4];
static char pathname[512];
static U protected_file __attribute__((section(".data"))) = 0;
static U backup_pending __attribute__((section(".data"))) = 0;
static U crc_more(U previous, const C *p, U n) {
  U c = ~previous;
  for (U i = 0; i < n; i++) {
    c ^= p[i];
    for (U j = 0; j < 8; j++)
      c = c & 1 ? (c >> 1) ^ 0xedb88320u : c >> 1;
  }
  return ~c;
}
static U path(const char *suffix) {
  const char *d = directory();
  U at = 0;
  if (!d)
    return 0;
  while (*d && at < 480)
    pathname[at++] = *d++;
  if (*d)
    return 0;
  pathname[at++] = '/';
  while (*suffix && at < 511)
    pathname[at++] = *suffix++;
  pathname[at] = 0;
  return !*suffix;
}
static U body(U write, U apply, U size) {
  U at = 16, sum = 0, records = 0, last = 0;
  if (write) {
    for (U k = 0; k < PARTS; k++)
      write32(bound + 4 * k, bindings[k]);
    if (!wr(bound, sizeof bound))
      return ~0u;
  } else if (!rd(bound, sizeof bound))
    return ~0u;
  for (U k = 0; k < PARTS; k++)
    if (read32(bound + 4 * k) >= SCOPES)
      return ~0u;
  sum = crc_more(sum, bound, sizeof bound);
  at += sizeof bound;
  if (apply) {
    lks_reset();
    for (U k = 0; k < PARTS; k++)
      bindings[k] = read32(bound + 4 * k);
  }
  for (U k = 0; write ? k < SCOPES : at < size; k++) {
    C meta[8];
    U key = k, flags;
    if (write) {
      flags = !!work_valid[k] | (!!save_valid[k] << 1);
      if (!flags)
        continue;
      write32(meta, k);
      write32(meta + 4, flags);
      if (!wr(meta, 8))
        return ~0u;
    } else {
      if (size - at < 8 || !rd(meta, 8))
        return ~0u;
      key = read32(meta);
      flags = read32(meta + 4);
      if (key >= SCOPES || !flags || flags > 3 || (records && key <= last))
        return ~0u;
    }
    records++;
    last = key;
    at += 8;
    sum = crc_more(sum, meta, 8);
    for (U bit = 1; bit <= 2; bit <<= 1)
      if (flags & bit) {
        if (size - at < BYTES)
          return ~0u;
        const C *src = bit == 1 ? working[key] : saved[key];
        if (write) {
          if (!wr(src, BYTES))
            return ~0u;
          sum = crc_more(sum, src, BYTES);
        } else {
          if (!rd(chunk, BYTES))
            return ~0u;
          sum = crc_more(sum, chunk, BYTES);
          if (apply) {
            copy(bit == 1 ? working[key] : saved[key], chunk);
            if (bit == 1)
              work_valid[key] = 1;
            else
              save_valid[key] = 1;
          }
        }
        at += BYTES;
      }
  }
  return at == size ? sum : ~0u;
}
/* Recovery answers run in the UI task. File copies wait for STORE save. */
static U copy_file(const char *source, const char *destination) {
#ifdef LOCKS_HOST
  FILE *in = fopen(source, "rb");
  if (!in)
    return 0;
  FILE *out = fopen(destination, "wb");
  if (!out) {
    fclose(in);
    return 0;
  }
  U n, ok = 1;
  while ((n = fread(chunk, 1, sizeof chunk, in)))
    if (fwrite(chunk, 1, n, out) != n) {
      ok = 0;
      break;
    }
  if (ferror(in))
    ok = 0;
  if (fclose(out))
    ok = 0;
  fclose(in);
  return ok;
#else
  return ((int (*)(const char *, const char *, U))0x40016388u)(destination,
                                                               source, 0) >= 0;
#endif
}
static U recovery_backup(void) {
  char source[512];
  U i;
  if (!path("locks.work"))
    return 0;
  for (i = 0; pathname[i] && i < 511; i++)
    source[i] = pathname[i];
  source[i] = 0;
  return path("locks.bak") && copy_file(source, pathname);
}
U lks_file_save(void) {
  if (protected_file)
    return 0;
  if (backup_pending) {
    if (!recovery_backup())
      return 0;
    backup_pending = 0;
  }
  if (!path("locks.work"))
    return 0;
  U n = lks_encode((C *)0, 0);
  /* Compute the same body CRC without allocating a second full library. */
  U sum = 0;
  for (U k = 0; k < PARTS; k++)
    write32(bound + 4 * k, bindings[k]);
  sum = crc_more(sum, bound, sizeof bound);
  for (U k = 0; k < SCOPES; k++) {
    U flags = !!work_valid[k] | (!!save_valid[k] << 1);
    if (!flags)
      continue;
    C meta[8];
    write32(meta, k);
    write32(meta + 4, flags);
    sum = crc_more(sum, meta, 8);
    if (flags & 1)
      sum = crc_more(sum, working[k], BYTES);
    if (flags & 2)
      sum = crc_more(sum, saved[k], BYTES);
  }
  write32(header, 0x4c4b5331);
  write32(header + 4, 1);
  write32(header + 8, n);
  write32(header + 12, sum);
  if (open_file(pathname, "w") < 0)
    return 0;
  U ok = wr(header, 16) && body(1, 0, n) == sum;
  close_file();
  return ok;
}
U lks_file_load(void) {
  backup_pending = 0;
  if (!path("locks.work"))
    return 0;
  if (open_file(pathname, "r") < 0) {
    lks_reset();
    protected_file = 0;
    return 1;
  }
  U ok = rd(header, 16), n = read32(header + 8), sum = read32(header + 12);
  ok = ok && read32(header) == 0x4c4b5331 && read32(header + 4) == 1 &&
       n >= 272 && n <= 16 + PARTS * 4 + SCOPES * (8 + 2 * BYTES);
  if (ok)
    ok = body(0, 0, n) == sum;
  close_file();
  if (!ok) {
    protected_file = 1;
    return 0;
  }
  if (open_file(pathname, "r") < 0)
    return 0;
  ok = rd(header, 16) && body(0, 1, n) == sum;
  close_file();
  protected_file = !ok;
  return ok;
}

void lks_file_new(void) {
  protected_file = backup_pending = 0;
  lks_reset();
}
void lks_file_answer(U answer) {
  if (answer == 1 || answer == 2) {
    backup_pending = answer == 2;
    protected_file = 0;
    lks_reset();
  }
}
U lks_file_snapshot(U restore) {
  char source[512], destination[512];
  U i;
  if (protected_file || !path(restore ? "locks.strd" : "locks.work"))
    return 0;
  for (i = 0; pathname[i] && i < 511; i++)
    source[i] = pathname[i];
  source[i] = 0;
  if (!path(restore ? "locks.work" : "locks.strd"))
    return 0;
  for (i = 0; pathname[i] && i < 511; i++)
    destination[i] = pathname[i];
  destination[i] = 0;
  return copy_file(source, destination);
}
