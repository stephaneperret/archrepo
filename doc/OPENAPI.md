# OpenAPI repository

ArchDSL provides a way to describe interactions between modules using 2 mechanisms : API for synchronous calls and MSG for asynchronous flows.

OpenAPI (v3) and its extension AsyncAPI (v2) are standards to document such interfaces. 

The project is exploring **best practices** to link the ArchDSL functional interface (name capturing the intent of the interaction) with a detailed interface specification.

## OpenAPI for synchronous interfaces 

One file per module: `<module>/openapi.yml`

    operationId = <interface>

The **operationId** attribute is managed using the ArchDSL interface identifier

We follow the best practice to have one REST endpoint per API interface.

For example :

    api:rides/createRide
        POST /api/v1/rides
            operationId = createRide 

## AsyncAPI for asynchronous interfaces

One file per module: `<module>/asyncapi.yml`
One global file: `asyncapi-global.yml`

    operationId = <module>.<interface>.send
    operationId = <module>.<interface>.receive
    channel = module/<provider_module>/<interface>

The **operationId** attribute is managed using the ArchDSL module and interface identifiers suffixed by `.send` for publisher and `.receive` for consumer.  

We follow the best practice to have one channel endpoint per MSG interface. The channel is named with the provider module and interface identifier.

For example :
    
    msg:rides/event.rideUpdated
        PUBLISH module/rides/event.rideUpdated
            rides.event.rideUpdated.send
        SUBSCRIBE module/rides/event.rideUpdated
            rides.event.rideUpdated.receive

### Featured OpenAPI skill and webapp for ArchDSL

ArchDSL describes high-level architecture from landscape.yml file. Any module may have details such as OpenAPI specification files.

The **archdsl-openapi.skill** helps maintain such link between ArchDSL architecture and OpenAPI specification. 
It takes care of linking rules on **operationId** and helps design consistent documentation. 
Starting from scratch, it can produce most of the OpenAPI files from the ArchDSL description.  

The **archdsl-diagrams.skill** helps producing interactive diagrams with a webapp that is supporting such OpenAPI files if present.

Selecting API interface in any module diagram will bring a pop-up with details extracted from OpenAPI files.

Here are 2 snapshots of the webapp for API and MSG details raised as a pop-up.
On the left side, there is a list view of all available interfaces by category with the number of consumers.

![](snapshot-openapi.png "Interface API details from OpenAPI files")

![](snapshot-asyncapi.png "Interface MSG details from AsyncAPI files")

