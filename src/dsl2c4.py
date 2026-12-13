# !python
#
# export a scalar architecture dsl file to a C4/Structurizr description
# result can be pasted into https://structurizr.com/dsl for visualization
#
import getopt
import sys
import archdsl


# params
########
def usage():
    print(
        "usage: dsl2c4.py <dsl-filename> [ --layout , --module=<moduleId> ]",
        file=sys.stderr)
    print(" --layout : enable manual layout", file=sys.stderr)
    print(" --module : show only <moduleId> with all dependencies", file=sys.stderr)
    sys.exit(1)


if len(sys.argv) < 2:
    usage()

FILENAME = sys.argv[1]
TOOLPATH = sys.path[0]
if TOOLPATH != "":
    TOOLPATH += '/'

OPT_LAYOUT = False
OPT_MODULE = []

AUTO_LAYOUT = 'autolayout lr 300 100'

argumentList = sys.argv[2:]
options = "h"
long_options = ["help", "layout", "module="]
try:
    arguments, values = getopt.getopt(argumentList, options, long_options)
    for currentArgument, currentValue in arguments:
        if currentArgument in ("-h", "--help"):
            usage()
        elif currentArgument in "--layout":
            OPT_LAYOUT = True
        elif currentArgument in "--module":
            OPT_MODULE.append(currentValue)
except getopt.error as err:
    # output error, and return with an error code
    print(str(err), file=sys.stderr)
    sys.exit(1)

# globals
#########
C4 = {
    archdsl.SYSTEM: 'SYSTEM',
    archdsl.MODULE: 'MODULE',
    archdsl.SERVICE: 'SERVICE',
    archdsl.API: 'API',
    archdsl.MSG: 'MSG',
    archdsl.UI: 'UI'
}


def async_url(msg):
    # compute message dot.words from camelCase and return doc async api url
    url = 'https://framework.pages.transics-cicd.aws.zf.com/doc-asyncapi-internal/?app=message-viewer'
    words = []
    last = 0
    for i, char in enumerate(msg):
        if char.isupper():
            if last < i:
                words.append(msg[last:i].lower())
            last = i
    if len(msg) > 0:
        words.append(msg[last:].lower())
    # return url

    if len(words) > 0:
        return url + '&message=' + '.'.join(words)
    return url


def identifier(prefix, name):
    return prefix + '_' + name.replace('.', '_').replace('-', '_')


def ref_component(system, module, interface):
    return ref_container(system, module) + '.' + interface


def ref_container(system, module):
    return identifier(archdsl.SYSTEM, system) + '.' + identifier(archdsl.MODULE, module)


def indent(n):
    return '\t' * n


def export2c4(input_arch):
    input_model = input_arch.get_model()
    level = 0

    print('workspace "Architecture" "' + input_model.get('landscape') + '" {')
    print('!identifiers hierarchical')
    print('!impliedRelationships false')
    print('\nmodel {')

    with open(TOOLPATH + 'dsl2c4-archetypes.txt', 'r') as f:
        for line in f.readlines():
            print(line, end='')

    print_model(level, input_model)
    print_relations(level, input_model)

    print('\n}\nviews {')

    if len(OPT_MODULE) > 0:
        for mod in OPT_MODULE:
            print_module_view(level + 1, mod, input_model, OPT_LAYOUT)
    else:
        print_landscape_views(level + 1, input_model, OPT_LAYOUT)

    with open(TOOLPATH + 'dsl2c4-styles.txt', 'r') as f:
        for line in f.readlines():
            print(line, end='')

    print('\n}\n}')


def group_by_prefix(a_set):
    groups = {}
    for elt in a_set.keys():
        prefix = a_set[elt].get('prefix')
        group = ' '.join(prefix[:(len(prefix) - 1)])
        if group not in groups.keys():
            groups[group] = []
        groups[group].append(elt)
    return groups


