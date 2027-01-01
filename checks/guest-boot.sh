#!/bin/bash
# Prepare an initramfs from Ubuntu packages. Run in a fresh temporary directory.
set -euo pipefail
src=$(realpath "$1")
name=$(apt-cache depends linux-image-virtual | awk '$2 ~ /^linux-image-[0-9]/ {print $2}' | head -1)
[[ $name =~ ^linux-image-[0-9.]+-[0-9]+-generic$ ]]
ver=${name#linux-image-}
echo "Guest kernel $ver"
apt-get download "$name" "linux-modules-$ver"
for pkg in *.deb; do dpkg-deb -x "$pkg" kernel; done
cp "kernel/boot/vmlinuz-$ver" vmlinuz
depmod -b "$PWD/kernel" "$ver"
mkdir -p init/{bin,sys,proc,dev,tmp,vol,lib64,lib/x86_64-linux-gnu}
cp -L /bin/busybox init/bin/
cp -L /lib64/ld-linux-x86-64.so.2 init/lib64/
cp -L /lib/x86_64-linux-gnu/libc.so.6 init/lib/x86_64-linux-gnu/
cp "$src/checks/guest-init.sh" init/init
chmod +x init/init
for mod in virtio_pci virtio_net virtio_blk ext4; do
    modprobe --show-depends -d "$PWD/kernel" -S "$ver" "$mod" >> load.order
done
awk '$1 == "insmod" && !seen[$2]++ {print $2}' load.order | while read -r path; do
    target="/$(basename "$path" .zst)"
    case $path in
        *.zst) zstd -dc "$path" > "init$target";;
        *.ko) cp "$path" "init$target";;
        *) exit 1;;
    esac
    echo "$target"
done > init/modules
file init/bin/busybox | grep -E 'static(ally linked|-pie linked)'
archive=LanMend-fine-cli-2-linux-amd64.zip
curl -fsSL --retry 3 "https://github.com/zaki-zzz/LanMend/releases/download/fine-cli-2/$archive" -o "$archive"
echo "4035ff50f4dd5c85ab8d5bf3fe4a2e2995ea1a9bdaa1982ad5a5fdf3b0c85e03  $archive" | sha256sum -c -
unzip -p "$archive" lanmend-fine > init/bin/lanmend
echo "b8efa54cef6bf345b7d1a39855c919d4c101013b250ef725771b146141232f09  init/bin/lanmend" | sha256sum -c -
chmod +x init/bin/lanmend
(cd init && find . -print0 | cpio -o --null -H newc --quiet | gzip -1 > ../init.gz)
python3 -IBS "$src/make_sample.py"
mkfs.ext4 -q -F -E lazy_itable_init=0,lazy_journal_init=0 blank.img 1024M
sha256sum vmlinuz init.gz sample-256MiB.bin
