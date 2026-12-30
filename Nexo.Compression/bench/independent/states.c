// Auditor de D. Se incluye sin editar el C emitido para una sola familia.
// names.h enlaza los números de símbolo del compilador con la API de Nexo.
#define main generated_entry
#include "worker.c"
#undef main
#include "names.h"
#include <assert.h>
#include <inttypes.h>
#include <zlib.h>

#if !defined(NX_AUDIT) || defined(NDEBUG)
#error Se necesita NX_AUDIT y las aserciones activas
#endif
enum { LONG_SIZE = (4 << 20) + 101, HEADROOM = (5 << 20), BORDER = 37 };
enum { ARGUMENT, STATE, RANGE, OVERFLOW, INPUT, OUTPUT, BLOCK, MEMBER, HEADER,
       TRUNCATED, TRAILING, INVALID_HEADER, DICTIONARY, RESERVED, LENGTH, TREE,
       REPEAT, MISSING, CODE, DISTANCE, FHCRC, ADLER, CRC, ISIZE, OK };
static unsigned char original[HEADROOM], compressed[HEADROOM], decoded[HEADROOM];
static unsigned char output[HEADROOM], buf[65536 + 2*BORDER];
static FILE *table;
static FILE *py_stream;
static uint32_t seed;
static size_t trial_id, successes, calls, acquired, invalid, empty_attempts, closed, draining;
static int limits_only;
static uint32_t next32(void) {
    seed = 1664525u * seed + 1013904223u;
    return seed;
}
static void data_random(unsigned char *dst, size_t n, uint32_t state) {
    for (size_t j=0; j<n; ++j) {
        state = 1664525u * state + 1013904223u;
        dst[j] = state >> 24;
    }
}
static size_t original_data(int category, int large) {
    if (!large) {
        switch (category) {
        case 0: return 0;
        case 1: original[0] = 'A'; return 1;
        case 2:
            for (size_t i=0; i<258; ++i) original[i] = "AB"[i%2];
            return 258;
        case 3:
            data_random(original,32768,0xd1951207u);
            for (size_t i=32768; i<98321; ++i) original[i] = original[i%32768];
            return 98321;
        case 4: memset(original, 'a',65537); return 65537;
        default:
            assert(category == 5);
            for (size_t i=0; i<264; ++i) original[i] = "abcqabcx"[i%8];
            for (size_t i=0; i<2827; ++i) original[264+i] = "abracadabra"[i%11];
            return 3091;
        }
    }
    switch (category) {
    case 0: data_random(original,LONG_SIZE,1); break;
    case 1: memset(original,0,LONG_SIZE); break;
    case 2:
        for (size_t j=0; j<LONG_SIZE; ++j) {
            unsigned int i = j/7;
            original[j] = j%7<3 ? (unsigned char)"ABC"[j%7] : (i >> (8*(j%7-3))) & 255;
        }
        break;
    default:
        assert(category==3);
        data_random(original,LONG_SIZE,0xd00daa55u);
        for (size_t j=32768; j<LONG_SIZE; ++j)
            if (j&32768) original[j] = original[j-32768];
    }
    return LONG_SIZE;
}
static const int window_bits[] = {-15,15,31};
static size_t pack(size_t length, int format, int profile, int large) {
    if (py_stream) {
        uint32_t words[5];
        assert(!large && fread(words,sizeof words,1,py_stream)==1);
        assert(words[0]==length && words[1]==format && words[2]==profile);
        assert(words[3]==crc32(0,original,length) && words[4]>0 && words[4]<HEADROOM-2);
        assert(fread(compressed,1,words[4],py_stream)==words[4]);
        return words[4];
    }
    z_stream z = {0};
    int level = (int[]){0,1,6}[profile];
    int strategy = large && profile==1 ? Z_FIXED : Z_DEFAULT_STRATEGY;
    assert(deflateInit2(&z, level, Z_DEFLATED, window_bits[format], 8, strategy)==Z_OK);
    z.next_in = original;
    z.avail_in = length;
    z.next_out = compressed;
    z.avail_out = HEADROOM;
    assert(deflate(&z,Z_FINISH)==Z_STREAM_END && !z.avail_in && z.avail_out>2);
    size_t size = z.total_out;
    assert(deflateEnd(&z)==Z_OK);
    return size;
}
static void unpack(size_t n, size_t want, int format) {
    z_stream z = {0};
    assert(inflateInit2(&z,window_bits[format])==Z_OK);
    z.next_in = output;
    z.avail_in = n;
    z.next_out = decoded;
    z.avail_out = HEADROOM;
    assert(inflate(&z,Z_FINISH)==Z_STREAM_END);
    assert(!z.avail_in && z.total_in==n && z.total_out==want);
    assert(!memcmp(decoded,original,want));
    assert(inflateEnd(&z)==Z_OK);
}