def print_model(level, input_model):
    systems = input_model.get('systems')
    groups = group_by_prefix(systems)
    for group in groups.keys():
        if group != '':
            print_group(level, group)
        for system in groups[group]:
            system_data = systems[system]
            print_system(level + 1, system)
            modules = system_data.get('modules')
            for module in modules.keys():
                module_data = modules[module]
                print_module(level + 2, module, module_data)
                interfaces = module_data.get('interfaces')
                for interface in interfaces.keys():
                    interface_data = interfaces[interface]
                    print_interface(level + 3, interface, interface_data)
                    print_close(level + 3)
                services = module_data.get('services')
                if len(services.keys()) > 1:
                    print_group(level + 3, 'internal')
                    for service in services.keys():
                        service_data = services[service]
                        print_service(level + 4, service, service_data)
                        print_close(level + 4)
                    print_close(level + 3)
                else:
                    for service in services.keys():
                        service_data = services[service]
                        print_service(level + 3, service, service_data)
                        print_close(level + 3)
                print_close(level + 2)
            print_close(level + 1)
        if group != '':
            print_close(level)
    actors = input_model.get('actors')
    groups = group_by_prefix(actors)
    for group in groups.keys():
        if group != '':
            print_group(level, group)
        for actor in groups[group]:
            actor_data = actors[actor]
            print_actor(level + 1, actor, actor_data)
            print_close(level + 1)
        if group != '':
            print_close(level)


def print_relations(level, input_model):
    systems = input_model.get('systems')
    for system in systems.keys():
        system_data = systems[system]
        modules = system_data.get('modules')
        deps_S2S = []
        for module in modules.keys():
            module_data = modules[module]
            services = module_data.get('services')
            interfaces = module_data.get('interfaces')
            deps = module_data.get('deps')
            deps_M2M = []
            deps_M2S = []
            index_S2M = []
            for d in deps:
                rtype = d.get('type')
                rsys = d.get('system')
                rmod = d.get('module')
                rint = d.get('interface')
                sys_id = identifier(archdsl.SYSTEM, rsys)
                mod_id = ref_container(rsys, rmod)
                if rsys != system and sys_id not in deps_S2S:
                    deps_S2S.append(sys_id)
                if rmod != module and mod_id not in deps_M2M:
                    deps_M2M.append(mod_id)
                if rsys != system and sys_id not in deps_M2S:
                    deps_M2S.append(sys_id)
                print_module_deps(level + 1, system, module, rtype, rsys, rmod, rint)
            for service in services.keys():
                inband_M2I = []
                outband_M2I = []
                service_data = services[service]
                for d in service_data.get('local'):
                    srv = d.get('service')
                    info = d.get('description')
                    print_local(level + 1, system, module, service, srv, info)
                for d in service_data.get('inband'):
                    rtype = d.get('type')
                    rsys = d.get('system')
                    rmod = d.get('module')
                    rint = d.get('interface')
                    info = d.get('description')
                    print_inband(level + 1, system, module, service, rtype, rsys, rmod, rint, info)
                    if module != rmod:
                        mod_id = ref_container(rsys, rmod)
                        if mod_id not in inband_M2I:
                            inband_M2I.append(mod_id)
                for d in service_data.get('outband'):
                    rtype = d.get('type')
                    rsys = d.get('system')
                    rmod = d.get('module')
                    rint = d.get('interface')
                    info = d.get('description')
                    print_outband(level + 1, system, module, service, rtype, rsys, rmod, rint, info)
                    if module != rmod:
                        mod_id = ref_container(rsys, rmod)
                        if mod_id not in outband_M2I:
                            outband_M2I.append(mod_id)
                print_service_implied_deps(level + 1, system, module, service, inband_M2I, outband_M2I)
            for interface in interfaces.keys():
                direct_I2M = []
                interface_data = interfaces[interface]
                interface_type = interface_data.get('type')
                for d in interface_data.get('direct'):
                    rtype = d.get('type')
                    rsys = d.get('system')
                    rmod = d.get('module')
                    rint = d.get('interface')
                    info = d.get('description')
                    print_direct(level + 1, system, module, interface, rtype, rsys, rmod, rint, info)
                    if module != rmod:
                        mod_id = ref_container(rsys, rmod)
                        if mod_id not in direct_I2M:
                            direct_I2M.append(mod_id)
                for d in interface_data.get('index'):
                    if 'system' in d.keys():
                        rsys = d.get('system')
                        sys_id = identifier(archdsl.SYSTEM, rsys)
                        if rsys != system and sys_id not in index_S2M:
                            index_S2M.append(sys_id)
                print_interface_implied_deps(level + 1, system, module, interface_type, interface, direct_I2M)
            print_module_implied_deps(level + 1, system, module, deps_M2M, deps_M2S, index_S2M)
        print_system_implied_deps(level + 1, system, deps_S2S)
    actors = input_model.get('actors')
    for actor in actors.keys():
        actor_data = actors[actor]
        deps = actor_data.get('deps')
        deps_A2S = []
        deps_A2M = []
        for d in deps:
            rtype = d.get('type')
            rsys = d.get('system')
            rmod = d.get('module')
            rint = d.get('interface')
            sys_id = identifier(archdsl.SYSTEM, rsys)
            mod_id = ref_container(rsys, rmod)
            if sys_id not in deps_A2S:
                deps_A2S.append(sys_id)
            if mod_id not in deps_A2M:
                deps_A2M.append(mod_id)
            print_actor_deps(level + 1, actor, rtype, rsys, rmod, rint)
        print_actor_implied_deps(level + 1, actor, deps_A2S, deps_A2M)


