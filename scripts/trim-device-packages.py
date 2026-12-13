#!/usr/bin/env python3
"""Drop unused LuCI apps / themes from the ZX279133 ONU device package list.

`target/linux/zte/image/pon-onus.mk` injects ZTE_ONU_COMMON_PACKAGES into every
ONU image through DEVICE_PACKAGES. Those entries are installed at image-assembly
time, so `# CONFIG_PACKAGE_<name> is not set` in .config cannot remove them --
the list itself has to be edited in place.

Usage:
    trim-device-packages.py <ZWRT_DIR> [package ...]

With no package arguments the default drop list is used.
"""
import os
import re
import sys

REL = "target/linux/zte/image/pon-onus.mk"

DEFAULT_DROP = (
    "luci-theme-design",
    "luci-app-firewall",
    "luci-app-zte-sqm",
    "luci-i18n-zte-sqm-zh-cn",
)

BLOCK = re.compile(r"ZTE_ONU_COMMON_PACKAGES\s*:=\s*((?:[^\n]*\\\n)+[^\n]*)")


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    zwrt_dir = argv[1]
    drop = set(argv[2:]) or set(DEFAULT_DROP)

    path = os.path.join(zwrt_dir, REL)
    if not os.path.isfile(path):
        sys.exit("ERROR: %s not found" % path)

    with open(path, encoding="utf-8") as fh:
        src = fh.read()

    match = BLOCK.search(src)
    if not match:
        sys.exit("ERROR: ZTE_ONU_COMMON_PACKAGES block not found in %s" % path)

    tokens = match.group(1).replace("\\", " ").split()
    kept = [tok for tok in tokens if tok not in drop]
    removed = [tok for tok in tokens if tok in drop]
    if not removed:
        print("trim: nothing to remove")
        return 0

    body = " \\\n\t".join(kept)
    out = src[: match.start()] + "ZTE_ONU_COMMON_PACKAGES := " + body + src[match.end():]
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(out)

    print("trim: removed %s" % " ".join(removed))
    print("trim: %d packages remain" % len(kept))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
