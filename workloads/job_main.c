/* Job wrapper for benchmarks with a normal main() (MiBench). The benchmark is
   compiled with -Dmain=bench_main. Each job calls bench_main() once and only
   that call is timed, so loader and libc start-up are excluded.
   Job lines go to stderr so they are not mixed into the benchmark output.
   args: jobs period_us pollute_kb -- benchmark arguments... */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
int bench_main(int argc, char **argv);
static long long now_ns(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (long long)t.tv_sec * 1000000000LL + t.tv_nsec;
}
int main(int argc, char **argv)
{
    int jobs = atoi(argv[1]);
    long long period = atoll(argv[2]) * 1000LL;
    size_t pkb = (size_t)atoi(argv[3]);
    int b = 4;
    if (b < argc && strcmp(argv[b], "--") == 0) b++;
    char *bargv[16];
    int bargc = 0;
    bargv[bargc++] = "bench";
    for (int i = b; i < argc && bargc < 15; i++) bargv[bargc++] = argv[i];
    bargv[bargc] = 0;
    volatile unsigned char *buf = pkb ? malloc(pkb << 10) : 0;
    long long t0 = now_ns();
    for (int j = 0; j < jobs; j++) {
        while (now_ns() < t0 + j * period)
            ;
        long long s = now_ns();
        bench_main(bargc, bargv);
        long long e = now_ns();
        fflush(stdout);                          /* not timed */
        fprintf(stderr, "\njob %d %lld\n", j, e - s);
        for (size_t i = 0; i < (pkb << 10); i += 64)
            buf[i]++;
    }
    return 0;
}