typedef struct { const void *address; size_t bytes; } Span;
typedef struct {
    nx_t_Decoder d;
    nx_t_Encoder e;
    Span where[5];
    nx_u64 mark;
    int direction, option;
} Check;
static void pinned(Check *s, int i, const void *address, nx_i64 count, nx_i64 capacity,
                   size_t width, size_t expected, int fill) {
    const size_t bytes = expected*width;
    assert(count>=0 && (size_t)count==expected && capacity==count);
    assert((address==NULL)==(expected==0));
    if (fill>=0) {
        s->where[i] = (Span){address, bytes};
        if (bytes) {
            const unsigned char *a = address;
            assert(a[0]==fill && !memcmp(a,a+1,bytes-1));
        }
    }
    assert(s->where[i].address==address && s->where[i].bytes==bytes);
}
static void unchanged(Check *s, int fresh) {
    assert(nx_allocs==s->mark);
    int i = 0;
#define WATCH(expr,w,want,value) do { \
    __auto_type array = (expr); \
    assert(sizeof *array.p==(w)); \
    pinned(s,i++,array.p,array.n,array.c,sizeof *array.p,(want),fresh?(value):-1); \
} while (0)
    if (!s->direction) {
        const nx_t_Raw *r = &s->d.f0.f0;
        WATCH(r->f6,1,32768,0);
        WATCH(r->f8.f0.f0,8,1084,0);
        WATCH(r->f8.f1.f0,8,128,0);
        WATCH(r->f8.f2.f0,8,166,0);
        WATCH(r->f8.f3,1,318,0);
        if (fresh) assert(!s->d.f1 && !s->d.f2 && r->f5==32768 && s->d.f0.f11==1);
    } else {
        const nx_t_Block *b = &s->e.f0.f8;
        WATCH(b->f0,1,s->option?32768:65536,0);
        WATCH(b->f3,4,s->option?0:32768,0);
        WATCH(b->f5,8,s->option?0:65536,255);
        WATCH(s->e.f0.f9.f0,1,32774,0);
        if (fresh) assert(!s->e.f1 && !s->e.f2 && s->e.f0.f7==(s->e.f0.f0.tag==1) &&
                          b->f1==(s->option?0:32768) && !b->f2 && !b->f4);
    }
