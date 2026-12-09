/* Periodic job wrapper (v3). Runs TASK_init()+TASK_main() once per job and
   prints each job's response time in simulated ns. Only the task body is
   timed, so process start-up and libc initialisation are excluded.
   args: jobs period_us [pollute_kb] [jitter_us] [seed]
   - pollute_kb: after each job, other work of the same partition touches a
     buffer of this size, so the task's data leaves the private L1 cache
   - jitter_us: each release is delayed by a random 0..jitter_us, so the
     phasing between the task and the co-runner changes from job to job */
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
    volatile unsigned char *buf = pkb ? malloc(pkb << 10) : 0;
    long long t0 = now_ns();
    for (int j = 0; j < jobs; j++) {
        long long rel = t0 + j * period + (jitter ? (long long)(next_rand() % jitter) : 0);
        while (now_ns() < rel)
            ;
        long long s = now_ns();
        XCAT(TASK, _init)();
        XCAT(TASK, _main)();
        long long e = now_ns();
        printf("job %d %lld\n", j, e - s);
        for (size_t i = 0; i < (pkb << 10); i += 64)
            buf[i]++;
    }
    return 0;
}
