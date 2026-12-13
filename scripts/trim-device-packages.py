#!/usr/bin/env python3
"""Drop unused LuCI apps / themes from the ZX279133 ONU device package list.

`target/linux/zte/image/pon-onus.mk` injects ZTE_ONU_COMMON_PACKAGES into every
ONU image through DEVICE_PACKAGES. Those entries are installed at image-assembly
time, so `# CONFIG_PACKAGE_<name> is not set` in .config cannot remove them --
the list itself has to be edited in place.

A package can also come back through a Kconfig `select` in image/Config.in
(e.g. `select PACKAGE_luci-app-zte-sqm if PACKAGE_luci-mod-admin-full`), and
`select` wins over `is not set`. Those select lines are dropped as well.

Usage:
    trim-device-packages.py <ZWRT_DIR> [package ...]

With no package arguments the default drop list is used.
"""
import os
import re
import sys

REL = "target/linux/zte/image/pon-onus.mk"
CONFIG_IN = "target/linux/zte/image/Config.in"

DEFAULT_DROP = (
    # LuCI apps / theme this bridge ONT never uses
    "luci-theme-design",
    "luci-app-firewall",
    "luci-app-zte-sqm",
    "luci-i18n-zte-sqm-zh-cn",
    # routing / firewall / DHCP stack -- pure layer-2 bridge, no IP on any
    # bridge, fw4 and dnsmasq are already disabled on the running device.
    # Reverse-dependency scan of lib/apk/db/installed: none of these has a
    # reverse dep, and every fw4 call in the zte-iptv scripts is guarded by
    # `[ -x /sbin/fw4 ]`, so dropping them cannot break the IPTV bridge.
    "firewall4",
    "nftables-json",
    "dnsmasq-full",
    "odhcp6c",
    "odhcpd-ipv6only",
    "ppp",
    "ppp-mod-pppoe",
    "luci-proto-ppp",
)

BLOCK = re.compile(r"ZTE_ONU_COMMON_PACKAGES\s*:=\s*((?:[^\n]*\\\r?\n)+[^\n]*)")
# `select PACKAGE_foo` / `select PACKAGE_foo if BAR` -- exact package name only,
# so dropping `foo` never touches `foo-extra`.
SELECT = re.compile(r"^\s*select\s+PACKAGE_([A-Za-z0-9_.+-]+)\s*(?:if\s|$)")


def trim_config_in(zwrt_dir, drop):
    """Remove `select PACKAGE_<pkg>` lines for every dropped package.

    Kconfig `select` beats `# CONFIG_PACKAGE_<pkg> is not set`, so a package
    pulled in that way can only be dropped by deleting the select itself.
    """
    path = os.path.join(zwrt_dir, CONFIG_IN)
    if not os.path.isfile(path):
        print("trim: %s not found, skipping select trim" % CONFIG_IN)
        return

    # newline="" keeps the original line endings intact, so the diff stays a
    # single removed line instead of a whole-file rewrite.
    with open(path, encoding="utf-8", newline="") as fh:
        lines = fh.readlines()

    out, removed = [], []
    for line in lines:
        match = SELECT.match(line)
        if match and match.group(1) in drop:
            removed.append(match.group(1))
            continue
        out.append(line)

    if not removed:
        print("trim: no select to drop in %s" % CONFIG_IN)
        return

    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.writelines(out)
    print("trim: dropped select for %s" % " ".join(removed))


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    zwrt_dir = argv[1]
    drop = set(argv[2:]) or set(DEFAULT_DROP)

    path = os.path.join(zwrt_dir, REL)
    if not os.path.isfile(path):
        sys.exit("ERROR: %s not found" % path)

    with open(path, encoding="utf-8", newline="") as fh:
        src = fh.read()
    nl = "\r\n" if "\r\n" in src else "\n"

    match = BLOCK.search(src)
    if not match:
        sys.exit("ERROR: ZTE_ONU_COMMON_PACKAGES block not found in %s" % path)

    tokens = match.group(1).replace("\\", " ").split()
    kept = [tok for tok in tokens if tok not in drop]
    removed = [tok for tok in tokens if tok in drop]

    if removed:
        body = (" \\" + nl + "\t").join(kept)
        out = src[: match.start()] + "ZTE_ONU_COMMON_PACKAGES := " + body + src[match.end():]
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(out)
        print("trim: removed %s" % " ".join(removed))
        print("trim: %d packages remain" % len(kept))
    else:
        print("trim: nothing to remove from %s" % REL)

    # Independent of the .mk rewrite: a package removed from the list can still
    # be forced back in by a Kconfig select, so this always runs.
    trim_config_in(zwrt_dir, drop)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
