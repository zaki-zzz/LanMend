#!/bin/busybox sh
set -eu
export PATH=/bin HOME=/vol XDG_CONFIG_HOME=/vol/config
/bin/busybox --install -s /bin
mount -t devtmpfs none /dev
exec </dev/ttyS0 >/dev/ttyS0 2>&1
stty -echo
trap 'echo "LM ERROR $stage"; sleep 600' EXIT
stage=boot
mount -t proc none /proc
mount -t sysfs none /sys
while read -r mod; do insmod "$mod"; done < /modules
case " $(cat /proc/cmdline) " in
    *' role=sender '*) n=1;;
    *) n=2;;
esac
ip link set lo up
ip addr add "192.168.87.$n/24" dev eth0
ip link set eth0 up
until [ -e /dev/vda ] && [ "$(cat /sys/class/net/eth0/carrier)" = 1 ]; do sleep 0.1; done
echo "LM BOOT $(sha256sum /proc/sys/kernel/random/boot_id | cut -d ' ' -f 1)"
echo "LM BINARY $(sha256sum /bin/lanmend | cut -d ' ' -f 1)"
if [ "$n" = 1 ]; then
    stage=share
    dd if=/dev/vda of=/tmp/sample bs=1048576 count=256 2>/dev/null
    echo "LM SOURCE $(sha256sum /tmp/sample | cut -d ' ' -f 1)"
    lanmend send /tmp/sample 192.168.87.1
else
    stage=mount
    mount -t ext4 /dev/vda /vol
    cd /vol
    [ ! -e copy ]
    stage=inventory
    read -r change
    if [ "$change" != none ]; then
        case "$change" in ''|*[!0-9]*) exit 2;; esac
        set -- .relay-*/"$change"
        [ "$#" = 1 ] && [ -f "$1" ] || exit 2
        printf '\377' | dd of="$1" bs=1 count=1 conv=notrunc 2>/dev/null
    fi
    for file in .relay-*/[0-9]*; do
        [ -f "$file" ] || continue
        case "${file##*/}" in ''|*[!0-9]*) continue;; esac
        echo "LM BLOCK ${file##*/} $(sha256sum "$file" | cut -d ' ' -f 1)"
    done
    echo 'LM READY'
    read -r command
    case "$command" in receive|resume) ;; *) exit 2;; esac
    stage=receive
    before=$(cat /sys/class/net/eth0/statistics/rx_bytes)
    (
        while [ "$(cat /sys/class/net/eth0/carrier)" = 1 ]; do sleep 0.05; done
        echo 'LM DOWN'
    ) &
    lanmend "$command" /vol/copy
    echo "LM RX $(($(cat /sys/class/net/eth0/statistics/rx_bytes) - before))"
    echo "LM OUTPUT $(sha256sum copy | cut -d ' ' -f 1)"
fi
sleep 600