def print_landscape_views(level, input_model, layout):
    landscape = input_model.get('landscape')
    print(indent(level) + 'systemLandscape All "' + landscape + '" {')
    print(indent(level + 1) + 'include *')
    if not layout:
        print(indent(level + 1) + AUTO_LAYOUT)
    print(indent(level) + '}')
    systems = input_model.get('systems')
    for system in systems.keys():
        system_data = systems[system]
        print(indent(level) + 'container ' + identifier(archdsl.SYSTEM, system)
              + ' ' + system + ' {')
        print(indent(level + 1) + 'include *')
        for e in compute_system_deps(system, system_data):
            print(indent(level + 1) + 'include ' + e)
        print(indent(level + 1) + 'exclude "relationship.tag==S2S"')
        print(indent(level + 1) + 'exclude "relationship.tag==A2S"')
        if not layout:
            print(indent(level + 1) + AUTO_LAYOUT)
        print(indent(level) + '}')
        modules = system_data.get('modules')
        for module in modules.keys():
            module_data = modules[module]
            print_module_view_shared(level, systems, system, module, module_data, layout, False)


def print_module_view_shared(level, systems, system, module, module_data, layout, deploy):
    if not empty_module(module_data):
        print(indent(level) + 'component ' + ref_container(system, module)
              + ' ' + system + '_' + module + ' {')
        print(indent(level + 1) + 'include *')
        id_list = []
        if deploy:
            # show internal level for dependencies
            id_list = merge_list(id_list, compute_M2I_providers(module, module_data))
            id_list = merge_list(id_list, compute_M2I_consumers(module, module_data, systems))
            for e in id_list:
                print(indent(level + 1) + 'include ' + e)
        else:
            # keep module level for dependencies
            id_list = merge_list(id_list, compute_M2M_providers(module_data))
            id_list = merge_list(id_list, compute_M2M_consumers(module_data))
            for e in id_list:
                print(indent(level + 1) + 'include ' + e)
            print(indent(level + 1) + 'exclude "relationship.tag==M2M"')
            print(indent(level + 1) + 'exclude "relationship.tag==A2M"')
        if not layout:
            print(indent(level + 1) + AUTO_LAYOUT)
        print(indent(level) + '}')
    else:
        print(indent(level) + '// skip view for empty module ' + ref_container(system, module))


