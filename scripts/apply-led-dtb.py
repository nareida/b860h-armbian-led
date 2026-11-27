#!/usr/bin/env python3
"""Insert a gpio-leds node (B860H: green=periphs 75, red=periphs 73) into a
decompiled meson-gxl-s905x-p212/b860h DTS and compile it to a DTB.

usage: apply-led-dtb.py <base.dts> <out.dtb> [phandle]
  base.dts : output of `dtc -I dtb -O dts -o base.dts <stock b860h dtb>`
  out.dtb  : destination dtb (do NOT overwrite the stock one)
  phandle  : phandle of gpio@c11080b0, default 0x15 (GXL p212 tree)

The p212 tree ships without __symbols__, so an fdtoverlay with &gpio cannot
resolve; raw phandle + pin numbers are used instead.
"""
import os
import subprocess
import sys

LEDS = """
\tleds {
\t\tcompatible = "gpio-leds";

\t\tled-green {
\t\t\tlabel = "green:power";
\t\t\tgpios = <%(ph)s 0x4b 0x0>;
\t\t\tlinux,default-trigger = "default-on";
\t\t};

\t\tled-red {
\t\t\tlabel = "red:status";
\t\t\tgpios = <%(ph)s 0x49 0x0>;
\t\t\tlinux,default-trigger = "heartbeat";
\t\t\tpanic-indicator;
\t\t};
\t};
"""


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    src_path, out_dtb = sys.argv[1], sys.argv[2]
    ph = sys.argv[3] if len(sys.argv) > 3 else "0x15"

    src = open(src_path).read()
    if 'compatible = "gpio-leds"' in src:
        sys.exit("gpio-leds already present in %s" % src_path)

    idx = src.rstrip().rfind("\n};")
    if idx < 0:
        sys.exit("root node close not found in %s" % src_path)

    out_dts = out_dtb + ".dts"
    with open(out_dts, "w") as f:
        f.write(src.rstrip()[: idx + 1] + (LEDS % {"ph": ph}) + "};\n")

    subprocess.check_call(["dtc", "-I", "dts", "-O", "dtb", "-o", out_dtb, out_dts])
    dump = subprocess.run(["dtc", "-I", "dtb", "-O", "dts", "-o", "-", out_dtb],
                          capture_output=True, text=True, check=True).stdout
    ok = 'compatible = "gpio-leds"' in dump
    print("gpio-leds:", ok,
          "| green pin:", ("<%s 0x4b" % ph) in dump,
          "| red pin:", ("<%s 0x49" % ph) in dump,
          "| bytes:", os.path.getsize(out_dtb))
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
