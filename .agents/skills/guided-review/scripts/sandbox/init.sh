#!/bin/sh
export PATH=/usr/local/bin:/usr/bin:/bin:/sbin
mount -t proc proc /proc && mount -t sysfs sys /sys &&
    python3 -I -S -B -u /guest.py </dev/null
poweroff -f
