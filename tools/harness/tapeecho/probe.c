/* Offline history experiment. Link to the unchanged Tape Echo native oracle.
 * The oracle reads a dense stereo image. The test expands a quantized mono
 * history into that image. No device hooks, code generation, or firmware.
 * Mode 0 = original, 1 = full-rate packed, 2 = packed with a slow archive,
 * 3 = uniform half-rate storage (comparison only, not Dub Johnson itself).
 */
#include "cpu.h"
#include <assert.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

enum { NEAR=10800, FAR=20800, AGE=10464, FADE=10560, END=10752, D=6 };
_Static_assert((NEAR+FAR)/2 <= 15870, "FX2 allocation");
_Static_assert(AGE % D == 0 && AGE+32 < NEAR && AGE+48 < FADE, "analysis overlap");
_Static_assert(END+16 < NEAR && AGE + FAR*D - 48 > 132300+200, "history reach");

/* 1 sign, 4 exponent and 7 mantissa bits. Subnormals are linear. */
static uint32_t pack(int32_t x) {
    uint32_t v = x < 0 ? (uint32_t)(-(int64_t)x) : (uint32_t)x;
    unsigned shift = v < 131072 ? 9 : 24 - __builtin_clz(v);
    uint32_t m = (uint32_t)(((uint64_t)v + (1u<<(shift-1)))>>shift);
    uint32_t code = (shift-9)*128 + m;
    return (x < 0 ? 2048u : 0u) | (code > 2047 ? 2047 : code);
}
static int32_t expand(unsigned code) {
    unsigned e=(code>>7)&15;
    int32_t v = ((code&127) + (e ? 128:0)) << (e ? e+8:9);
    return code&2048 ? -v : v;
}
static void put(uint32_t *r, unsigned i, int32_t v) {
    unsigned s=(i&1)*12;
    r[i/2] = (r[i/2] & ~(4095u<<s)) | (pack(v)<<s);
}
static int32_t at(const uint32_t *r, int64_t i, int n) {
    if (i<0) return 0;
    unsigned k=i%n;
    return expand((r[k/2]>>((k&1)*12))&4095);
}
static int32_t clip(double v) {
    return v>=2147483647 ? 2147483647 : v<=-2147483648. ? INT32_MIN : (int32_t)llround(v);
}
static void store(int32_t *shadow,int i,int32_t value){
    int q=2*(i%TE_RING);
    shadow[q]=shadow[q+1]=value;
}
void render(int32_t *audio,const TapeParams *params,int blocks,int mode,
            const double *fir,const double *interp) {
    int32_t *shadow=calloc(TE_RING*2,sizeof(int32_t));
    uint32_t tape[(NEAR+FAR)/2]={0};
    uint32_t *old=tape+NEAR/2;
    TapeState state={0};
    int32_t record[32];
    assert(shadow && mode>=0 && mode<=3);
    const int stride=mode==3 ? 2:D;
    const int lag=mode==3 ? 32:AGE;
    for(int b=0;b<blocks;b++) {
        int now=b*16;
        te_process(&state,params+b,shadow,now%TE_RING,audio+2*now,record);
        for(int i=now;i<now+16;i++) {
            int32_t v=record[2*(i-now)];
            assert(v==record[2*(i-now)+1]);
            if (mode==0) { store(shadow,i,v); continue; }
            put(tape,i%NEAR,v);
            store(shadow,i,at(tape,i,NEAR));
            if(mode==1) continue;
            int center=i-lag;
            if(center>=0 && center%stride==0) {
                double acc=0;
                for(int j=-32;j<=32;j++) acc+=fir[32+j]*at(tape,center+j,NEAR);
                put(old,(center/stride)%FAR,clip(acc));
            }
        }
        if(mode<2) continue;
        /* One near-to-far transition for every input sample. Reconstruct the
         * archived samples for the host, with their original timestamps.
         * The archive sees only history older than a block. For the half-rate
         * comparison all taps are at least 551 samples behind the input.
         */
        int start=mode==3 ? 96:FADE;
        int finish=mode==3 ? 112:END;
        for(int age=start;age<=finish && now+16>=age;age+=16) {
            for(int j=0;j<16;j++) {
                int i=now+16-age+j;
                double acc=0;
                for(int k=-5;k<=6;k++)
                    acc+=interp[12*(i%stride)+k+5]*at(old,i/stride+k,FAR);
                double f=(age-start)/(double)(finish-start);
                int32_t raw=at(tape,i,NEAR);
                store(shadow,i,clip(raw+(acc-raw)*f));
            }
        }
    }
    free(shadow);
}