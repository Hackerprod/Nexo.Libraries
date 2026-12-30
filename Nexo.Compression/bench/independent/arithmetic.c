// Pruebas de D sobre las funciones del consumidor emitido, sin editar su cuerpo.
#define main generated_entry
#include "stream.c"
#undef main
#include "arithmetic.h"
#include <assert.h>
#include <stdint.h>
#include <zlib.h>

#if !defined(NX_AUDIT) || defined(NDEBUG)
#error Faltan las comprobaciones
#endif

static uint32_t state=UINT32_C(0xd00daa55);
static uint32_t draw(void) {
    state=1664525u*state+1013904223u;
    return state;
}
static unsigned char data[4097], sample[23], model[23];

static void expect(nx_t_Error e,int tag,int64_t byte) {
    assert(e.f0.tag==tag && e.f1==byte && !e.f2 && !e.f3 && !e.f4.tag);
}
static void check_size(int format, int64_t n) {
    nx_t_Format f={.tag=format};
    __auto_type r = Bound(&f,n);
    if (n<0) {
        assert(r.tag==1);
        expect(r.u.v1.f0,0,0);
        return;
    }
    __int128 full = n;
    full += 6 * (n==0?1:((__int128)n+32767)/32768);
    full += (int[]){0,6,18}[format];
    if (full>INT64_MAX) {
        assert(r.tag==1);
        expect(r.u.v1.f0,3,0);
    } else {
        assert(!r.tag && r.u.v0.f0==full);
    }
}
static void access_bytes(int order,int width,uint32_t word,int64_t at,int64_t bad) {
    nx_part b={sample,sizeof sample};
    memset(sample,0xab,sizeof sample);
    memset(model,0xab,sizeof model);
    if (width==2) word &= 65535u;
    for (int j=0;j<width;++j)
        model[at+j] = (unsigned char)(word >> (8*(order?width-j-1:j)));
#define CASE(write,read,type) do { \
    __auto_type w=write(b,at,(type)word); \
    assert(!w.tag && !memcmp(sample,model,sizeof model)); \
    __auto_type r=read(b,at); \
    assert(!r.tag && r.u.v0.f0==word); \
    __auto_type x=write(b,bad,(type)~word); \
    assert(x.tag==1 && !memcmp(sample,model,sizeof model)); \
    expect(x.u.v1.f0,2,bad); \
    __auto_type y=read(b,bad); \
    assert(y.tag==1 && !memcmp(sample,model,sizeof model)); \
    expect(y.u.v1.f0,2,bad); \
} while (0)
    if (order && width==2) CASE(WriteBigU16, ReadBigU16, uint16_t);
    else if (order) CASE(WriteBigU32, ReadBigU32, uint32_t);
    else if (width==2) CASE(WriteLittleU16, ReadLittleU16, uint16_t);
    else CASE(WriteLittleU32, ReadLittleU32, uint32_t);
#undef CASE
}

int main(void) {
    NX_START();
    nx_u64 before=nx_allocs;
    uint32_t proof=0;
    assert(!strcmp(zlibVersion(),"1.4"));
    for (int i=0;i<4097;++i) data[i]=draw()>>24;
    int64_t upper[]={INT64_C(9221683496175544441),INT64_C(9221683496175544435),INT64_C(9221683496175544423)};
    unsigned char digits[]="123456789";
    nx_part vector={digits,9};
    assert(CheckCrc(vector,0)==UINT32_C(0xcbf43926));
    assert(CheckAdler(vector,1)==UINT32_C(0x091e01de));
    for (int f=0;f<3;++f) {
        int64_t lo=0,hi=INT64_MAX;
        while (hi-lo>1) {
            int64_t mid=lo+(hi-lo)/2;
            __int128 bound=(__int128)mid+6*(1+(mid-1)/32768)+(int[]){0,6,18}[f];
            if (bound>INT64_MAX) hi=mid; else lo=mid;
        }
        assert(lo==upper[f] && hi==upper[f]+1);
    }
    assert(nx_allocs==before);
    for (int i=0;i<10000;++i) {
        uint32_t x=i==0?0:i==1?UINT32_MAX:draw();
        int n=i<8?(int[]){0,1,2,3,4,4095,4096,4097}[i]:draw()%4098;
        int at=draw()%(n+1);
        nx_part a={data,at}, b={data+at,n-at};
        uint32_t crc=CheckCrc(b,CheckCrc(a,x)), adler=CheckAdler(b,CheckAdler(a,x));
        uint32_t first=crc32(x,data,n);
        uint32_t other=n?adler32(x,data,n):x;
        // El cálculo con enteros anchos cubre también semillas fuera del rango reducido.
        uint64_t low=x&65535, high=x>>16;
        for (int j=0;j<n;++j) { low+=data[j]; high+=low; }
        uint32_t exact=n?(uint32_t)((high%65521)<<16)|(uint32_t)(low%65521):x;
        assert(crc==first && adler==exact);
        if ((x&65535)<65521 && (x>>16)<65521) assert(adler==other);
        uint64_t top=draw()&INT32_MAX;
        int64_t value=(int64_t)((top<<32) | draw());
        int64_t amount=i<6?(int64_t[]){0,1,4294967295,4294967296,4294967297,INT64_MAX}[i]:value;
        uint32_t advanced=AdvanceSize(x,amount);
        assert(advanced==(uint32_t)((uint64_t)x+(uint64_t)amount));
        for (int w=2;w<=4;w+=2) {
            int64_t bad=(int64_t[]){INT64_MIN,-1,(int64_t)sizeof sample+1-w,sizeof sample,INT64_MAX}[i%5];
            int place=1+draw()%(sizeof sample-w-1);
            for (int order=0;order<2;++order) access_bytes(order,w,x,place,bad);
        }
        for (int f=0;f<3;++f) {
            int64_t t=i<12?(int64_t[]){INT64_MIN,-1,0,1,32767,32768,32769,
                upper[f]-1,upper[f],upper[f]+1,INT64_MAX,4294967296}[i]:value;
            check_size(f,t);
        }
        uint32_t words[]={crc,adler,advanced,x};
        proof=crc32(proof,(const Bytef*)words,sizeof words);
        assert(nx_allocs==before);
    }
    printf("10000 80000 80000 20000 10000 30000 0 %08x\n",proof);
    NX_END();
    return 0;
}
