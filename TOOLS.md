# ArchDSL tooling

## Naming convention

Interfaces name follows a strict schema composed of entities identifiers:

    <kind>:<module>/<interface>

**kind** is in { 'ui', 'api', 'msg' }
**system** is PascalCase
**module** is kebab-case
**interface** is a camelCase doted list

Module id is unique among all landscape modules but interface id is scoped to a module. Thus several modules may expose the same interface. For example a **position** message may be emitted by any module such as trucks and trailers. 

Modules may move to different systems to accommodate a reorganization. Thus, its interfaces name do not change.  

Examples:
- msg:trucks/position
- msg:trailers/position
- api:linker/list
- ui:linker/manage
- msg:linker/geolocEvent.enter
    
For convenience modules are named with the system it belongs (ex: Assets.linker) to while actors(ex: Dispatcher) are just named with their identifier. 

## Validate architecture definition

The **dslcheck.py** tool is used to parse and validate archDSL consistency. This includes YAML syntax, entities identifiers and architecture consistency.
    
### usage
    dslcheck.py <dsl-filename>

Where <dsl-filename> is usually a lansdcape.yml file starting point for architecture definition.

### Result 

Output display the next error (exit 0) if any (exit code >0) or if the architecture definition is valid (exit code 0) a python dictionary modeling the data structure.

## List all provided interfaces

The **dsllist.py** tool is used to list all provided interfaces following the name convention. It can be combined with text filtering tools for scripting. 

### Usage
    dsllist.py <dsl-filename>

Where <dsl-filename> is usually a lansdcape.yml file starting point for architecture definition.

### Result 

Output display the list of all interfaces, one interface name by line.

Example:

    msg:trailers/position
    api:trailers/install
    api:trailers/park
    msg:trucks/position
    msg:linker/position
    msg:linker/geolocEvent.enter
    msg:linker/geolocEvent.leave
    api:linker/list
    ui:linker/manage
    api:geoloc/places
    ui:tracker/track
    ui:tracer/activity

## List interface dependencies

The **dsldep.py** tool is used to list all actors and system/module which are using a specific interface.

### Usage

    dsldep.py <dsl-filename> <interface>

Where <dsl-filename> is usually a lansdcape.yml file starting point for architecture definition and <interface> an identifier.

### Result

Output list dependencies on an interface. If the interface is not found the list of all available interface identifiers is provided.  

Examples:

Wrong interface identifier, available ones are listed.

    Interface [positio] not found !
    --- Available interfaces
    activity
    geolocEvent.enter
    geolocEvent.leave
    install
    list
    manage
    park
    places
    position
    track

Asset geofencing enter event message is sent to an actor 

    Interface: geolocEvent.enter
    --- Dependencies
     msg:linker/geolocEvent.enter -> Organization

Connectivity position message is crossing 4 modules

    Interface: position
    --- Dependencies
     msg:trailers/position -> Assets.linker
     msg:trucks/position from -> Assets.linker
     msg:linker/position -> LiveMap.tracker
     msg:linker/position -> Trips.tracer

## Differences between two architecture definition

The **dsldiff.py** tool is used to compare a target architecture from a baseline. This is handy to quickly evaluate the change from a previously commited version for cross team synchronization. The tool does not analyze files organization (folders), details (description) and internal module architecture (services and flows) but focus only on interfaces. 

### Usage
    dsldiff.py <dsl-baseline-filename> <dsl-filename>

Where both <dsl-baseline-filename and <dsl-filename> are usually a lansdcape.yml file starting point for architecture definition.

### Result

Output a list of differences using +/- lines:
- for all interfaces found
- for all references from actor and module to interface

Example:

Added an install API with client 
    
    --- Interfaces
    + api:trucks/install
    --- References
    + api:trucks/install -> Organization

