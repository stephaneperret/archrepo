# OpenAPI repository

ArchDSL provides a way to describe interactions between modules using 2 mechanisms : API for synchronous calls and MSG for asynchronous flows.

OpenAPI (v3) and its extension AsyncAPI (v2) are standards to document such interfaces. 

The project is exploring **best practices** to link the ArchDSL functional interface (name capturing the intent of the interaction) with a detailed interface specification (wiring modules).

## OpenAPI for synchronous interfaces 

One file per module: `<module>/openapi.yml`

    operationId = <interface>

The **operationId** attribute is managed using the ArchDSL interface identifier

We follow the best practice to have one REST endpoint per API interface.

For example :

    api:linker/assets
        GET /assets
            operationId = assets 
 

## AsyncAPI for asynchronous interfaces

One file per module: `<module>/asyncapi.yml`
One global file: `asyncapi-global.yml`

    operationId = <module>.<interface>.send
    operationId = <module>.<interface>.receive
    channel = module/<provider_module>/<interface>

The **operationId** attribute is managed using the ArchDSL module and interface identifiers suffixed by `.send` for publisher and `.receive` for consumer.  

Any message that has similar identifier in various modules is automatically described as a shared component in the global file. Such approach creates built-in consistency for global messages governance (position) when issued by multiple modules (unlike event).

We follow the best practice to have one channel endpoint per MSG interface. The channel is named with the provider module and interface identifier for publish/subscribe operations.

For example :
    
    msg:linker/event.enterPlace
        PUBLISH module/linker/event.enterPlace
            operationId = linker.event.enterPlace.send
        SUBSCRIBE module/linker/event.enterPlace
            operationId = linker.event.enterPlace.receive

### Featured skill and webapp

ArchDSL describes high-level architecture from landscape.yml file. Modules owned by teams may collaborate to design interfaces details with OpenAPI specification files.

The **archdsl-openapi.skill** helps maintain consistency between ArchDSL architecture and OpenAPI specification. 
It takes care of linking rules on **operationId** and helps design consistent documentation. 
Starting from scratch, it can produce most of the OpenAPI files from the ArchDSL description.  

The **archdsl-diagrams.skill** helps produce interactive diagrams with a webapp that is supporting such OpenAPI files if present.

Selecting API interface in any module diagram will bring a pop-up with details extracted from OpenAPI files.

Here are 2 snapshots of the webapp for API and MSG details raised as a pop-up.
On the left side, there is a list view of all available interfaces by category with the number of consumers.

![](snapshot-openapi.png "Interface API details from OpenAPI files")

![](snapshot-asyncapi.png "Interface MSG details from AsyncAPI files")

