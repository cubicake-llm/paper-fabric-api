# Two server hooks for Paper 26.3

This source profile adds Fabric's `ServerTickEvents.START_SERVER_TICK` to the
existing server-only `CommandRegistrationCallback.EVENT` port. It is not a full
Fabric API artifact, a plugin/mod, or an installable server. See
[command registration](command-registration.json) and [tick start](start-tick.json)
for the exact input pins and the independent converter recipes. Paper and game
implementation sources are not part of this profile.

The tick recipe calls the existing event with the exact target receiver
immediately before `MinecraftServer.tickChildren(BooleanSupplier)`. This is
after Paper's separate start event and the counter/rate-manager updates.
Empty-server sleep returns before the callback. A tick that reaches the
selected anchor dispatches one event; the underlying Fabric implementation
controls listener order. The recipe uses the converter's narrow exact
target-receiver form and should not be applied in addition to the original
Fabric runtime injector.

## Source inputs and ownership

Use a checkout with the exact retained Git history, then stage an isolated
directory outside both source trees:

```sh
python3 paper-port/server-profile/stage-server-sources.py reference /path/to/new-reference-sources
python3 paper-port/server-profile/stage-server-sources.py runtime /path/to/new-runtime-sources
```

Both closures contain exactly 12 Java sources: eight pinned event-base types,
the original tick event class, the pinned command callback and command bridge,
and the tick bridge. The separate recipe is compiler/translator input only.
The **reference** view is for authentic compilation checks and uses the
unchanged upstream tick class. Do not ship it. The **runtime** view modifies
only that staged class with the fork-owned Paper scope patch. The normal
upstream Fabric source and its build remain unchanged.

The runtime view preserves the four public tick-event fields and interfaces
for linking. Only START ticks are wired. The three unsupported siblings throw
named `UnsupportedOperationException` on registration, phase ordering, or
dispatch. Merely loading a field or obtaining its invoker can succeed; a
typed unsupported invoker throws when called. No Fabric Loader, Mixin, client,
or other lifecycle code is packaged. Ship upstream's Apache-2.0 license when
packaging this port.

The generated Paper hook changes and this profile's runtime sources belong
to a single parent-owned server class layer. Do not shade another copy in
plugins or include the original Fabric event modules. Consumers must delegate
to the server's types and event registry. Verify the 18 exact reviewed class
entries from unpacked class layers, with the parent owner first:

```sh
python3 paper-port/server-profile/verify-class-ownership.py /path/to/server-owner.jar /path/to/other-layer.jar
```

The verifier rejects duplicate/unreviewed definitions and nested JAR/ZIP
contents in either directory or archive layers. It is an assembly check,
not a policy for dynamically installed class loaders. Minecraft/server,
Brigadier, Guava, SLF4J and annotation dependencies come from the pinned
Paper build and compiler inputs, not from this profile.

Keep the portable converter separate. Use its validated revision to derive
rather than hand-edit any Paper target source changes. Authentic merged
compile/packaging and a dedicated staging server's real linkage/boot are
separate checks. The source profile alone does not establish them.
