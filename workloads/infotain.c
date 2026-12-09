/* Infotainment-like co-runner (v3.1): streams over a large frame buffer
   (read-modify-write, one access per 64 B line, 4 independent loads per step).
   With rate > 0 it is bandwidth-regulated (MemGuard style): after every 1 KB
   it waits until it is back on its time budget, so it produces the same read
   traffic in every setup as long as the rate is reachable.
   args: MB duration_ms [rate_MBps] */
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
static long long now_ns(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (long long)t.tv_sec * 1000000000LL + t.tv_nsec;
}
int main(int argc, char **argv)
{
    size_t mb = argc > 1 ? (size_t)atoi(argv[1]) : 8;
    long long dur = (argc > 2 ? atoll(argv[2]) : 20) * 1000000LL;
    double rate = argc > 3 ? atof(argv[3]) : 0.0;          /* MB/s of reads */
    size_t n = mb << 20;
    volatile unsigned char *b = malloc(n);
    if (!b) return 1;
    /* no separate initialisation pass: it would run unregulated and overlap
       the first jobs of the critical task */
    long long t0 = now_ns(), now = t0;
    unsigned long long bytes = 0;
    size_t i = 0;
    while (now - t0 < dur) {
        for (int k = 0; k < 4; k++, i = (i + 256) % n) {   /* 16 lines = 1 KB */
            unsigned char x0 = b[i], x1 = b[i + 64], x2 = b[i + 128], x3 = b[i + 192];
            b[i] = x0 + 1; b[i + 64] = x1 + 1; b[i + 128] = x2 + 1; b[i + 192] = x3 + 1;
        }
        bytes += 1024;
        now = now_ns();
        if (rate > 0) {
            long long due = t0 + (long long)(bytes / (rate * 1e6) * 1e9);
            while (now < due)
                now = now_ns();
        }
    }
    printf("infotain %zu MB read %.1f MB in %.2f ms = %.1f MB/s\n", mb,
           bytes / 1e6, (now - t0) / 1e6, bytes / 1e6 / ((now - t0) / 1e9));
    return 0;
}
