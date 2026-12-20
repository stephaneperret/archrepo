#!python
#
# Query available interfaces
# List dependencies on interfaces
#

import sys

import archdsl


# params
########
def usage():
    print("usage: dsldep.py <dsl-filename> <interface>", file=sys.stderr)
    sys.exit(1)


if len(sys.argv) < 3:
    usage()

FILENAME = sys.argv[1]
INTERFACE = sys.argv[2]

# main
#########

arch = archdsl.ArchLandscape(FILENAME)


def print_list(alist):
    for elt in alist:
        print(elt)


try:
    arch.check()
    interface_list = arch.get_interfaces_identifier()
    if INTERFACE not in interface_list:
        print('Interface [' + INTERFACE + '] not found !')
        print('--- Available interfaces')
        print_list(interface_list)
    else:
        providers = arch.build_dependencies(INTERFACE)
        print('Interface: ' + INTERFACE)
        print('--- Dependencies')
        for s in providers.keys():
            for m in providers[s].keys():
                consumers = providers[s][m]
                for c in consumers:
                    i = arch.format_interface(c.get('type'),m,INTERFACE)
                    if 'actor' in c.keys():
                        print(arch.format_reference(i,arch.format_actor(c.get('actor'))))
                    else:
                        print(arch.format_reference(i,arch.format_module(c.get('domain'),c.get('module'))))

except archdsl.ArchException:
    sys.exit(1)
