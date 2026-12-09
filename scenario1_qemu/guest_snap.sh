#!/bin/bash
# Scenario 1 v3, inside the guest (run with sudo): freeze the critical
# processes and record which physical pages they own, plus the flags of
# every physical page. The host then dumps guest RAM from the QEMU monitor.
N=$1; D=/home/ubuntu/s1v3/snap$N
rm -rf $D; mkdir -p $D
# drop clean, unmapped page cache (for example the network weights that were
# only read once), then read the infotainment media file again
sync; echo 1 > /proc/sys/vm/drop_caches
cat /home/ubuntu/s1v3/bbb.mp4 > /dev/null
PIDS=$(pgrep -d ' ' -x 'statemate_rt|powerwindow_rt|darknet')
kill -STOP $PIDS
sleep 2
for p in $PIDS; do
  echo "$p $(cat /proc/$p/comm) $(awk '/VmRSS/{print $2}' /proc/$p/status) $(tr '\0' ' ' < /proc/$p/cmdline)" >> $D/crit_pids.txt
  python3 /home/ubuntu/s1v3/pagemap.py $p > $D/pfn_$p.txt
done
dd if=/proc/kpageflags of=$D/kpageflags.bin bs=1M status=none
dd if=/proc/kpagecount of=$D/kpagecount.bin bs=1M status=none
cat /proc/meminfo > $D/meminfo.txt
ps -eo pid,comm,rss,vsz --sort=-rss > $D/ps.txt
chown -R ubuntu:ubuntu $D
echo "SNAP $N READY: critical processes:"; cat $D/crit_pids.txt | cut -c1-80
