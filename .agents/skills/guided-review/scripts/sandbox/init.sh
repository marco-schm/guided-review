#!/bin/sh
export PATH=/usr/local/bin:/usr/bin:/bin:/sbin
mount -t proc proc /proc && mount -t sysfs sys /sys &&
    if test -f /debug.json; then
        python3 -I -S -B -u /guest.py </dev/console
    else
        python3 -I -S -B -u /guest.py </dev/null
    fi
poweroff -f