def merge_list(input_list, add_list):
    ret = input_list
    for e in add_list:
        if e not in ret:
            ret.append(e)
    return ret


def compute_system_deps(system, system_data):
    # Systems and Actors
    # from dependencies as API,UI providers, MSG consumers
    ret = []
    modules = system_data.get('modules')
    for m in modules.keys():
        module_data = modules[m]
        deps = module_data.get('deps')
        for d in deps:
            rsys = d.get('system')
            sys_id = identifier(archdsl.SYSTEM, rsys)
            # rmod = d.get('module')
            # mod_id = ref_container(rsys, rmod)
            if rsys != system and sys_id not in ret:
                ret.append(sys_id)
        interfaces = module_data.get('interfaces')
        for interface in interfaces:
            interface_data = interfaces[interface]
            interface_type = interface_data.get('type')
            if interface_type == archdsl.MSG:
                for i in interface_data.get('index'):
                    if 'actor' in i.keys():
                        act = i.get('actor')
                        act_id = identifier(archdsl.ACTOR, act)
                        if act_id not in ret:
                            ret.append(act_id)
                    if 'module' in i.keys():
                        rsys = i.get('system')
                        sys_id = identifier(archdsl.SYSTEM, rsys)
                        # rmod = i.get('module')
                        # mod_id = ref_container(rsys,rmod)
                        if rsys != system and sys_id not in ret:
                            ret.append(sys_id)
    return ret


def compute_M2M_providers(module_data):
    ret = []
    deps = module_data.get('deps')
    for d in deps:
        rsys = d.get('system')
        rmod = d.get('module')
        mod_id = ref_container(rsys, rmod)
        if mod_id not in ret:
            ret.append(mod_id)
    return ret


def compute_M2M_consumers(module_data):
    ret = []
    interfaces = module_data.get('interfaces')
    for interface in interfaces.keys():
        for i in interfaces[interface].get('index'):
            if 'module' in i.keys():
                rsys = i.get('system')
                rmod = i.get('module')
                mod_id = ref_container(rsys, rmod)
                if mod_id not in ret:
                    ret.append(mod_id)
    return ret


def compute_M2I_providers(module, module_data):
    ret = []
    deps = module_data.get('deps')
    for d in deps:
        rtype = d.get('type')
        rsys = d.get('system')
        rmod = d.get('module')
        rint = d.get('interface')
        int_id = ref_component(rsys, rmod, identifier(rtype, rint))
        if rmod != module and int_id not in ret:
            ret.append(int_id)
    return ret


def compute_M2I_consumers(module, module_data, systems):
    ret = []
    # locate internal service with the interface as inband/outband ref from index
    interfaces = module_data.get('interfaces')
    for interface in interfaces.keys():
        for i in interfaces[interface].get('index'):
            if 'module' in i.keys():
                rsys = i.get('system')
                rmod = i.get('module')
                services = systems[rsys].get('modules')[rmod].get('services')
                for s in services.keys():
                    for ref in services[s].get('inband'):
                        if ref.get('module') == module and ref.get('interface') == interface:
                            int_id = ref_component(rsys, rmod, identifier(archdsl.SERVICE, s))
                            if int_id not in ret:
                                ret.append(int_id)
                    for ref in services[s].get('outband'):
                        if ref.get('module') == module and ref.get('interface') == interface:
                            int_id = ref_component(rsys, rmod, identifier(archdsl.SERVICE, s))
                            if int_id not in ret:
                                ret.append(int_id)
    return ret


def empty_module(module_data):
    interfaces = module_data.get('interfaces')
    services = module_data.get('services')
    return len(interfaces.keys()) + len(services.keys()) == 0


