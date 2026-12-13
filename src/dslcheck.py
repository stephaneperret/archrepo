#!python
#
# Check DSL architecture landscape consistency
#   print error on stderr and exit code
#   build a memory DB for extended options
#       - print DB python objects

import sys

import archdsl


# params
########
def usage():
    print("usage: dslcheck.py <dsl-filename>", file=sys.stderr)
    sys.exit(1)


if len(sys.argv) < 2:
    usage()

FILENAME = sys.argv[1]

# main
#########

arch = archdsl.ArchLandscape(FILENAME)
try:
    arch.check()
    print(arch.get_model())

except archdsl.ArchException:
    sys.exit(1)
