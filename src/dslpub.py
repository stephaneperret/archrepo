#!python
#
# List all public interfaces (used by actors)
#

import sys

import archdsl


# params
########
def usage():
    print("usage: dslpub.py <dsl-filename>", file=sys.stderr)
    sys.exit(1)


if len(sys.argv) < 2:
    usage()

FILENAME = sys.argv[1]

# main
#########

arch = archdsl.ArchLandscape(FILENAME)

def print_list(alist):
    for elt in alist:
        print(elt)

try:
    arch.check()
    ret = arch.get_all_interfaces(public_only=True)
    print_list(ret)

except archdsl.ArchException:
    sys.exit(1)