def print_module_view(level, module, input_model, layout):
    systems = input_model.get('systems')
    for system in systems.keys():
        system_data = systems[system]
        modules = system_data.get('modules')
        if module in modules.keys():
            print_module_view_shared(level, systems, system, module, modules[module], layout, True)


def print_close(level):
    print(indent(level) + '}')


# format to C4/Structurizr

def print_actor(level, actor, data):
    kind = data.get('kind')
    print(indent(level)
          + identifier(archdsl.ACTOR, actor)
          + ' = ' + kind + ' "' + actor + '" {')


def print_system(level, system):
    print(indent(level)
          + identifier(archdsl.SYSTEM, system)
          + ' = ' + C4[archdsl.SYSTEM] + ' "' + system + '" {')


def print_module(level, module, data):
    kind = data.get('kind')
    info = data.get('description')
    team = data.get('team')
    if info is None:
        info = ""
    if team is not None:
        info = '(' + team + ')\\n' + info
    print(indent(level)
          + identifier(archdsl.MODULE, module)
          + ' = ' + C4[archdsl.MODULE] + ' "' + module + '" "' + info + '" {')
    print(indent(level + 1) + 'tags "' + kind.lower() + '"')


def print_interface(level, interface, data):
    interface_type = data.get('type')
    print(indent(level)
          + identifier(interface_type, interface)
          + ' = ' + C4[interface_type] + ' "' + interface + '" {')
    # if interface_type == archdsl.MSG:
    #    print(indent(level + 1) + 'url ' + async_url(interface) + '')
    print(indent(level + 1) + 'tags "' + interface_type + '"')


def print_service(level, service, data):
    kind = data.get('kind')
    info = data.get('description')
    if info is not None:
        print(indent(level)
              + identifier(archdsl.SERVICE, service)
              + ' = ' + kind + ' "' + service + '" "' + info + '" {')
    else:
        print(indent(level)
              + identifier(archdsl.SERVICE, service)
              + ' = ' + kind + ' "' + service + '" {')


def print_group(level, group):
    print(indent(level) + 'group "' + group + '" {')


# tagged relationships
# (A) actor
# (S) system
# (M) module
# (I) interface or internal service

def print_actor_deps(level, actor, rtype, rsys, rmod, rint):
    source = identifier(archdsl.ACTOR, actor)
    target = ref_component(rsys, rmod, identifier(rtype, rint))
    if rtype == archdsl.MSG:
        print(indent(level) + target + ' --USES-> ' + source + ' {')
        print(indent(level + 1) + 'tags "I2A"')
    else:
        print(indent(level) + source + ' --USES-> ' + target + ' {')
        print(indent(level + 1) + 'tags "A2I"')
    print(indent(level) + '}')


def print_module_deps(level, system, module, rtype, rsys, rmod, rint):
    source = ref_container(system, module)
    target = ref_component(rsys, rmod, identifier(rtype, rint))
    if rtype == archdsl.MSG:
        print(indent(level) + target + ' --USES-> ' + source + ' {')
        print(indent(level + 1) + 'tags "I2M"')
        print(indent(level) + '}')
    else:
        print(indent(level) + source + ' --USES-> ' + target + ' {')
        print(indent(level + 1) + 'tags "M2I"')
        print(indent(level) + '}')


def print_actor_implied_deps(level, actor, deps_A2S, deps_A2M):
    source = identifier(archdsl.ACTOR, actor)
    for sys_id in deps_A2S:
        print(indent(level) + source + ' --USES-> ' + sys_id + ' {')
        print(indent(level + 1) + 'tags "A2S"')
        print(indent(level) + '}')
    for mod_id in deps_A2M:
        print(indent(level) + source + ' --USES-> ' + mod_id + ' {')
        print(indent(level + 1) + 'tags "A2M"')
        print(indent(level) + '}')


