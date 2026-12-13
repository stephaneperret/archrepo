#!python
#
# Compare a dsl to a baseline
# list interfaces and references
# provide a diff

import sys
import difflib
import archdsl


# params
########
def usage():
    print("usage: dsldiff.py <dsl-baseline> <dsl>", file=sys.stderr)
    sys.exit(1)


if len(sys.argv) < 3:
    usage()

BASELINE = sys.argv[1]
FILENAME = sys.argv[2]

# main
#########

base = archdsl.ArchLandscape(BASELINE)
arch = archdsl.ArchLandscape(FILENAME)


def print_list(alist, all=False):
    for elt in alist:
        if elt[0] != '?':
            if all or elt[0] in ['-', '+']:
                print(elt)


try:
    base.check()
    I_base = base.build_interfaces()
    R_base = base.build_references()
    arch.check()
    I_arch = arch.build_interfaces()
    R_arch = arch.build_references()
    print('--- Interfaces')
    print_list(list(
        difflib.ndiff(I_base, I_arch)
    ))
    print('--- References')
    print_list(list(
        difflib.ndiff(R_base, R_arch)
    ))

except archdsl.ArchException:
    sys.exit(1)
