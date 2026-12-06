# Dedicated-server Command Registration Callback spike

For the combined command and tick-start source profile, see [START-TICK.md](START-TICK.md).

This checkout retains the history of Fabric API `0.167.0+26.3`
(`495da79f62942fa2630b576ce2075536d37b8223`). The Paper target is
`26.3.build.272-stable` (`d749869f85d9477d43706ba7b2f76b4be2a9f5e5`),
Minecraft 26.3 and Java 25. `command-registration.json` is the server-only
input inventory, not a complete Fabric module or a script run by the converter.

## Inputs and expected behavior

- Convert only the listed mixin from this reviewed fork with the separate
  converter. Keep the other upstream modules and client sources out of the
  candidate Paper build. Their presence in the fork is upstream history, not
  support or a request to run them.
- The Paper-adapted mixin maps the upstream callback to the three-argument
  constructor that owns the real dispatcher. The vanilla two-argument
  constructor delegates there. This keeps the callback once per dispatcher,
  after Paper sets permissions and aliases for vanilla commands, and before
  the command consumer is installed. Resource reconstruction gets its own
  dispatcher rather than reusing or duplicating registrations.
- Preserve Java evaluation order. At the source anchor,
  `ExecutionCommandSource.resultConsumer()` is evaluated before the original
  INVOKE executes. The converted callback must occur after that evaluation
  and before `setConsumer` itself. The same exact initialized final dispatcher
  must remain the receiver. If the converter cannot preserve the order, report
  the blocker without a patch. Do not move the hook or edit generated output.
- Include the reviewed runtime source inventory at the stated Paper source root.
  It uses Paper's existing Brigadier, Minecraft and utility types. Do not
  include any Mixin, Fabric Loader, client, or fixture classes at runtime.
  Preserve the upstream copyright and license headers and include Fabric API's
  Apache 2.0 license in any packaged port distribution.

## Coverage and verification

This spike covers the upstream event foundation needed by the server
`CommandRegistrationCallback` only. It does not port client commands, command
argument registration, selector helpers, help-command hooks, class tweaks,
loader discovery, or arbitrary Fabric mod entrypoints.

Apply only deterministic converter output to the exact prepared Paper
revision. Build and boot a dedicated staging server, then verify that a
unique fixture command can be registered with the unmodified upstream API,
executes at initial startup, is still available after a data-pack reload,
has one registration per dispatcher, respects its command requirements, and
does not change Paper's vanilla permissions or namespaced aliases. A
compile or modeled dispatcher test alone is not dedicated-server evidence.

### Offline source probe

From this fork, run:

```sh
python3 paper-port/verify-source.py \
  --java-home /path/to/jdk-25 \
  --classpath '<server implementation JAR>:<its library JARs>:<annotations JAR>:<Fabric Sponge Mixin JAR>' \
  --output /path/to/empty-compiler-output
```

Paper's implementation JAR goes before its library JARs, as in its launcher.
Use a named Java classpath containing the actual server and libraries, not a
server plugin directory. Annotation processing is disabled. The probe runs
the upstream Event implementation and real Brigadier against two newly
constructed dispatchers, with modelled pre-existing permissions and aliases.
It loads no world, opens no game server, and doesn't apply or run the mixin.

The source compiled and this modeled test passed using both Mojang 26.3
and Paper build 272 libraries on Java 25. The pinned Paper bytecode separately
confirmed the constructor delegation and the order of the consumer factory
and invocation. This does not verify generated code, an actual Paper reload
or client behaviour.
