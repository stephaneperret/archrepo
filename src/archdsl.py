# !python
#
# Check DSL architecture landscape consistency
#   raise error or return a dictionary db
#

import sys
import os.path
import yaml

# global class
ACTOR = 'actor'
DOMAIN = 'domain'
MODULE = 'module'
SERVICE = 'service'
API = 'api'
UI = 'ui'
MSG = 'msg'

# architecture placeholder
PLACEHOLDER_KIND = 'VOID'
PLACEHOLDER_NAME = 'internal'
PLACEHOLDER_DESCRIPTION = 'placeholder for module architecture'

# all supported actors kind
SUPPORTED_ACTORS = ['PERSON', 'MACHINE']

# all supported modules kind
SUPPORTED_MODULES = ['INGESTION', 'CORE', 'APP', 'DATA']

# all module kind supporting internal architecture
SUPPORTED_ARCHITECTURE = ['INGESTION', 'CORE', 'APP']

# all supported services kind in module internal architecture
SUPPORTED_SERVICES = [PLACEHOLDER_KIND, 'PROCESS', 'STORAGE', 'QUEUE']


class ArchException(Exception):
    pass


class ArchLandscape:

    def __init__(self, filename):
        self.__context_function = None
        self.__context_service = None
        self.__context_module = None
        self.__context_domain = None
        self.__context_actor = None
        self.__deps = None
        self.__interface = None
        self.__placeholders = None
        self.__index = None
        self.__db = None
        self.__ready = False
        self.filename = filename
        self.path = os.path.dirname(self.filename)
        if self.path != "":
            self.path += '/'

    def get_model(self):
        if not self.__ready:
            raise ArchException("Architecture DSL not checked")
        return self.__db

    def check(self):

        # reset internal state
        self.__index = {}
        self.__interface = {}
        self.__placeholders = []
        self.__deps = []

        self.__db = {}
        self.__ready = False

        # reset error context
        self.__context_actor = None
        self.__context_domain = None
        self.__context_module = None
        self.__context_service = None
        self.__context_function = 'landscape'

        # read actors and domains in landscape
        yaml_landscape = self.__load_yaml(self.filename)
        landscape = yaml_landscape.get('landscape').get('title')
        yaml_domains = yaml_landscape.get('landscape').get('domains')
        yaml_actors = yaml_landscape.get('landscape').get('actors')

        self.__db = dict(landscape=landscape, actors=dict(), domains=dict())
        for elt in yaml_domains:
            if 'import' in elt.keys():
                prefix = elt.get('import')
                yaml_domain = self.__load_yaml(self.path + prefix + '.yml')
                self.__add_domain(yaml_domain.get('domain'), prefix.split('/'))
            if 'domain' in elt.keys():
                self.__add_domain(elt.get('domain'), [])
        for elt in yaml_actors:
            if 'import' in elt.keys():
                prefix = elt.get('import')
                yaml_actor = self.__load_yaml(self.path + prefix + '.yml')
                self.__add_actor(yaml_actor.get('actor'), prefix.split('/'))
            if 'actor' in elt.keys():
                self.__add_actor(elt.get('actor'), [])
        self.__add_deps()
        self.__manage_placeholders()
        self.__check_consistency()
        self.__add_indexes()

        # disable error context
        self.__context_actor = None
        self.__context_domain = None
        self.__context_module = None
        self.__context_service = None
        self.__context_function = 'model'

        self.__ready = True

    def __raise_error(self, msg):
        print("\nError in " + str(self.__context_function) + " - " + msg, file=sys.stderr)
        if self.__context_actor is not None:
            print("\tActor " + str(self.__context_actor), file=sys.stderr)
        if self.__context_domain is not None:
            print("\tdomain " + str(self.__context_domain), file=sys.stderr)
        if self.__context_module is not None:
            print("\tModule " + str(self.__context_module), file=sys.stderr)
        if self.__context_service is not None:
            print("\tService " + str(self.__context_service), file=sys.stderr)
        # sys.exit(1)
        raise ArchException("Architecture DSL error")

    @staticmethod
    def __is_correct_identifier(name):
        for char in name:
            if not char.isalpha() and not char.isdigit() and char != '.' and char != '-' and char != '_':
                return False
        return True

    @staticmethod
    def __is_pascal_case(name):
        for char in name:
            if not char.isalpha() and not char.isdigit():
                return False
        if len(name) > 1 and not name[0].isupper():
            return False
        return True

    @staticmethod
    def __is_camel_case(name):
        for char in name:
            if not char.isalpha() and not char.isdigit():
                return False
        if len(name) > 1 and name[0].isupper():
            return False
        return True

    @staticmethod
    def __is_kebab_case(name):
        for char in name:
            if char.isupper():
                return False
            if not char.isalpha() and not char.isdigit() and char != '-':
                return False
        if len(name) > 1 and name[0] == '-':
            return False
        return True

    @staticmethod
    def __split_flow(flow):
        t = flow.split(' ')
        if len(t) == 3:
            link = t[1]
            if link == '->':
                return t[0], t[2], ''
            if link == '<-':
                return t[2], t[0], ''
        if len(t) > 4 and t[3] == '|':
            link = t[1]
            info = ' '.join(t[4:])
            if link == '->':
                return t[0], t[2], info
            if link == '<-':
                return t[2], t[0], info
        return None, None, None

    def __is_dot_list_of_camel_case(self, name):
        id_list = name.split('.')
        if len(id_list) == 0:
            return False
        for elt in id_list:
            if not self.__is_camel_case(elt):
                return False
        return True

    def __load_yaml(self, filename):
        try:
            with open(filename, 'r') as f:
                return yaml.load(f, Loader=yaml.SafeLoader)
        except yaml.YAMLError as error:
            info = ''
            if hasattr(error, 'problem_mark'):
                info += "\n\t" + str(error.problem_mark)
            self.__raise_error("parsing error: " + filename + info)
        except FileNotFoundError:
            self.__raise_error("file not found: " + filename)

    def __check_keys(self, keys, mandatory, optional):
        for k in keys:
            if k not in mandatory and k not in optional:
                self.__raise_error('key not allowed: ' + k)
        for k in mandatory:
            if k not in keys:
                self.__raise_error('mandatory key is missing: ' + k)

    def __check_kind(self, kind, allowed):
        if kind not in allowed:
            self.__raise_error('kind is not in allowed values: ' + kind)

    def __check_architecture(self, kind, allowed):
        if kind not in allowed:
            self.__raise_error('architecture is not allowed for ' + kind + ' modules')

    def __check_identifier(self, kind, name):
        if kind is DOMAIN and not self.__is_pascal_case(name):
            self.__raise_error('incorrect PascalCase identifier for domain: ' + name)
        if kind is MODULE and not self.__is_kebab_case(name):
            self.__raise_error('incorrect kebab-case identifier for module: ' + name)
        if kind in [MSG, API, UI] and not self.__is_dot_list_of_camel_case(name):
            self.__raise_error('incorrect camelCase identifiers dot list for interface: ' + name)
        if not self.__is_correct_identifier(name):
            self.__raise_error('incorrect identifier for ' + kind + ': ' + name)
        return name

    def __check_reference(self, name):
        t = name.split('/')
        if len(t) != 2:
            self.__raise_error('module+interface reference expected, got: ' + name)
        module = t[0]
        interface = t[1]
        if not self.__is_correct_identifier(module):
            self.__raise_error('incorrect module identifier in reference: ' + module)
        if not self.__is_correct_identifier(interface):
            self.__raise_error('incorrect interface identifier in reference: ' + interface)
        return module, interface

    def __add_domain(self, yaml_dom, prefix):
        self.__check_keys(yaml_dom.keys(), ['name', 'includes'], ['external'])
        self.__context_function = "domain"
        self.__context_actor = None
        self.__context_domain = domain = yaml_dom.get('name')
        self.__check_identifier(DOMAIN, domain)
        # register domain
        if domain in self.__db.get('domains').keys():
            self.__raise_error('domain already defined: ' + domain)
        domain_data = dict(prefix=prefix, modules=dict())
        self.__db.get('domains')[domain] = domain_data
        # self.index modules and gather dependencies
        modules = yaml_dom.get('includes')
        if modules is not None:
            for m in modules:
                self.__context_module = None
                self.__context_service = None
                self.__check_keys(m.keys(), [], ['module'])
                yaml_module = m.get('module')
                self.__check_keys(yaml_module.keys(), ['name', 'kind'],
                                  ['provides', 'uses', 'architecture', 'team', 'description'])
                self.__context_function = "module"
                self.__context_module = module = yaml_module.get('name')
                self.__check_identifier(MODULE, module)
                kind = yaml_module.get('kind')
                self.__check_kind(kind, SUPPORTED_MODULES)
                team = yaml_module.get('team')
                description = yaml_module.get('description')
                # register module
                if module in self.__index:
                    self.__raise_error('module already defined: ' + module)
                module_data = dict(kind=kind,
                                   services=dict(),
                                   interfaces=dict(),
                                   deps=[],
                                   team=team,
                                   description=description)
                domain_data.get('modules')[module] = module_data
                self.__index[module] = domain
                # add provides
                if 'provides' in yaml_module.keys():
                    provides = yaml_module.get('provides')
                    self.__context_function = 'module/provides'
                    if provides is not None:
                        for d in provides:
                            if d is None:
                                self.__raise_error('empty item in provides: ' + module)
                            self.__check_keys(d.keys(), [], ['api', 'msg', 'ui'])
                            if 'api' in d.keys():
                                api = d.get('api')
                                self.__check_identifier(API, api)
                                # register api
                                module_data.get('interfaces')[api] = dict(type=API, index=[], ref='')
                                self.__interface[module + '/' + api] = API
                            if 'msg' in d.keys():
                                msg = d.get('msg')
                                self.__check_identifier(MSG, msg)
                                # register msg
                                module_data.get('interfaces')[msg] = dict(type=MSG, index=[], ref='')
                                self.__interface[module + '/' + msg] = MSG
                            if 'ui' in d.keys():
                                ui = d.get('ui')
                                self.__check_identifier(UI, ui)
                                # register ui
                                module_data.get('interfaces')[ui] = dict(type=UI, index=[], ref='')
                                self.__interface[module + '/' + ui] = UI
                # import and add architecture
                if 'architecture' in yaml_module.keys():
                    self.__check_architecture(kind, SUPPORTED_ARCHITECTURE)
                    arch = yaml_module.get('architecture')
                    yaml_architecture = self.__load_yaml(self.path + arch + '.yml')
                    self.__add_architecture(module, yaml_architecture.get('architecture'))
                else:
                    self.__add_placehoder(module)
                # gather dependencies
                if 'uses' in yaml_module.keys():
                    uses = yaml_module.get('uses')
                    self.__context_function = 'module/uses'
                    if uses is not None:
                        for d in uses:
                            if d is None:
                                self.__raise_error('empty item in uses: ' + module)
                            self.__check_keys(d.keys(), [], ['api', 'msg', 'ui'])
                            if 'api' in d.keys():
                                api = d.get('api')
                                m, i = self.__check_reference(api)
                                self.__deps.append({'module': module, 'rtype': API, 'rmod': m, 'rint': i})
                            if 'msg' in d.keys():
                                msg = d.get('msg')
                                m, i = self.__check_reference(msg)
                                self.__deps.append({'module': module, 'rtype': MSG, 'rmod': m, 'rint': i})
                            if 'ui' in d.keys():
                                ui = d.get('ui')
                                m, i = self.__check_reference(ui)
                                self.__deps.append({'module': module, 'rtype': UI, 'rmod': m, 'rint': i})

    def __add_placehoder(self, module):
        domain_data = self.__db.get('domains')[self.__index[module]]
        module_data = domain_data.get('modules')[module]
        service_data = dict(kind=PLACEHOLDER_KIND,
                            inbound=[],
                            local=[],
                            outbound=[],
                            description=PLACEHOLDER_DESCRIPTION)
        module_data.get('services')[PLACEHOLDER_NAME] = service_data
        self.__placeholders.append(module)

    def __add_architecture(self, module, yaml_arch):
        self.__check_keys(yaml_arch.keys(), ['services', 'flows'], [])
        local = []
        domain_data = self.__db.get('domains')[self.__index[module]]
        module_data = domain_data.get('modules')[module]
        if 'services' in yaml_arch.keys():
            services = yaml_arch.get('services')
            self.__context_function = "module/services"
            self.__context_service = None
            if services is not None:
                for d in services:
                    if d is None:
                        self.__raise_error('empty item in services: ' + module)
                    self.__check_keys(d.keys(), [], ['service'])
                    yaml_service = d.get('service')
                    self.__check_keys(yaml_service.keys(), ['name', 'kind'], ['description'])
                    service = yaml_service.get('name')
                    self.__check_identifier(SERVICE, service)
                    self.__context_service = service
                    kind = yaml_service.get('kind')
                    self.__check_kind(kind, SUPPORTED_SERVICES)
                    description = yaml_service.get('description')
                    local.append(service)
                    # register service
                    if service in module_data.get('services').keys():
                        self.__raise_error('service already defined: ' + service)
                    service_data = dict(kind=kind,
                                        inbound=[],
                                        local=[],
                                        outbound=[],
                                        description=description)
                    module_data.get('services')[service] = service_data
        # add flows
        self.__context_service = None
        if 'flows' in yaml_arch.keys():
            flows = yaml_arch.get('flows')
            self.__context_function = "module/flows"
            if flows is not None:
                for d in flows:
                    if d is None:
                        self.__raise_error('empty item in flows: ' + module)
                    self.__check_keys(d.keys(), [], ['flow'])
                    flow = d.get('flow')
                    start, end, info = self.__split_flow(flow)
                    if start:
                        self.__add_flow(module, local, start, end, info)
                    else:
                        self.__raise_error('invalid flow format: ' + flow)

    def __add_flow(self, module, local, start, end, info):
        if start in local:
            if end in local:
                # local link
                self.__check_identifier(SERVICE, start)
                self.__check_identifier(SERVICE, end)
                self.__deps.append({'service': start, 'in': module, 'link': 'LOCAL', 'to': end, 'info': info})
            else:
                # out link
                self.__check_identifier(SERVICE, start)
                self.__check_reference(end)
                self.__deps.append({'service': start, 'in': module, 'link': 'OUT', 'to': end, 'info': info})
        else:
            if end in local:
                # in link
                self.__check_reference(start)
                self.__check_identifier(SERVICE, end)
                self.__deps.append({'service': start, 'in': module, 'link': 'IN', 'to': end, 'info': info})
            else:
                # ref 2 ref link
                # wrong local service will be raised as bad reference
                self.__check_reference(start)
                self.__check_reference(end)
                self.__raise_error('direct reference from interfaces : ' + start + ', ' + end)

    def __add_actor(self, yaml_act, prefix):
        self.__check_keys(yaml_act.keys(), ['name', 'kind'], ['uses'])
        self.__context_function = 'actor'
        self.__context_actor = actor = yaml_act.get('name')
        self.__context_domain = None
        self.__context_module = None
        self.__context_service = None
        kind = yaml_act.get('kind')
        self.__check_kind(kind, SUPPORTED_ACTORS)
        # register actor
        if actor in self.__db.get('actors').keys():
            self.__raise_error('actor already defined: ' + actor)
        actor_data = dict(prefix=prefix, deps=[], kind=kind)
        self.__db.get('actors')[actor] = actor_data
        if 'uses' in yaml_act.keys():
            uses = yaml_act.get('uses')
            self.__context_function = 'actor/uses'
            if uses is not None:
                for d in uses:
                    if d is None:
                        self.__raise_error('empty item in uses')
                    self.__check_keys(d.keys(), [], ['api', 'msg', 'ui'])
                    if 'api' in d.keys():
                        api = d.get('api')
                        m, i = self.__check_reference(api)
                        if kind == 'PERSON':
                            self.__raise_error('person can not use API interfaces : ' + i)
                        self.__deps.append({'actor': actor, 'rtype': API, 'rmod': m, 'rint': i})
                    if 'msg' in d.keys():
                        msg = d.get('msg')
                        m, i = self.__check_reference(msg)
                        self.__deps.append({'actor': actor, 'rtype': MSG, 'rmod': m, 'rint': i})
                    if 'ui' in d.keys():
                        ui = d.get('ui')
                        m, i = self.__check_reference(ui)
                        if kind == 'MACHINE':
                            self.__raise_error('machine can not use UI interfaces : ' + i)
                        self.__deps.append({'actor': actor, 'rtype': UI, 'rmod': m, 'rint': i})

    def __check_reference_is_correct(self, rtype, rmod, rint):
        if rmod not in self.__index.keys():
            self.__raise_error('unknown module: ' + rmod)
        domain_data = self.__db.get('domains')[self.__index[rmod]]
        module_data = domain_data.get('modules')[rmod]
        if rint not in module_data.get('interfaces').keys():
            self.__raise_error(rtype + ' not provided by module ' + rmod + ': ' + rint)

    def __check_interface_exists(self, interface):
        if interface not in self.__interface:
            self.__raise_error('unknown interface: ' + interface)
        return self.__interface[interface]

    def __check_service_exists(self, mod, srv):
        if mod not in self.__index.keys():
            self.__raise_error('unknown module: ' + mod)
        domain_data = self.__db.get('domains')[self.__index[mod]]
        module_data = domain_data.get('modules')[mod]
        if srv not in module_data.get('services').keys():
            self.__raise_error('service not provided by module' + mod + ': ' + srv)

    def __add_deps(self):
        for d in self.__deps:
            self.__context_actor = None
            self.__context_domain = None
            self.__context_module = None
            self.__context_service = None
            if 'module' in d.keys():
                self.__context_function = 'module/uses'
                self.__context_module = module = d.get('module')
                domain_data = self.__db.get('domains')[self.__index[module]]
                module_data = domain_data.get('modules')[module]
                rtype = d.get('rtype')
                rmod = d.get('rmod')
                rint = d.get('rint')
                self.__check_reference_is_correct(rtype, rmod, rint)
                rdom = self.__index[rmod]
                module_data.get('deps').append(dict(type=rtype, domain=rdom, module=rmod, interface=rint))
            if 'actor' in d.keys():
                self.__context_function = 'actor/uses'
                self.__context_actor = actor = d.get('actor')
                actor_data = self.__db.get('actors')[actor]
                rtype = d.get('rtype')
                rmod = d.get('rmod')
                rint = d.get('rint')
                self.__check_reference_is_correct(rtype, rmod, rint)
                rdom = self.__index[rmod]
                actor_data.get('deps').append(dict(type=rtype, domain=rdom, module=rmod, interface=rint))
            if 'service' in d.keys():
                self.__context_function = 'module/flows'
                self.__context_module = module = d.get('in')
                self.__context_domain = domain = self.__index[module]
                domain_data = self.__db.get('domains')[domain]
                module_data = domain_data.get('modules')[module]
                service = d.get('service')
                link = d.get('link')
                to = d.get('to')
                description = d.get('info')
                if link == 'LOCAL':
                    self.__check_service_exists(module, to)
                    service_data = module_data.get('services')[service]
                    service_data.get('local').append(
                        dict(service=to, description=description))
                if link == 'IN':
                    rtype = self.__check_interface_exists(service)
                    rmod, rint = self.__check_reference(service)
                    rdom = self.__index[rmod]
                    # print(module, 'IN', rdom, rmod, rint, rtype)
                    if rtype != MSG and rmod != module:
                        self.__raise_error('inbound reference to ' + rtype + ' not provided by module: ' + service)
                    if rtype == MSG and rmod == module:
                        self.__raise_error('inbound reference to ' + rtype + ' provided by module: ' + service)
                    service_data = module_data.get('services')[to]
                    service_data.get('inbound').append(
                        dict(type=rtype, domain=rdom, module=rmod, interface=rint, description=description))
                if link == 'OUT':
                    rtype = self.__check_interface_exists(to)
                    rmod, rint = self.__check_reference(to)
                    rdom = self.__index[rmod]
                    # print(module, 'OUT', rdom, rmod, rint, rtype)
                    if rtype != MSG and rmod == module:
                        self.__raise_error('outbound reference to ' + rtype + ' provided by module: ' + to)
                    if rtype == MSG and rmod != module:
                        self.__raise_error('outbound reference to ' + rtype + ' not provided by module: ' + to)
                    service_data = module_data.get('services')[service]
                    service_data.get('outbound').append(
                        dict(type=rtype, domain=rdom, module=rmod, interface=rint, description=description))

    def __manage_placeholders(self):
        # connect provides and uses to internal service
        for module in self.__placeholders:
            domain = self.__index[module]
            module_data = self.__db.get('domains')[domain].get('modules')[module]
            service_data = module_data.get('services')[PLACEHOLDER_NAME]
            deps = module_data.get('deps')
            for d in deps:
                rtype = d.get('type')
                rdom = d.get('domain')
                rmod = d.get('module')
                rint = d.get('interface')
                ref = dict(type=rtype, domain=rdom, module=rmod, interface=rint, description='')
                if rtype == MSG:
                    service_data.get('inbound').append(ref)
                else:
                    service_data.get('outbound').append(ref)
            interfaces = module_data.get('interfaces')
            for interface in interfaces.keys():
                interface_data = interfaces[interface]
                interface_type = interface_data.get('type')
                ref = dict(type=interface_type, domain=domain, module=module, interface=interface, description='')
                if interface_type == MSG:
                    service_data.get('outbound').append(ref)
                else:
                    service_data.get('inbound').append(ref)

    def __check_consistency(self):
        # make sure all inbound/outbound interfaces used by services
        # are properly defined in module dependencies
        # - inbound for MSG (receive from other module)
        # - outbound for API and UI (call to other module)
        self.__context_actor = None
        domains = self.__db.get('domains')
        for domain in domains.keys():
            self.__context_domain = domain
            domain_data = domains[domain]
            modules = domain_data.get('modules')
            for module in modules.keys():
                self.__context_module = module
                module_data = modules[module]
                deps = module_data.get('deps')
                services = module_data.get('services')
                for service in services.keys():
                    self.__context_service = service
                    service_data = services[service]
                    self.__context_function = 'module/architecture'
                    inbound = service_data.get('inbound')
                    outbound = service_data.get('outbound')
                    self.__check_dependencies(API, outbound, deps)
                    self.__check_dependencies(UI, outbound, deps)
                    self.__check_dependencies(MSG, inbound, deps)
        return self.__db

    def __check_dependencies(self, type_filter, in_out, deps):
        for e in in_out:
            rtype = e.get('type')
            if rtype != type_filter:
                continue
            rdom = e.get('domain')
            rmod = e.get('module')
            rint = e.get('interface')
            found = False
            for d in deps:
                ddom = d.get('domain')
                dmod = d.get('module')
                dint = d.get('interface')
                if rdom == ddom and rmod == dmod and rint == dint:
                    found = True
                    break
            if not found:
                self.__raise_error('reference to ' + rtype
                                   + ' interface not declared at module level: '
                                   + rmod + '/' + rint)

    def __add_actor_to_index(self, actor, ddom, dmod, dint):
        index = self.__db.get('domains')[ddom].get('modules')[dmod].get('interfaces')[dint].get('index')
        for i in index:
            if i.get('actor') == actor:
                return
        index.append(dict(actor=actor))

    def __add_module_to_index(self, domain, module, ddom, dmod, dint):
        index = self.__db.get('domains')[ddom].get('modules')[dmod].get('interfaces')[dint].get('index')
        for i in index:
            if i.get('domain') == domain and i.get('module') == module:
                return
        index.append(dict(domain=domain, module=module))

    def __add_indexes(self):
        # build index for each module interface
        actors = self.__db.get('actors')
        for actor in actors.keys():
            actor_data = actors[actor]
            deps = actor_data.get('deps')
            for d in deps:
                self.__add_actor_to_index(actor, d.get('domain'), d.get('module'), d.get('interface'))
        domains = self.__db.get('domains')
        for domain in domains.keys():
            domain_data = domains[domain]
            modules = domain_data.get('modules')
            for module in modules.keys():
                module_data = modules[module]
                deps = module_data.get('deps')
                for d in deps:
                    self.__add_module_to_index(domain, module, d.get('domain'), d.get('module'), d.get('interface'))

    def get_interfaces_identifier(self):
        if not self.__ready:
            raise ArchException("architecture DSL not checked")
        ret = []
        domains = self.__db.get('domains')
        for domain in domains.keys():
            domain_data = domains[domain]
            modules = domain_data.get('modules')
            for module in modules.keys():
                module_data = modules[module]
                interfaces = module_data.get('interfaces')
                for interface in interfaces:
                    if interface not in ret:
                        ret.append(interface)
        ret.sort()
        return ret

    def get_all_interfaces(self, public_only=False):
        if not self.__ready:
            raise ArchException("architecture DSL not checked")
        ret = []
        if public_only:
            actors = self.__db.get('actors')
            for actor in actors.keys():
                actor_data = actors[actor]
                deps = actor_data.get('deps')
                for d in deps:
                    elt = self.format_interface(d.get('type'), d.get('module'), d.get('interface'))
                    if elt not in ret:
                        ret.append(elt)
        else:
            domains = self.__db.get('domains')
            for domain in domains.keys():
                domain_data = domains[domain]
                modules = domain_data.get('modules')
                for module in modules.keys():
                    module_data = modules[module]
                    interfaces = module_data.get('interfaces')
                    for interface in interfaces:
                        interface_data = interfaces[interface]
                        ret.append(self.format_interface(interface_data.get('type'), module, interface))
        return ret

    def build_dependencies(self, interface_name):
        if not self.__ready:
            raise ArchException("architecture DSL not checked")
        actors = self.__db.get('actors')
        domains = self.__db.get('domains')
        ret = {}
        # find all interface providers
        for domain in domains.keys():
            domain_data = domains[domain]
            modules = domain_data.get('modules')
            providers = {}
            for module in modules.keys():
                module_data = modules[module]
                interfaces = module_data.get('interfaces')
                if interface_name in interfaces.keys():
                    providers[module] = []
            if len(providers) > 0:
                ret[domain] = providers
        # add all consumers
        for actor in actors.keys():
            actor_data = actors[actor]
            deps = actor_data.get('deps')
            for d in deps:
                if d.get('interface') == interface_name:
                    rtype = d.get('type')
                    rdom = d.get('domain')
                    rmod = d.get('module')
                    ret[rdom][rmod].append(dict(actor=actor, type=rtype))
        for domain in domains.keys():
            domain_data = domains[domain]
            modules = domain_data.get('modules')
            for module in modules.keys():
                module_data = modules[module]
                deps = module_data.get('deps')
                for d in deps:
                    if d.get('interface') == interface_name:
                        rtype = d.get('type')
                        rdom = d.get('domain')
                        rmod = d.get('module')
                        ret[rdom][rmod].append(dict(domain=domain, module=module, type=rtype))
        return ret

    @staticmethod
    def format_actor(a):
        return a

    @staticmethod
    def format_domain(s):
        return s

    @staticmethod
    def format_module(s, m):
        return s + '.' + m

    @staticmethod
    def format_interface(t, m, i):
        return t + ':' + m + '/' + i

    @staticmethod
    def format_reference(i,r):
        return i +' -> ' + r

    def build_actors(self):
        if not self.__ready:
            raise ArchException("architecture DSL not checked")
        ret = []
        actors = self.__db.get('actors')
        for actor in actors.keys():
            ret.append(self.format_actor(actor))
        return ret

    def build_domains(self):
        if not self.__ready:
            raise ArchException("architecture DSL not checked")
        ret = []
        domains = self.__db.get('domains')
        for domain in domains.keys():
            ret.append(self.format_domain(domain))
        return ret

    def build_modules(self):
        if not self.__ready:
            raise ArchException("architecture DSL not checked")
        ret = []
        domains = self.__db.get('domains')
        for domain in domains.keys():
            domain_data = domains[domain]
            for module in domain_data.get('modules').keys():
                ret.append(self.format_module(domain, module))
        return ret

    def build_interfaces(self):
        if not self.__ready:
            raise ArchException("architecture DSL not checked")
        ret = []
        domains = self.__db.get('domains')
        for domain in domains.keys():
            domain_data = domains[domain]
            modules = domain_data.get('modules')
            for module in modules.keys():
                module_data = modules[module]
                interfaces = module_data.get('interfaces')
                for interface in interfaces:
                    interface_data = interfaces[interface]
                    ret.append(self.format_interface(interface_data.get('type'), module, interface))
        return ret

    def build_references(self):
        if not self.__ready:
            raise ArchException("architecture DSL not checked")
        ret = []
        actors = self.__db.get('actors')
        for actor in actors.keys():
            actor_data = actors[actor]
            deps = actor_data.get('deps')
            for d in deps:
                ref = self.format_interface(d.get('type'), d.get('module'), d.get('interface'))
                ret.append(self.format_reference(ref, self.format_actor(actor)))
        domains = self.__db.get('domains')
        for domain in domains.keys():
            domain_data = domains[domain]
            modules = domain_data.get('modules')
            for module in modules.keys():
                module_data = modules[module]
                deps = module_data.get('deps')
                for d in deps:
                    ref = self.format_interface(d.get('type'), d.get('module'), d.get('interface'))
                    ret.append(self.format_reference(ref, self.format_module(domain, module)))
        return ret
