/*
 * SPDX-License-Identifier: Apache-2.0
 */
package net.fabricmc.fabric.porttest;

import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;

import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.exceptions.CommandSyntaxException;

import net.minecraft.SharedConstants;
import net.minecraft.commands.CommandBuildContext;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.resources.Identifier;
import net.minecraft.server.Bootstrap;
import net.minecraft.server.permissions.PermissionSet;

import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.fabricmc.fabric.api.event.Event;
import net.fabricmc.fabric.impl.command.PaperCommandRegistrationHooks;

/** Uses real Brigadier and Fabric event code. This is not a Paper server boot or reload. */
public final class CommandRegistrationProbe {
	private static final String FIXTURE = "paper_fabric_registration_probe";
	private static final String VANILLA = "fixture_existing";
	private static final String VANILLA_ALIAS = "minecraft:" + VANILLA;

	private static void check(boolean condition, String message) {
		if (!condition) {
			throw new AssertionError(message);
		}
	}

	public static void main(String[] args) throws Exception {
		SharedConstants.tryDetectVersion();
		Bootstrap.bootStrap();
		List<String> trace = new ArrayList<>();
		List<CommandDispatcher<CommandSourceStack>> seen = new ArrayList<>();
		CommandBuildContext context = (CommandBuildContext) Proxy.newProxyInstance(
				CommandBuildContext.class.getClassLoader(), new Class<?>[] {CommandBuildContext.class},
				(instance, method, ignored) -> { throw new AssertionError("Unexpected context access: " + method.getName()); });
		CommandSourceStack allowed = Commands.createCompilationContext(PermissionSet.ALL_PERMISSIONS);
		CommandSourceStack denied = Commands.createCompilationContext(PermissionSet.NO_PERMISSIONS);

		Identifier first = Identifier.fromNamespaceAndPath("paper_port", "first");
		CommandRegistrationCallback.EVENT.addPhaseOrdering(first, Event.DEFAULT_PHASE);
		// Register the default listener first to check that phases, not insertion, determine order.
		CommandRegistrationCallback.EVENT.register((dispatcher, actualContext, selection) -> {
			check(actualContext == context, "wrong build context");
			check(selection == Commands.CommandSelection.DEDICATED, "wrong environment argument");
			check(dispatcher.getRoot().getChild(VANILLA_ALIAS) != null, "called before fixture alias setup");
			trace.add("register");
			seen.add(dispatcher);
			dispatcher.register(LiteralArgumentBuilder.<CommandSourceStack>literal(FIXTURE)
					.requires(source -> source.permissions() == PermissionSet.ALL_PERMISSIONS)
					.executes(input -> 17));
		});
		CommandRegistrationCallback.EVENT.register(first, (dispatcher, actualContext, selection) -> trace.add("first"));

		for (int phase = 0; phase < 2; phase++) {
			var dispatcher = new CommandDispatcher<CommandSourceStack>();
			// Model existing labels/requirements. This is not Paper's constructor.
			for (String vanilla : List.of(VANILLA, VANILLA_ALIAS)) {
				dispatcher.register(LiteralArgumentBuilder.<CommandSourceStack>literal(vanilla)
						.requires(source -> source.permissions() == PermissionSet.ALL_PERMISSIONS)
						.executes(input -> 9));
			}
			PaperCommandRegistrationHooks.register(dispatcher, context, Commands.CommandSelection.DEDICATED);
			check(dispatcher.getRoot().getChildren().size() == 3, "unexpected extra/duplicate labels");
			check(dispatcher.getRoot().getChild("minecraft:" + FIXTURE) == null, "fixture became a vanilla alias");
			check(dispatcher.execute(FIXTURE, allowed) == 17, "fixture command did not execute");
			check(dispatcher.execute(VANILLA_ALIAS, allowed) == 9, "existing alias changed");
			for (String label : List.of(FIXTURE, VANILLA, VANILLA_ALIAS)) {
				check(!dispatcher.getRoot().getChild(label).canUse(denied), "permission predicate lost: " + label);
				try {
					dispatcher.execute(label, denied);
					throw new AssertionError("denied command executed: " + label);
				} catch (CommandSyntaxException expected) {
					// Brigadier rejects a command whose requirement fails.
				}
			}
		}
		check(trace.equals(List.of("first", "register", "first", "register")), "listener order/count changed: " + trace);
		check(seen.size() == 2 && seen.get(0) != seen.get(1), "callback did not see both fresh dispatchers");
		System.out.println("PASS actual Fabric event + Brigadier probe: registers once per modeled dispatcher; phase, context, requirements and labels preserved");
	}
}
