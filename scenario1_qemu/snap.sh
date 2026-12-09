#!/bin/bash
# Scenario 1 v3, on the WSL host: one consistent snapshot.
# 1) freeze critical tasks in the guest and record their physical pages,
# 2) dump all guest RAM from the QEMU monitor, 3) resume, 4) copy page lists.
N=$1; K=~/s1v3
S="ssh -p 2222 -o StrictHostKeyChecking=no ubuntu@localhost"
$S "sudo bash ~/s1v3/guest_snap.sh $N" || exit 1
rm -f $K/snap$N.elf
time python3 $K/qmon.py "dump-guest-memory $K/snap$N.elf"
$S "sudo bash ~/s1v3/guest_cont.sh"
rm -rf $K/snap$N; scp -q -P 2222 -r ubuntu@localhost:~/s1v3/snap$N $K/
ls -lh $K/snap$N.elf; ls $K/snap$N
