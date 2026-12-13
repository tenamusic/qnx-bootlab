/* bootinfo — on-target companion for qnx-bootlab.
 *
 * Built with the QNX SDP 8.0 toolchain (qcc) and run on a booted QNX
 * target (QEMU QSTI or Raspberry Pi 4). Prints the target's startup /
 * system facts so a qnx-bootlab report can be cross-checked against the
 * live system: kernel version, uptime, memory, and the processes started
 * from the image. This is the genuine on-QNX footage for the demo.
 *
 * DRAFT — written 2026-12-06, NOT yet compiled against the SDP.
 * Compile during Phase 2 verification on the user's PC:
 *     qcc -o bootinfo bootinfo.c
 * Run on the target (serial console or ssh) and paste the output back.
 *
 * Only standard C / POSIX interfaces are used: uname(2), sysconf(3),
 * clock_gettime(2) and readdir(3) over /proc — all present on QNX 8.0.
 */
#include <dirent.h>
#include <stdio.h>
#include <string.h>
#include <sys/utsname.h>
#include <time.h>
#include <unistd.h>

int main(void)
{
    struct utsname u;
    if (uname(&u) == 0) {
        printf("sysname:  %s\n", u.sysname);
        printf("release:  %s\n", u.release);
        printf("version:  %s\n", u.version);
        printf("machine:  %s\n", u.machine);
        printf("nodename: %s\n", u.nodename);
    }

    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts) == 0) {
        printf("uptime:   %lld seconds\n", (long long)ts.tv_sec);
    }

    long pages = sysconf(_SC_PHYS_PAGES);
    long page_size = sysconf(_SC_PAGESIZE);
    if (pages > 0 && page_size > 0) {
        printf("memory:   %lld MiB total\n",
               (long long)pages * page_size / (1024 * 1024));
    }

    /* Processes started from the image: /proc/<pid> entries. */
    DIR *proc = opendir("/proc");
    int count = 0;
    if (proc != NULL) {
        struct dirent *de;
        while ((de = readdir(proc)) != NULL) {
            /* QNX /proc holds numeric pid directories plus "self". */
            if (de->d_name[0] >= '0' && de->d_name[0] <= '9')
                count++;
        }
        closedir(proc);
    }
    printf("processes: %d\n", count);
    return 0;
}
