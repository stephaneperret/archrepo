# ArchDSL language

ArchDSL language purpose is to capture an architecture landscape for a system composed of actors, domains, modules, services and the interfaces in place for interaction.
It defines a functional description using YAML files **easy to create and maintain** with a focus on entities, interfaces, naming, and dependencies. 

## ArchDSL principles

The landscape describes **a system** with external actors and internal domains.

**Actors** interact with system **modules** grouped in **domains**  using **interfaces**. 

> Actor -> _interface_ -> Domain.Module
>
> Domain.Module -> _interface_ -> Domain.Module

All entities and interfaces have a `name` identifier :
- actor, domain and module are global
- interfaces are scoped to module

### Entities

Actors are of 2 `kind`: 
- PERSON : model a real user 
- MACHINE : model a client as a computational agent

Domain provides an abstraction for grouping modules.

Modules depict functional containers with a description owned by a team and offering interfaces for interaction. 

Modules are of 4 `kind`: 
- INGESTION : interfacing function from external domains such as IoT devices or workflows 
- CORE : function not directly serving actors but other modules
- APP :  function delivering value to actors  
- DATA : specific function delivering data from a lake or warehouse

A `team` and a `description` fields might be attached to a module. 

### Interfaces

Interfaces are of 3 kind:
- UI : an interactive user interface that can be manipulated by a person
- API : a synchronous API endpoint that can be call by a machine
- MSG : an asynchronous message that can be emitted/received by a person or a machine

Module exposes its interfaces using a 'provides' claim. Interactions are modeled by a `uses` claim on remote module provided interfaces.
- an actor of kind PERSON (user) can claim the use of UI and MSG interfaces.
- an actor of kind MACHINE (computer) can claim the use of API and MSG interfaces.
- a module can claim the uses of UI, API and MSG interfaces.

NB: a user may expect to receive some information via email/sms.

NB: a module may provide a UI that is composed of UIs from other modules such as in micro-frontend, monorepo, iframes or embedded WebViews on mobile 

### Module internals 

Internal architecture of a module is optional and is described as a set of `services` interconnected by flows: 

> domain/Module = { Services/Flows } <-> interfaces

- inbound from exposed module interfaces (ex: handle an API call)
- local in between services
- outbound to exposed module interfaces (ex: send a MSG)

Services are of 3 `kind`: 
- PROCESS : computation service 
- STORAGE : persistent storage service (database, file system, ...) 
- QUEUE : persistent messaging service (queue, broker, ...)

A `description` field might be attached to each service and `flow` step.

There is a clear separation between a module definition (interfaces), and it's internal architecture (services).

### Tools

ArchDSL library performs validation of an architecture landscape description and build a python data structure for tooling.

- **dslcheck.py** tool is a simple front end of the ArchDSL library for validation
- **dsllist.py** tool provides a list of all available interfaces 
- **dsldep.py** tool computes dependencies on a given interface : providers and consumers
- **dsldiff.py** tool help detect difference from two architecture definition : baseline and target

## Interactive diagrams

The AI skill included is able to produce 2 model of diagrams and a webapp for navigation and extension.

### Architecture landscape

This diagram offers a high level view of the architecture landscape as a starting point.

Example: test architecture landscape with 4 domains and 2 actors.
![](landscape.svg "Architecture Landscape")

### Module with internal architecture 

This diagram offers a detail view of a module.
- see external dependencies with other domain.module
- identify flows and which services are involved with module interfaces (if provided)

Example: test architecture module _linker_ in _Assets_ domain with internal services & flows.
![](module-linker.svg "Module architecture")

## ArchDSL output data structure

    dict(
        landscape,
        actors=dict( name ->
            prefix : [ string ],
            kind : string,
            deps=[ dict(domain, module, interface) ]
        ),
        domains=dict( name ->
            prefix : [ string ],
            modules=dict( name->
                kind : string,
                team : string|None,
                description : string|None,
                interfaces=dict( name ->
                    type : string,
                    index=[ dict(actor) | dict(domain, module) ]
                ),
                deps=[ dict(domain, module, interface) ],
                services=dict( name ->
                    kind : string,
                    description : string|None
                    inbound=[ dict(domain, module, interface, type, description : string|None) ],
                    local=[ dict(service, description : string|None) ],
                    outbound=[ dict(domain, module, interface, type, description : string|None) ]
                )
            )
        )
    )

Entry point is the **landscape.yml** file. It is the only file needed, nothing is configured from the project layout. 

Nevertheless, Actors and Domains can be imported from different files. **prefix** information provides relative path information on imported file. This might be useful for additional navigation/grouping/filtering tools capabilities.

### File paths

Every path written in import (actors and domains) or architecture (module internal description) is relative to the folder of the landscape.yml entry file, whatever file it is written in. The .yml extension is omitted.

Example: with the entry file test/landscape.yml, the line `import: domains/Assets` designates `test/domains/Assets.yml`, not test/domains/modules/Linker.yml.

    landscape:
    title: Test
    actors:
        - import: actors/Dispatcher
        - import: actors/Organization
    domains:
        - import: domains/Connectivity
        - import: domains/Assets
        - import: domains/LiveMap
        - import: domains/Trips

Note that it is possible to use only a landscape.yml for all the architecture description. 
However, optional module internal architecture description needs to be in a dedicated .yml file.

### Naming convention

ArchDSL follows a set of strict rules on identifier choice to ease reading and quickly derive a structure of things :  
- _Domain_ is PascalCase identifier using alpha and digits
    > example: LiveMap
- _Module_ is kebab-case identifier using alpha and digits
    > example: asset-linker
- _Interface_ is a dot list of camelCase identifiers using alpha and digits
    > example: superAdmin.createDefaultRole

Other identifiers are free of capitalization rules using alpha, digit, dot '.', dash '-' and underscore '_'

File path names (import, architecture) have no constraints . 
