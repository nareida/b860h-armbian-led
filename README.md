# b860h-led-repo — ZTE B860H (S905X) Armbian: working LED + internet-status indicator

Config backup from a **proven-booting** box (`aml-s9xx-box`, Armbian noble,
kernel `6.12.35-current-meson64`, boot chain `u-boot.ext` + `extlinux`).

Everything here was applied and verified live on `/dev/mmcblk0p1` (FAT, mounted
`/boot`) of the working box — not theoretical.

## Why LED did nothing out of the box

The kernel's stock `meson-gxl-s905x-b860h.dtb` is the **p212 reference tree with a
b860h `model` string**: no `gpio-leds` node, no power-key node. Result: zero
entries in `/sys/class/leds`, no LED can blink regardless of trigger.

Fix: add a `gpio-leds` node to the tree and point the bootloader at the new DTB.
The p212 tree has **no `__symbols__`**, so `fdtoverlay`/`&gpio` overlays cannot
resolve — the node must use raw phandle + pin numbers.

## LED wiring (from vendor GPIO dump)

| LED  | function      | periphs GPIO | DT cell             |
|------|---------------|--------------|---------------------|
| GRN  | `green:power` | 75           | `<0x15 0x4b 0x0>`   |
| RED  | `red:status`  | 73           | `<0x15 0x49 0x0>`   |

`0x15` = phandle of `gpio@c11080b0` (periphs bank) in the decompiled p212 tree.
Pins 74 and 77 are reserved by the vendor — do not touch. Power key is
`gpio_ao 2` (active low) if you ever add `gpio-keys-polled`.

## Files

```
dts/b860h-leds.dts                       full decompiled tree + leds node (recompilable)
dtb/meson-gxl-s905x-b860h-leds.dtb       compiled DTB actually in use (sha256 in SHA256SUMS)
boot/extlinux.conf                       boot entry pointing fdt at the LED dtb
scripts/apply-led-dtb.py                 insert leds node into any stock b860h dtb
sbin/led-inet.sh                         internet-state LED daemon
systemd/led-inet.service                 systemd unit (enable --now)
```

## Install on a fresh Armbian b860h box

```bash
# 1. LED nodes in DTB
dtc -I dtb -O dts -o /tmp/base.dts /boot/dtb/amlogic/meson-gxl-s905x-b860h.dtb
python3 scripts/apply-led-dtb.py /tmp/base.dts \
        /boot/dtb/amlogic/meson-gxl-s905x-b860h-leds.dtb
#    (script prints verification: gpio-leds present, 0x4b = green, 0x49 = red)

# 2. boot entry
cp -a /boot/extlinux/extlinux.conf /boot/extlinux/extlinux.conf.bak
sed -i 's|meson-gxl-s905x-b860h.dtb|meson-gxl-s905x-b860h-leds.dtb|' \
        /boot/extlinux/extlinux.conf

# 3. internet indicator
install -m 755 sbin/led-inet.sh /usr/local/sbin/led-inet.sh
install -m 644 systemd/led-inet.service /etc/systemd/system/led-inet.service
systemctl daemon-reload && systemctl enable --now led-inet.service

reboot   # DTB only loads at boot
```

Rollback: restore `extlinux.conf.bak` (the stock dtb is never overwritten).

## LED behaviour

- **online** (default route carrier up + ICMP reply from 1.1.1.1 / 8.8.8.8 / 9.9.9.9):
  green blinks `BLINK_MS` on/off (default 500 ms), red off.
- **offline** (2 consecutive failed checks): red blinks 500/500, green off.
  `OFFLINE_STEADY=1` → red steady on.
- Reaction time: ~4–6 s (2 s loop, `ping -W2`, 2 fails needed); recovery: 1 success.
- Blink is done by the kernel `timer` trigger (`ledtrig_timer`, a module), not a
  shell loop.
- Override for testing: `echo offline > /run/led-inet.force` (`online` to revert,
  rm to hand control back to detection).
- Tuning lives in the unit: `Environment=BLINK_MS=500`, `Environment=OFFLINE_STEADY=0`.

## Verified behaviour on the box

```
online  -> green [timer] samples(0.25s) 0110011001100110 | red 0 [none]
offline -> red  [timer] delay_on=500 delay_off=500, green 0 [none]
           red samples 1100110011001100
real cut: iptables -I OUTPUT -p icmp -j DROP -> green [none] red [timer]
          iptables -D ...                     -> green [timer] red 0
reboot  -> led-inet enabled+active, green [timer] samples 100110011011
```

Notes: disabling the WAN silently (`ip link set eth0 down`) is a bad test over a
cloudflared SSH tunnel — use the ICMP drop. Recovery of the *default trigger*
(hijau default-on, merah heartbeat, set in the DTB) happens at boot before the
service starts, so a failed daemon never leaves both LEDs dark.

## Provenance of the box this was taken from

- Base flashable image (on the phone, not in git): `Armbian_noble_6.12.35_b860h_wifi_ubootext.img`
  (3.2 GB raw) — sha256 `1a37cf0c9e55de30904f2781e0e038f55c21acf7e0228acd6b6793e6156ff2fd`
- Live box after the fix: `Linux aml-s9xx-box 6.12.35-current-meson64 aarch64`,
  `/etc/armbian-release` → `BOARD=aml-s9xx-box`, `BOARDFAMILY=meson-gxl`, `IMAGE_TYPE=stable`
- Boot chain: `u-boot.ext` on `mmc 1` (FAT, `mmcblk0p1`) → `extlinux/extlinux.conf` →
  `fdt /dtb/amlogic/meson-gxl-s905x-b860h-leds.dtb` (this repo)
- Whole `/boot` partition snapshot of that working state (141 MB gz, kept on the box,
  deliberately not committed): sha256 `a9d45138a573575c7e5bd3d6e893ea89f36430fdcf9c02456af47d31500de4fe`
- No `armbianEnv.txt` / `uEnv.txt` on this install — `extlinux.conf` is the only boot config.
