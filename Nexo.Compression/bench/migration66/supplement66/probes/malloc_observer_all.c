#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <sys/syscall.h>
#include <unistd.h>
extern void *__libc_malloc(size_t);
extern void *__libc_calloc(size_t, size_t);
extern void *__libc_realloc(void *, size_t);
extern void __libc_free(void *);
static int outfd=-1; static uintptr_t ptrs[8192]; static size_t sizes[8192]; static unsigned ids[8192], nextid; static int active[8192];
static char *num(char*p,uintptr_t n,unsigned b){char x[32];int k=0;do{unsigned d=n%b;x[k++]=(char)(d<10?'0'+d:'a'+d-10);n/=b;}while(n);while(k)*p++=x[--k];return p;}
static char *hp(char*p,uintptr_t n){*p++='0';*p++='x';return num(p,n,16);}
static void emit(char k,unsigned id,size_t n,uintptr_t ptr){if(outfd<0)return;char b[128],*p=b;*p++=k;*p++=' ';p=num(p,id,10);*p++=' ';p=num(p,n,10);*p++=' ';p=hp(p,ptr);*p++='\n';syscall(SYS_write,outfd,b,(size_t)(p-b));}
static int find(void*p){for(int i=0;i<8192;i++)if(active[i]&&ptrs[i]==(uintptr_t)p)return i;return -1;}
static void remember(size_t n,void*p){if(!p){emit('X',0,n,0);return;}for(int i=0;i<8192;i++)if(!active[i]){active[i]=1;ptrs[i]=(uintptr_t)p;sizes[i]=n;ids[i]=++nextid;emit('A',ids[i],n,(uintptr_t)p);return;}emit('!',0,n,(uintptr_t)p);}
static void forget(void*p){int i=find(p);if(i>=0){emit('F',ids[i],sizes[i],(uintptr_t)p);active[i]=0;}}
__attribute__((constructor))static void init(void){const char*p=getenv("ALLOC_TRACE");if(p)outfd=(int)syscall(SYS_openat,AT_FDCWD,p,O_WRONLY|O_CREAT|O_TRUNC,0600);}
void *malloc(size_t n){void*p=__libc_malloc(n);remember(n,p);return p;}
void *calloc(size_t n,size_t s){void*p=__libc_calloc(n,s);remember(s&&n>SIZE_MAX/s?SIZE_MAX:n*s,p);return p;}
void *realloc(void*old,size_t n){int i=find(old);void*p=__libc_realloc(old,n);if(!old){remember(n,p);return p;}if(!p){emit('X',i<0?0:ids[i],n,(uintptr_t)old);return p;}if(i>=0){if(p==old){sizes[i]=n;emit('R',ids[i],n,(uintptr_t)p);return p;}emit('F',ids[i],sizes[i],(uintptr_t)old);active[i]=0;}remember(n,p);return p;}
void free(void*p){if(p)forget(p);__libc_free(p);}
