# ArchDSL language

ArchDSL language purpose is to model an architecture landscape composed of actors, systems, modules, services and interfaces.
It defines a functional description using YAML files **easy to create and maintain** with a focus on entities, interfaces, naming, and dependencies.

## ArchDSL principles

**Actors** interact with **systems** composed of **modules** and **interfaces**. 

> Actor -> _interface_ <- System/Module

Actors are of 2 kind: 
- PERSON : model a real user 
- MACHINE : model a client as a computational agent

System provides an abstraction for grouping modules.

Modules depict functional containers with a description owned by a team and offering interfaces for interaction. 

Interfaces are of 3 kind:
- UI : an interactive user interface that can be manipulated by a person
- API : a synchronous API endpoint that can be call by a machine
- MSG : an asynchronous message that can be emitted/received by a person or a machine

> System/Module -> _interface_ <- System/Module

Internal architecture of a module is optional and is described as a set of services interconnected by flows: 
- inband from exposed module interfaces (handle an API call)
- local in between services
- outband to exposed module interfaces (emit a MSG)

Services are of 3 kind: 
- PROCESS : computation service 
- STORAGE : persistent storage service (database, file system, ...) 
- QUEUE : persistent messaging service (queue, broker, ...)

A description might be attached to each service and flow step.

> System/Module = { Services/Flows } <-> interfaces

There is a clear separation between a module definition, and it's internal architecture.

ArchDSL library performs validation of a landscape description and build a python data structure for tooling.

- **dslcheck.py** tool is a simple front end of the ArchDSL library for validation
- **dsllist.py** tool provides a list of all available interfaces 
- **dsldep.py** tool computes dependencies on a given interface : providers and consumers
- **dsldiff.py** tool help detect difference from two architecture definition : baseline and target
- **dsl2c4.py** tool produces a C4/Structurizr (https://structurizr.com) diagram representation of an architecture landscape

NB: dsl2c4.py might be replaced by **archdsl-diagrams.skill** to leverage AI diagram generation capability. It has been kept for bridging with *Structurizr* initiative.

## Architecture Diagrams

The AI skill included is able to produce 2 model of diagrams : a high level view of the architecture landscape and specific module views.

### Architecture landscape

![](doc/landscape.svg "Architecture Landscape")

### Module with internal architecture 

Module _linker_ in _Assets_ system with internal services & flows.

- see external dependencies with other system/module
- identify flows and which services are involved with module interfaces

![](doc/module-linker.svg "Module architecture")

## ArchDSL output data structure

    dict(
        landscape,
        actors=dict( name ->
            prefix : [ string ],
            kind : string,
            deps=[ dict(system, module, interface) ]
        ),
        systems=dict( name ->
            prefix : [ string ],
            modules=dict( name->
                kind : string,
                team : string|None,
                description : string|None,
                interfaces=dict( name ->
                    type : string,
                    direct=[ dict(system, module, interface) ],
                    index=[ dict(actor) | dict(system, module) ]
                ),
                deps=[ dict(system, module, interface) ],
                services=dict( name ->
                    kind : string,
                    description : string|None
                    inband=[ dict(system, module, interface, type, description : string|None) ],
                    local=[ dict(service, description : string|None) ],
                    outband=[ dict(system, module, interface, type, description : string|None) ]
                )
            )
        )
    )


Entry point is the **landscape.yml** file. It is the only file name a tool needs: nothing is configured from the project layout.

**prefix** information provides path information on Actor and System imported file from this entry file.

### File paths

Every path written in import (actors and systems) or architecture (module internal description) is relative to the folder of the landscape.yml entry file, whatever file it is written in. The .yml extension is omitted.

Example: with the entry file test/landscape.yml, the line architecture: modules/Linker written in test/systems/Assets.yml designates test/modules/Linker.yml, not test/systems/modules/Linker.yml.

Note that it is possible to use only a landscape.yml for the architecture description. 
However, optional module internal architecture description needs to be in a dedicated .yml file.


## Naming convention

ArchDSL follows a set of strict rules on identifier choice to ease reading and quickly derive a structure of things :  
- _System_ is PascalCase identifier using alpha and digits
    > example: LiveMap
- _Module_ is kebab-case identifier using alpha and digits
    > example: asset-linker
- _Interface_ is a dot list of camelCase identifiers using alpha and digits
    > example: superAdmin.createDefaultRole

Other identifiers are free of capitalization rules using alpha, digit, dot '.', dash '-' and underscore '_'

