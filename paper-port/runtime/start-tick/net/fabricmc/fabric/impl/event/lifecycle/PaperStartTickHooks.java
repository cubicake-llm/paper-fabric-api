package net.fabricmc.fabric.impl.event.lifecycle;

import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.minecraft.server.MinecraftServer;

/** Plain source bridge for the staged Paper lifecycle tick-start hook. */
public final class PaperStartTickHooks {
    private PaperStartTickHooks() {}

    public static void start(MinecraftServer server) {
        ServerTickEvents.START_SERVER_TICK.invoker().onStartTick(server);
    }
}
