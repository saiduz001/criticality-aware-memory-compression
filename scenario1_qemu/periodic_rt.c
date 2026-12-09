/* Periodic wrapper for the QEMU Linux guest (Scenario 1 v3). Runs
   TASK_init()+TASK_main() every period_us, forever, and sleeps between jobs
   (absolute-time clock_nanosleep), so the task stays resident like a real
   periodic control task. args: period_us */
#include <stdlib.h>
#include <time.h>
#define CAT(a, b) a##b
#define XCAT(a, b) CAT(a, b)
void XCAT(TASK, _init)(void);
void XCAT(TASK, _main)(void);
int main(int argc, char **argv)
{
    long period_us = argc > 1 ? atol(argv[1]) : 1000;
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    for (;;) {
        XCAT(TASK, _init)();
        XCAT(TASK, _main)();
        t.tv_nsec += period_us * 1000L;
        while (t.tv_nsec >= 1000000000L) {
            t.tv_nsec -= 1000000000L;
            t.tv_sec++;
        }
        clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &t, NULL);
    }
}
