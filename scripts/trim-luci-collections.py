#!/usr/bin/env python3
"""Drop unwanted packages from LuCI collection metapackages.

`luci-light` (pulled in by the `luci` metapackage) hard-depends on
`luci-app-firewall` and `luci-proto-ppp`. A collection's `+` dependency is
turned into `select PACKAGE_<dep>` by scripts/metadata.pl, and `select` beats
`# CONFIG_PACKAGE_x is not set` -- so DEVICE_PACKAGES trimming and .config
cannot remove them, and the dependency itself has to go.

LuCI i18n packages are separate: when CONFIG_LUCI_LANG_zh-cn=y, luci.mk defaults
every enabled app's zh-cn translation package to =y. Those are turned off via
`# CONFIG_PACKAGE_... is not set` in configs/common.config instead.

Usage:
    trim-luci-collections.py <ZWRT_DIR> [package ...]
"""
import os
import re
import sys

REL_PATHS = (
    "feeds/luci/collections/luci-light/Makefile",
    "feeds/luci/collections/luci/Makefile",
)

DEFAULT_DROP = (
    "luci-app-firewall",
    "luci-proto-ppp",
)


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    zwrt_dir = argv[1]
    drop = set(argv[2:]) or set(DEFAULT_DROP)

    touched = 0
    for rel in REL_PATHS:
        path = os.path.join(zwrt_dir, rel)
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as fh:
            lines = fh.readlines()

        changed = False
        out = []
        for line in lines:
            if "+" not in line or not any(pkg in line for pkg in drop):
                out.append(line)
                continue
            new = line
            for pkg in drop:
                new = re.sub(r"[ \t]*\+" + re.escape(pkg) + r"\b", "", new)
            if new != line:
                changed = True
                print("trim-luci: %s: %s" % (rel, line.strip()[:100]))
            out.append(new)

        if changed:
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.writelines(out)
            touched += 1

    print("trim-luci: patched %d collection makefile(s)" % touched)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
