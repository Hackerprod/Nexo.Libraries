// Se inserta exclusivamente en una copia del archivo generado con --emit-c.
// NX_AUDIT cuenta reservas de Nexo. El propio lector de proc usa libc.
#include <stdio.h>
#include <string.h>
static unsigned long long m_before, m_review, m_divide, m_boundary;
static unsigned long long m_transform, m_apply, m_diff, m_zero, m_lu, m_solve;
static void m_snapshot(const char *key) {
    char line[512];
    const char *sources[] = {"/proc/self/status", "/proc/self/smaps_rollup"};
    const char *fields[] = {"VmSize:", "VmRSS:", "RssAnon:", "RssFile:", "RssShmem:",
                            "Rss:", "Pss:", "Anonymous:", "Private_Dirty:"};
    fprintf(stderr, "%s", key);
    for (unsigned i = 0; i < 2; i++) {
        FILE *f = fopen(sources[i], "r");
        if (!f) continue;
        while (fgets(line,sizeof line,f))
            for (unsigned j = 0; j < sizeof fields / sizeof *fields; j++) {
                int n = (int)strlen(fields[j]);
                unsigned long long kb = 0;
                if (strncmp(line,fields[j],n)==0 && sscanf(line+n,"%llu",&kb)==1)
                    fprintf(stderr," %.*s=%llu", n-1, fields[j], kb);
            }
        fclose(f);
    }
    fprintf(stderr,"\n");
}
static void m_begin(void) {
    m_snapshot("antes");
    m_before = nx_allocs;
    m_review = m_divide = m_boundary = m_transform = m_apply = m_diff = m_zero = m_lu = m_solve = 0;
}
static void m_end(void) {
    unsigned long long m_after = nx_allocs;
    fprintf(stderr,"intervalo previas=%llu reservas=%llu Review=%llu Divide=%llu AtBoundary=%llu"
            " Transform=%llu Apply=%llu Difference=%llu Zero=%llu Lu=%llu Solve=%llu\n",
            m_before,m_after-m_before,m_review,m_divide,m_boundary,m_transform,m_apply,m_diff,m_zero,m_lu,m_solve);
    m_snapshot("despues");
}
