/* Periodic job wrapper (v5). Runs TASK_init()+TASK_main() once per job.
   After each job the critical core reads a frame buffer (one load per 64 B
   line, four independent loads per step), like a perception task that reads
   one camera frame per period (1080p, 8-bit = 2 MB).
   Per job it prints, in simulated ns:
     body  = time of TASK_init()+TASK_main()
     late  = start of the job minus its release time
     frame = time of the frame-buffer read
   so the response time from release to the end of the period's work is
   late + body + frame, and a deadline miss is a response time above the period.
   args: jobs period_us [pollute_kb] [jitter_us] [seed] [frame_kb] */
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#define CAT(a, b) a##b
#define XCAT(a, b) CAT(a, b)
void XCAT(TASK, _init)(void);
void XCAT(TASK, _main)(void);
static long long now_ns(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (long long)t.tv_sec * 1000000000LL + t.tv_nsec;
}
static unsigned long long rng = 88172645463325252ULL;
static unsigned long long next_rand(void)
{
    rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17;
    return rng;
}
int main(int argc, char **argv)
{
    int jobs = argc > 1 ? atoi(argv[1]) : 15;
    long long period = (argc > 2 ? atoll(argv[2]) : 1000) * 1000LL;
    size_t pkb = argc > 3 ? (size_t)atoi(argv[3]) : 0;
    long long jitter = (argc > 4 ? atoll(argv[4]) : 0) * 1000LL;
    if (argc > 5) rng += (unsigned long long)atoll(argv[5]);
    size_t fkb = argc > 6 ? (size_t)atoi(argv[6]) : 0;
    volatile unsigned char *buf = pkb ? malloc(pkb << 10) : 0;
    volatile unsigned char *fb = fkb ? malloc(fkb << 10) : 0;
    unsigned long acc = 0;
    long long t0 = now_ns();
    for (int j = 0; j < jobs; j++) {
        long long rel = t0 + j * period + (jitter ? (long long)(next_rand() % jitter) : 0);
        while (now_ns() < rel)
            ;
        long long s = now_ns();
        XCAT(TASK, _init)();
        XCAT(TASK, _main)();
        long long e = now_ns();
        for (size_t i = 0; i < (pkb << 10); i += 64)
            buf[i]++;
        for (size_t i = 0; i + 256 <= (fkb << 10); i += 256) {
            unsigned char x0 = fb[i], x1 = fb[i + 64], x2 = fb[i + 128], x3 = fb[i + 192];
            acc += x0 + x1 + x2 + x3;
        }
        long long f = now_ns();
        printf("job %d %lld %lld %lld\n", j, e - s, s - rel, f - e);
    }
    return (int)(acc & 0);
}
