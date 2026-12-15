"""vectors for ssawhost: per frame int32 track, int32 words[84], int32 expected[16]"""
import random, struct, sys
import ssaw_int as S, gen_ssaw as G
random.seed(303)
V = [S.Voice() for _ in range(4)]
out = open(sys.argv[1], 'wb'); nfr = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
cur = [None] * 4; n = 0
while n < nfr:
    t = random.randrange(4)
    if cur[t] is None or random.random() < 0.03:                # new knobs
        cur[t] = dict(tune=random.randrange(128), detn=random.randrange(128), mix=random.randrange(128),
                      chrd=random.choice([0, 0, 3, 4, random.randrange(128)]), hpf=random.choice([64, 64, random.randrange(128)]),
                      fine=random.choice([0, random.randrange(256)]), lp=random.choice([0, 0, 1]))
        new = 1 if random.random() < 0.3 else 0
    else: new = 0
    if random.random() < 0.3: cur[t]['fine'] = random.randrange(256)          # an LFO on TUNE
    if random.random() < 0.01: cur[t]['lp'] ^= 1                              # FTYP turned while it sounds
    if random.random() < 0.002: cur[t].update(tune=random.choice([0, 127]), chrd=random.choice([12, 14, 15]), detn=127, mix=127)   # corners
    w = S.record(new=new, **cur[t])
    exp = V[t].frame(w)
    out.write(struct.pack('<i84i16i', t, *w, *[S.s24(v) for v in exp])); n += 1
print('frames', n)