def print_system_implied_deps(level, system, deps_S2S):
    source = identifier(archdsl.SYSTEM, system)
    for sys_id in deps_S2S:
        print(indent(level) + source + ' --USES-> ' + sys_id + ' {')
        print(indent(level + 1) + 'tags "S2S"')
        print(indent(level) + '}')


def print_module_implied_deps(level, system, module, deps_M2M, deps_M2S, index_S2M):
    source = ref_container(system, module)
    for mod_id in deps_M2M:
        print(indent(level) + source + ' --USES-> ' + mod_id + ' {')
        print(indent(level + 1) + 'tags "M2M"')
        print(indent(level) + '}')
    for sys_id in deps_M2S:
        print(indent(level) + source + ' --USES-> ' + sys_id + ' {')
        print(indent(level + 1) + 'tags "M2S"')
        print(indent(level) + '}')
    for sys_id in index_S2M:
        print(indent(level) + sys_id + ' --USES-> ' + source + ' {')
        print(indent(level + 1) + 'tags "S2M"')
        print(indent(level) + '}')


def print_service_implied_deps(level, system, module, service, inband_M2I, outband_M2I):
    service = ref_component(system, module, identifier(archdsl.SERVICE, service))
    for mod_id in inband_M2I:
        print(indent(level) + mod_id + ' --USES-> ' + service + ' {')
        print(indent(level + 1) + 'tags "M2I,inband"')

        print(indent(level) + '}')
    for mod_id in outband_M2I:
        print(indent(level) + service + ' --USES-> ' + mod_id + ' {')
        print(indent(level + 1) + 'tags "I2M,outband"')
        print(indent(level) + '}')


def print_interface_implied_deps(level, system, module, interface_type, interface_name, direct_I2M):
    interface = ref_component(system, module, identifier(interface_type, interface_name))
    for mod_id in direct_I2M:
        print(indent(level) + interface + ' --USES-> ' + mod_id + ' {')
        print(indent(level + 1) + 'tags "I2M,direct,' + interface_type + '"')
        print(indent(level) + '}')


def print_local(level, system, module, service, srv, info):
    source = ref_component(system, module, identifier(archdsl.SERVICE, service))
    target = ref_component(system, module, identifier(archdsl.SERVICE, srv))
    print(indent(level) + source + ' --USES-> ' + target + ' "' + str(info) + '" {')
    print(indent(level + 1) + 'tags "I2I,local"')
    print(indent(level) + '}')


def print_inband(level, system, module, service, rtype, rsys, rmod, rint, info):
    source = ref_component(rsys, rmod, identifier(rtype, rint))
    target = ref_component(system, module, identifier(archdsl.SERVICE, service))
    print(indent(level) + source + ' --USES-> ' + target + ' "' + str(info) + '" {')
    print(indent(level + 1) + 'tags "I2I,inband,' + rtype + '"')
    print(indent(level) + '}')


def print_outband(level, system, module, service, rtype, rsys, rmod, rint, info):
    source = ref_component(system, module, identifier(archdsl.SERVICE, service))
    target = ref_component(rsys, rmod, identifier(rtype, rint))
    print(indent(level) + source + ' --USES-> ' + target + ' "' + str(info) + '" {')
    print(indent(level + 1) + 'tags "I2I,outband,' + rtype + '"')
    print(indent(level) + '}')


def print_direct(level, system, module, interface, rtype, rsys, rmod, rint, info):
    source = ref_component(system, module, identifier(archdsl.UI, interface))
    target = ref_component(rsys, rmod, identifier(rtype, rint))
    print(indent(level) + source + ' --USES-> ' + target + ' "' + str(info) + '" {')
    print(indent(level + 1) + 'tags "I2I,direct,' + rtype + '"')

    print(indent(level) + '}')


# main
#########

arch = archdsl.ArchLandscape(FILENAME)
try:
    arch.check()
    export2c4(arch)
except archdsl.ArchException:
    sys.exit(1)
