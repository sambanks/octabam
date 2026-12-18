/* Original LOCKS live-base restoration, independent of retired engines. */
void lk_restore_live_base(unsigned t) {
  if (t >= 8)
    return;
  unsigned char *b = *(unsigned char *volatile *)0x46c82456u;
  if (!b)
    return;
  b += (*(volatile unsigned char *)0x100b14cfu & 3) * 6322u;
  unsigned type = b[0x8eda2u + t];
  if (type > 4)
    return;
  volatile unsigned char *live =
      (volatile unsigned char *)(0x80000810u + 72 * t);
  volatile unsigned short *words =
      (volatile unsigned short *)(0x80000a50u + 64 * t);
  for (unsigned k = 0; k < 30; k++) {
    unsigned v = k < 6 ? b[0x8edaau + 30 * t + 6 * type + k]
                       : b[0x8ee9au + 24 * t + k - 6];
    live[k] = v;
    words[k] = v << 8;
  }
  ((void (*)(unsigned))0x4009da20u)(t);
}

/* Read knob/Part values without touching the sounding voice or its lock mask.
 * CUE alone may prepare an edit, but must not rewrite background playback. */
void lk_read_live_base(unsigned t, unsigned char *out) {
  if (t >= 8)
    return;
  unsigned char *b = *(unsigned char *volatile *)0x46c82456u;
  if (!b)
    return;
  b += (*(volatile unsigned char *)0x100b14cfu & 3) * 6322u;
  unsigned type = b[0x8eda2u + t];
  if (type > 4)
    return;
  for (unsigned k = 0; k < 30; k++)
    out[k] = k < 6 ? b[0x8edaau + 30 * t + 6 * type + k]
                   : b[0x8ee9au + 24 * t + k - 6];
}