#undef WATCH
    if (!fresh) return;
    size_t sum = 0;
    for (int j=0; j<i; ++j) {
        Span a = s->where[j];
        if (!a.bytes) continue;
        sum += a.bytes;
        for (int k=0; k<j; ++k) {
            Span b = s->where[k];
            uintptr_t x=(uintptr_t)a.address, y=(uintptr_t)b.address;
            assert(x+a.bytes<=y || y+b.bytes<=x);
        }
    }
    assert(sum==(s->direction?(s->option?65542:753670):44110));
}
static void invalid_result(int tag) {
    assert(tag==ARGUMENT);
    ++invalid;
}
static void require_simple(nx_t_Error e, int id) {
    assert(e.f0.tag==id && e.f1==0 && e.f2==0 && e.f3==0 && !e.f4.tag);
}
static void construct(Check *s, int format, int direction, int option,
                      nx_t_Limits limits, int bad) {
    nx_t_Format wrapper={.tag=format};
    nx_t_Mode mode={.tag=option};
    nx_t_Strategy strategy={.tag=option};
    s->direction=direction;
    s->option=option;
    nx_u64 before=nx_allocs;
    if (direction) {
        __auto_type enc=MakeEncoder(&wrapper,&strategy,&limits);
        assert(enc.tag==bad);
        if (!bad) s->e=enc.u.v0.f0;
        else {
#if CHECKED
            invalid_result(enc.u.v1.f0.tag);
#else
            require_simple(enc.u.v1.f0,ARGUMENT);
            invalid_result(enc.u.v1.f0.f0.tag);
#endif
        }
    } else {
        __auto_type dec=MakeDecoder(&wrapper,&mode,&limits);
        assert(dec.tag==bad);
        if (!bad) s->d=dec.u.v0.f0;
        else {
#if CHECKED
            invalid_result(dec.u.v1.f0.tag);
#else
            require_simple(dec.u.v1.f0,ARGUMENT);
            invalid_result(dec.u.v1.f0.f0.tag);
#endif
        }
    }
    nx_t_Limits initial=limits;
    *(volatile nx_t_Limits*)&limits=(nx_t_Limits){0};
    if (!bad) {
        const nx_t_Limits *copy=direction?&s->e.f0.f2:&s->d.f0.f3;
        assert(copy->f0==initial.f0 && copy->f1==initial.f1 && copy->f2==initial.f2);
        assert(copy->f3==initial.f3 && copy->f4==initial.f4);
        if (direction) assert(s->e.f0.f0.tag==format && s->e.f0.f1.tag==option);
        else assert(s->d.f0.f1.tag==format && s->d.f0.f2.tag==option);
    }
    s->mark=nx_allocs;
    size_t count=bad?0:!direction?5:option?2:4;
    assert(nx_allocs-before==count);
    acquired+=count;
    if (!bad) unchanged(s,1);
}
static void destroy(Check *s) {
    unchanged(s,0);
    if (s->direction) DropEncoder(&s->e); else DropDecoder(&s->d);
    assert(nx_allocs==s->mark);
}
static void limit_matrix(void) {
    for (int format=0; format<3; ++format) for (int direction=0; direction<2; ++direction)
        for (int option=0; option<2; ++option) for (int bad=0; bad<=1; ++bad)
            for (int mask=bad; mask<32; ++mask) {
                Check s={0};
                nx_t_Limits bounds={0};
                nx_i64 *fields[]={&bounds.f0,&bounds.f1,&bounds.f2,&bounds.f3,&bounds.f4};
                for (int i=0;i<5;++i) if (mask&(1<<i))
                    *fields[i]=bad?INT64_MIN:INT64_MAX;
                construct(&s,format,direction,option,bounds,bad);
                if (!bad) destroy(&s);
            }
    assert(acquired==32*3*(5+5+2+4) && invalid==372);
}
typedef struct {
    int kind;
    nx_i64 byte,bit,member;
    nx_t_Step step;
} Event;
static Event step_at(Check *s,int eof,unsigned char *src,size_t length,size_t cap,
                     int simple) {
    assert(cap<=65536 && (!eof || !length));
    unsigned char fill=(unsigned char)(53u*calls+trial_id+181u);
    memset(buf, fill, cap+2*BORDER);
    nx_part input={src,length}, dst={buf+BORDER,cap};
    __auto_type reply=s->direction ?
        (eof ? Encoder_Finish(&s->e,dst) : Encoder_Feed(&s->e,input,dst)) :
        (eof ? Decoder_Finish(&s->d,dst) : Decoder_Feed(&s->d,input,dst));
    ++calls;
    unchanged(s,0);
    for (int i=0;i<BORDER;++i) assert(buf[i]==fill && buf[BORDER+cap+i]==fill);
    Event a={.kind=OK};
    if (reply.tag) {
        nx_t_Error e=reply.u.v1.f0;
        a.kind=e.f0.tag;
        a.byte=e.f1;
        a.bit=e.f2;
        a.member=e.f3;
        assert(a.kind>=0 && a.kind<OK && a.byte>=0 && a.bit>=0 && a.bit<=7 &&
               a.member>=0 && !e.f4.tag);
        if (simple>=0) require_simple(e,simple);
    } else {
        nx_t_Step q=reply.u.v0.f0;
        assert(q.f0>=0 && (size_t)q.f0<=length && q.f1>=0 && (size_t)q.f1<=cap);
        assert(!eof || (q.f0==0 && q.f2.tag!=0));
        if (q.f2.tag==0) assert((size_t)q.f0==length);
        else if (q.f2.tag==1) assert((size_t)q.f1==cap);
        else assert(q.f2.tag==2);
        for (size_t i=q.f1; i<cap; ++i) assert(buf[BORDER+i]==fill);
        a.step=q;
    }
    if (simple>=0) {
        assert(a.kind==simple);
        for (size_t i=0; i<cap; ++i) assert(buf[BORDER+i]==fill);
    }
    // Huella del registro binario completo. No serializar punteros ni relleno de estructuras.
    int64_t values[]={trial_id,eof,length,cap,fill,a.kind,a.byte,a.bit,a.member,
                      a.step.f0,a.step.f1,a.step.f2.tag};
    assert(fwrite(values,sizeof values,1,stdout)==1);
    if (!limits_only) assert(fwrite(buf+BORDER,1,cap,stdout)==cap);
    return a;
}
static size_t ending(size_t at,size_t n,int large) {
    size_t widths[]={1,2,3,7,13,254,257,258,4096,32767,32768,32769};
    size_t width=large?8191:widths[next32()%12];
    return width>n-at?n:at+width;
}
static size_t available(unsigned int j,int large) {
    if (j<2) return 1;
    if (large) {
        if (j%257==256) return 65536;
        return (size_t[]){1,2,3,7,31,257,258,4096}[j%8];
    }
    if (j%331==330) return 4096;
    if (j%19==18) return (size_t[]){255,257,258}[j%3];
    return (size_t[]){1,2,3,7,13,31}[next32()%6];
}
static void end_test(Check *s, size_t n) {
    step_at(s,1,original,0,0,STATE);
    step_at(s,0,original,n,1,STATE);
    step_at(s,0,original,0,0,STATE);
    step_at(s,1,original,0,7,STATE);
    closed+=4;
    destroy(s);
}
static size_t drive(int category,int format,int direction,int option,int profile,
                    int test,size_t n,size_t supplied,size_t required,int large,
                    nx_t_Limits limits,int want) {
    Check s={0};
    size_t before=calls, base=acquired;
    unsigned char *src=direction?original:compressed;
    uint32_t crc=crc32(0,src,supplied);
    seed=0xd1951207u+(uint32_t)trial_id;
    construct(&s,format,direction,option,limits,0);
    step_at(&s,0,src,supplied,0,ARGUMENT);
    step_at(&s,1,src,0,0,ARGUMENT);
    empty_attempts+=2;
    size_t at=0,made=0,end=0;
    int eof=0,first=1;
    Event a={0};
    unsigned int j;
    for (j=0; ; ++j) {
        assert(j<2000000);
        size_t width=available(j,large);
        if (!j) assert(!end);
        a=step_at(&s,eof,src+at,end-at,width,-1);
        if (a.kind!=OK) break;
        nx_t_Step q=a.step;
        at+=q.f0;
        assert(made+q.f1<=sizeof output);
        if (q.f1) memcpy(output+made,buf+BORDER,q.f1);
        made+=q.f1;
        if (q.f2.tag==2) break;
        if (q.f2.tag==0) {
            assert(end==at && !eof);
            if (at==supplied) eof=1;
            else end=ending(at,supplied,large);
        } else if (eof && first) {
            step_at(&s,0,src,0,0,STATE);
            step_at(&s,0,src,0,13,STATE);
            step_at(&s,1,src,0,0,ARGUMENT);
            empty_attempts++;
            draining+=2;
            first=0;
        }
    }
    if (a.kind!=want)
        fprintf(stderr,"Prueba %zu, familia %d, entrada %zu, perfil %d, variante %d, esperado %d, observado %d\n",
                trial_id,direction,supplied,profile,test,want,a.kind);
    assert(a.kind==want && crc==crc32(0,src,supplied));
    if (want==OK) {
        ++successes;
        assert(at==required);
        if (direction) unpack(made,n,format);
        else assert(made==n && !memcmp(output,original,n));
    } else {
        if (a.kind==TRAILING) assert((size_t)a.byte==required && a.bit==0);
        if (a.kind==INPUT) assert(a.byte==limits.f0);
        if (a.kind==ISIZE || a.kind==ADLER) assert((size_t)a.byte==supplied && !a.bit);
    }
    end_test(&s,n);
    fprintf(table,"%zu\t%d\t%d\t%d\t%d\t%d\t%d\t%zu\t%zu\t%zu\t%u\t%d\t%"PRId64"\t%"PRId64"\t%"PRId64"\t%zu\t%zu\t%08x\t%08x\n",
            trial_id,category,format,direction,option,profile,test,n,supplied,acquired-base,
            j+1,a.kind,(int64_t)a.byte,(int64_t)a.bit,(int64_t)a.member,
            at,made,crc,(unsigned int)crc32(0,output,made));
    ++trial_id;
    assert(calls>before);
    return made;
}
static void cases(int large) {
    if (!large) limit_matrix();
    for (int category=0;category<(large?4:6);++category) {
        size_t n=original_data(category,large);
        for (int format=0;format<3;++format) {
            for (int profile=0;profile<3;++profile) {
                size_t count=pack(n,format,profile,large);
                for (int mode=large;mode<2;++mode) {
                    for (int test=0;test<(large?2:7);++test) {
                        nx_t_Limits bounds=DefaultLimits();
                        size_t supplied=count;
                        int want=OK;
                        unsigned char last=compressed[count-1], header=compressed[0];
                        if (large && test==1) {
                            bounds.f1=n-1;
                            want=OUTPUT;
                        } else if (test==1) {
                            compressed[supplied++]=0xad;
                            compressed[supplied++]=0x7a;
                            if (!mode) bounds.f0=count;
                            else want=TRAILING;
                        } else if (test==2) {
                            --supplied;
                            want=TRUNCATED;
                        } else if (test==3) {
                            bounds.f0=count-1;
                            want=INPUT;
                        } else if (test==4) {
                            bounds.f1=n?n-1:0;
                            want=n?OUTPUT:OK;
                        } else if (test==5) {
                            bounds.f2=0;
                            want=BLOCK;
                        } else if (test==6) {
                            if (profile==0) {
                                bounds.f0=count;
                                bounds.f1=n;
                                bounds.f3=1;
                                bounds.f4=10;
                            } else if (!format) {
                                compressed[0]=7;
                                want=RESERVED;
                            } else if (profile==1) {
                                compressed[0]=0;
                                want=INVALID_HEADER;
                            } else {
                                compressed[count-1]^=1;
                                want=format==1?ADLER:ISIZE;
                            }
                        }
                        drive(category,format,0,mode,profile,test,n,supplied,count,large,bounds,want);
                        compressed[count-1]=last;
                        compressed[0]=header;
                    }
                }
                if (large && profile==2) {
                    int want=(int[]){RESERVED,ADLER,ISIZE}[format];
                    if (!format) compressed[0]=7;
                    else if (format==1) compressed[count-1]^=1;
                    else memset(compressed+count-4,255,4);
                    drive(category,format,0,1,profile,2,n,count,count,large,DefaultLimits(),want);
                }
            }
            for (int option=0;option<2;++option) {
                size_t exact=0;
                for (int test=0;test<(large?2:4);++test) {
                    nx_t_Limits bounds=DefaultLimits();
                    int want=OK;
                    if (test==1) {
                        assert(exact>0);
                        bounds.f1=exact-1;
                        want=OUTPUT;
                    } else if (test==2) {
                        bounds.f2=0;
                        want=BLOCK;
                    } else if (test==3) {
                        bounds.f0=n?n-1:0;
                        want=n?INPUT:OK;
                    }
                    size_t made=drive(category,format,1,option,-1,test,n,n,n,large,bounds,want);
                    if (!test) exact=made;
                }
            }
        }
    }
    assert(trial_id==(large?132:900) && successes==(large?60:258));
    assert(closed==4*trial_id && empty_attempts>=2*trial_id && draining);
    if (!large) assert(acquired==5748);
}
// Ronda adicional a la de limits.n. Reproduce los tamaños de la antigua sonda D.
static size_t zero_gzip(int delta) {
    z_stream z={0};
    memset(original,0,65537);
    z.next_out=compressed;
    z.avail_out=HEADROOM;
    assert(deflateInit2(&z,1,Z_DEFLATED,31,8,Z_DEFAULT_STRATEGY)==Z_OK);
    for (int i=0;i<4096;++i) {
        z.next_in=original;
        z.avail_in=65536+(i==4095?delta:0);
        assert(deflate(&z,Z_NO_FLUSH)==Z_OK && !z.avail_in);
    }
    assert(deflate(&z,Z_FINISH)==Z_STREAM_END);
    size_t n=z.total_out;
    assert(delta || n==1171389);
    assert(deflateEnd(&z)==Z_OK);
    return n;
}
static size_t stored(int last, int delta) {
    uint16_t n=last?61439+delta:65535;
    compressed[0]=last;
    compressed[1]=n&255;
    compressed[2]=n>>8;
    compressed[3]=255-compressed[1];
    compressed[4]=255-compressed[2];
    memset(compressed+5,0,n);
    return n+5;
}
static void ceilings(void) {
    limits_only=1;
    for (int direction=0; direction<2; ++direction) for (int delta=-1;delta<=1;++delta) {
        Check s={0};
        nx_t_Limits c=DefaultLimits();
        assert(c.f0==67108864 && c.f1==268435456 && c.f2==65536 && c.f3==1024 && c.f4==131072);
        construct(&s,direction?2:0,0,1,c,0);
        int pieces=direction?1:1024;
        size_t length=direction?zero_gzip(delta):stored(0,0), at=0, used=0, made=0;
        size_t old=calls;
        Event e={0};
        int part=0;
        step_at(&s,0,compressed,length,0,ARGUMENT);
        ++empty_attempts;
        for (;;) {
            assert(calls-old<100000);
            int eof=part==pieces;
            e=step_at(&s,eof,compressed+at,length-at,4097,-1);
            if (e.kind!=OK) break;
            nx_t_Step q=e.step;
            at+=q.f0;
            used+=q.f0;
            made+=q.f1;
            for (int j=0;j<q.f1;++j) assert(!buf[BORDER+j]);
            if (q.f2.tag==2) {
                assert(eof);
                break;
            }
            if (!q.f2.tag) {
                assert(at==length);
                ++part;
                at=0;
                if (part==pieces) length=0;
                else if (part==1023) length=stored(1,delta);
            }
        }
        if (delta<=0) {
            assert(e.kind==OK);
            if (!direction) assert(used==67108864+delta && made==67103744+delta);
            else assert(made==268435456+delta);
            ++successes;
        } else if (!direction) assert(e.kind==INPUT && e.byte==67108864 && !e.bit && !e.member);
        else assert(e.kind==OUTPUT && e.byte==1171380 && e.bit==6 && e.member==1);
        end_test(&s,1);
        fprintf(table,"%zu\t%d\t%d\t%zu\t%zu\t%zu\t%d\t%"PRId64"\t%"PRId64"\t%"PRId64"\n",
                trial_id,direction,delta,calls-old,used,made,e.kind,(int64_t)e.byte,
                (int64_t)e.bit,(int64_t)e.member);
        ++trial_id;
    }
    assert(trial_id==6 && successes==4 && acquired==30);
}
int main(int argc,char **argv) {
    assert((argc==3 || argc==4) && sizeof(nx_t_Decoder)==504 && sizeof(nx_t_Encoder)==248);
    assert(!strcmp(zlibVersion(),"1.4") && !strcmp(ZLIB_VERSION,"1.4"));
    table=fopen(argv[2],"wx");
    assert(table);
    NX_START();
    if (argc==4) {
        assert(!strcmp(argv[1],"python"));
        py_stream=fopen(argv[3],"rb");
        assert(py_stream);
    }
    if (!strcmp(argv[1],"ceilings")) {
        fprintf(table,"id\tgzip\tdelta\tcalls\tused\tmade\tkind\tbyte\tbit\tmember\n");
        ceilings();
    } else {
        assert(py_stream || !strcmp(argv[1],"short") || !strcmp(argv[1],"long"));
        fprintf(table,"id\tdata\tformat\twriter\toption\tprofile\ttest\traw\tinput\tallocs\tsteps\tkind\tbyte\tbit\tmember\tused\tmade\tcrc_source\tcrc_steps\n");
        cases(!strcmp(argv[1],"long"));
    }
    if (py_stream) {
        assert(fgetc(py_stream)==EOF && feof(py_stream) && !ferror(py_stream));
        assert(!fclose(py_stream));
    }
    assert(!fclose(table) && !fflush(stdout));
    fprintf(stderr,"%zu %zu %zu %zu %zu %zu %zu %zu\n",trial_id,successes,acquired,calls,
            invalid,empty_attempts,closed,draining);
    NX_END();
    return 0;
}
