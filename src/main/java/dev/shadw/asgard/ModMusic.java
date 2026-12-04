package dev.shadw.asgard;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.mojang.brigadier.Command;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import net.fabricmc.fabric.api.client.command.v2.ClientCommandManager;
import net.fabricmc.fabric.api.client.command.v2.ClientCommandRegistrationCallback;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.resources.sounds.AbstractTickableSoundInstance;
import net.minecraft.client.resources.sounds.SoundInstance;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Holder;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.sounds.SoundSource;
import net.minecraft.tags.TagKey;
import net.minecraft.util.RandomSource;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.AABB;

/**
 * Minecraft Music: plays a mod's soundtrack by cue (boss, shrine, high ground, underground, day, night), client side only.
 * One class, no mixins: a client tick looks at the player's surroundings once a second and starts, fades or stops a streamed track.
 * What each mod plays, and where, is data: {@code assets/<ns>/music_cues.json}. Tracks are declared in {@code assets/<ns>/sounds.json}
 * as {@code music.<track id>}. Volume follows Minecraft's Music slider; vanilla music is held off while a track plays.
 */
public final class ModMusic {
	private static final List<Cues> ALL = new ArrayList<>();
	private static boolean hooked = false;
	private static String commandRoot = null;
	private static boolean enabled = true;
	private static boolean loaded = false;
	private static int ticks = 0;
	private static Track current = null;
	private static int mismatch = 0;
	private static int away = 0;
	private static int cooldown = 0;
	private static String lastTrack = "";
	private static final RandomSource RNG = RandomSource.create();

	private ModMusic() {}

	/** Names the chat command ({@code /<root>}); call before {@link #init}. Default: {@code /<first cue set name>music}. */
	public static void commandRoot(String root) {
		commandRoot = root;
	}

	/** Registers a cue set. {@code cuesFile} is the JSON, {@code soundNs} the namespace whose sounds.json declares the tracks. */
	public static void init(String name, ResourceLocation cuesFile, String soundNs) {
		ALL.add(new Cues(name, cuesFile, soundNs));
		if (hooked) {
			return;
		}
		hooked = true;
		final String root = commandRoot != null ? commandRoot : name + "music";
		ClientTickEvents.END_CLIENT_TICK.register(ModMusic::tick);
		ClientCommandRegistrationCallback.EVENT.register((dispatcher, registryAccess) -> dispatcher.register(
			ClientCommandManager.literal(root)
				.then(ClientCommandManager.literal("on").executes(c -> {
					enabled = true;
					c.getSource().sendFeedback(Component.literal("Music on."));
					return Command.SINGLE_SUCCESS;
				}))
				.then(ClientCommandManager.literal("off").executes(c -> {
					enabled = false;
					c.getSource().sendFeedback(Component.literal("Music off."));
					return Command.SINGLE_SUCCESS;
				}))
				.then(ClientCommandManager.literal("skip").executes(c -> {
					if (current != null) {
						current.fadeOut();
					}
					cooldown = 0;
					return Command.SINGLE_SUCCESS;
				}))
				.executes(c -> {
					c.getSource().sendFeedback(Component.literal("Music " + (enabled ? "on" : "off") + ", playing: " + (current == null ? "nothing" : current.id)
						+ ". /" + root + " on | off | skip"));
					return Command.SINGLE_SUCCESS;
				})));
	}

	// ------------------------------------------------------------------ the loop

	private static void tick(Minecraft mc) {
		ClientLevel level = mc.level;
		if (level == null || mc.player == null) {
			if (current != null) {
				mc.getSoundManager().stop(current);
				current = null;
			}
			return;
		}
		if (!loaded) {
			loaded = true;
			for (Cues c : ALL) {
				c.load(mc);
			}
		}
		if (current != null && !mc.getSoundManager().isActive(current)) {
			current = null;
			cooldown = 20 * (25 + RNG.nextInt(50));
		}
		if (current != null) {
			mc.getMusicManager().stopPlaying(); // vanilla music waits while ours plays
		}
		if (cooldown > 0) {
			cooldown--;
		}
		if (++ticks % 20 != 0) {
			return;
		}
		Pick want = enabled && level.dimension() == Level.OVERWORLD ? choose(mc, level) : null;
		decide(mc, want);
	}

	private static Pick choose(Minecraft mc, ClientLevel level) {
		Pick best = null;
		for (Cues c : ALL) {
			Pick p = c.choose(mc, level);
			if (p != null && (best == null || p.priority > best.priority)) {
				best = p;
			}
		}
		return best;
	}

	private static void decide(Minecraft mc, Pick want) {
		if (want == null) {
			mismatch = 0;
			if (current != null && ++away >= (current.loop ? 6 : 20)) {
				current.fadeOut();
			}
			return;
		}
		away = 0;
		if (current != null && current.fading) {
			return;
		}
		if (current != null) {
			if (current.cue.equals(want.cue)) {
				mismatch = 0;
				return;
			}
			// another cue: a boss takes over at once, anything else waits to be sure the player has really moved on
			if (want.priority >= Pick.BOSS || ++mismatch >= 6) {
				current.fadeOut();
				mismatch = 0;
			}
			return;
		}
		if (want.priority < Pick.BOSS && cooldown > 0) {
			return;
		}
		String id = want.pool.get(RNG.nextInt(want.pool.size()));
		if (want.pool.size() > 1 && id.equals(lastTrack)) {
			id = want.pool.get((want.pool.indexOf(id) + 1) % want.pool.size());
		}
		lastTrack = id;
		current = new Track(ResourceLocation.fromNamespaceAndPath(want.soundNs, "music." + id), id, want.cue, want.priority >= Pick.BOSS);
		mc.getSoundManager().play(current);
		mc.getMusicManager().stopPlaying();
	}

	// ------------------------------------------------------------------ what plays

	private record Pick(String cue, int priority, List<String> pool, String soundNs) {
		static final int BOSS = 100;
	}

	private record Boss(ResourceLocation entity, String track, double range) {}

	private static final class Cues {
		final String name;
		final ResourceLocation file;
		final String soundNs;
		String blockNs = "";
		final List<TagKey<Biome>> home = new ArrayList<>();
		final List<ResourceLocation> homeBiomes = new ArrayList<>();
		final List<Boss> bosses = new ArrayList<>();
		final Set<String> shrineSuffixes = new HashSet<>();
		final Set<String> shrineBlocks = new HashSet<>();
		int shrineRadius = 8;
		int highY = Integer.MAX_VALUE;
		boolean highAnywhere = false;
		int undergroundY = 48;
		List<String> day = List.of(), night = List.of(), shrine = List.of(), underground = List.of(), high = List.of();
		boolean ok = false;

		Cues(String name, ResourceLocation file, String soundNs) {
			this.name = name;
			this.file = file;
			this.soundNs = soundNs;
		}

		void load(Minecraft mc) {
			try {
				Optional<net.minecraft.server.packs.resources.Resource> res = mc.getResourceManager().getResource(file);
				if (res.isEmpty()) {
					return;
				}
				try (InputStreamReader in = new InputStreamReader(res.get().open(), StandardCharsets.UTF_8)) {
					JsonObject o = JsonParser.parseReader(in).getAsJsonObject();
					blockNs = str(o, "namespace", name);
					for (String s : strings(o, "home_biome_tags")) {
						home.add(TagKey.create(Registries.BIOME, ResourceLocation.parse(s)));
					}
					for (String s : strings(o, "home_biomes")) {
						homeBiomes.add(ResourceLocation.parse(s));
					}
					if (o.has("bosses")) {
						for (JsonElement e : o.getAsJsonArray("bosses")) {
							JsonObject b = e.getAsJsonObject();
							bosses.add(new Boss(ResourceLocation.parse(b.get("entity").getAsString()), b.get("track").getAsString(),
								b.has("range") ? b.get("range").getAsDouble() : 48.0));
						}
					}
					shrineSuffixes.addAll(strings(o, "shrine_block_suffixes"));
					shrineBlocks.addAll(strings(o, "shrine_blocks"));
					shrineRadius = o.has("shrine_radius") ? o.get("shrine_radius").getAsInt() : 8;
					highY = o.has("high_y") ? o.get("high_y").getAsInt() : Integer.MAX_VALUE;
					highAnywhere = o.has("high_anywhere") && o.get("high_anywhere").getAsBoolean();
					undergroundY = o.has("underground_y") ? o.get("underground_y").getAsInt() : 48;
					day = strings(o, "day");
					night = strings(o, "night");
					shrine = strings(o, "shrine");
					underground = strings(o, "underground");
					high = strings(o, "high");
					ok = true;
				}
			} catch (Exception e) {
				System.err.println("[minecraft-mod-music] could not read " + file + ": " + e);
			}
		}

		private static String str(JsonObject o, String k, String d) {
			return o.has(k) ? o.get(k).getAsString() : d;
		}

		private static List<String> strings(JsonObject o, String k) {
			List<String> out = new ArrayList<>();
			if (o.has(k)) {
				JsonArray a = o.getAsJsonArray(k);
				for (JsonElement e : a) {
					out.add(e.getAsString());
				}
			}
			return out;
		}

		Pick choose(Minecraft mc, ClientLevel level) {
			if (!ok) {
				return null;
			}
			LivingEntity p = mc.player;
			BlockPos pos = p.blockPosition();
			// 1. a boss close by
			for (Boss b : bosses) {
				AABB box = p.getBoundingBox().inflate(b.range());
				List<LivingEntity> near = level.getEntitiesOfClass(LivingEntity.class, box,
					e -> e.isAlive() && b.entity().equals(BuiltInRegistries.ENTITY_TYPE.getKey(e.getType())));
				if (!near.isEmpty()) {
					return new Pick("boss:" + b.track(), Pick.BOSS, List.of(b.track()), soundNs);
				}
			}
			// 2. a shrine, altar or temple right here
			if (!shrine.isEmpty() && nearShrine(level, pos)) {
				return new Pick("shrine", 60, shrine, soundNs);
			}
			boolean sky = level.canSeeSky(pos);
			boolean homeHere = inHome(level, pos);
			// 3. high ground (Olympus)
			if (!high.isEmpty() && pos.getY() >= highY && sky && (homeHere || highAnywhere)) {
				return new Pick("high", 50, high, soundNs);
			}
			if (!homeHere) {
				return null;
			}
			// 4. below ground, then the time of day
			if (!underground.isEmpty() && !sky && pos.getY() < undergroundY) {
				return new Pick("underground", 40, underground, soundNs);
			}
			if (!sky && pos.getY() < undergroundY) {
				return null;
			}
			List<String> pool = level.isDay() ? day : night;
			return pool.isEmpty() ? null : new Pick(level.isDay() ? "day" : "night", 20, pool, soundNs);
		}

		boolean inHome(ClientLevel level, BlockPos pos) {
			Holder<Biome> b = level.getBiome(pos);
			for (TagKey<Biome> t : home) {
				if (b.is(t)) {
					return true;
				}
			}
			Optional<ResourceLocation> key = b.unwrapKey().map(k -> k.location());
			return key.isPresent() && homeBiomes.contains(key.get());
		}

		boolean nearShrine(ClientLevel level, BlockPos centre) {
			int r = shrineRadius;
			BlockPos.MutableBlockPos m = new BlockPos.MutableBlockPos();
			for (int dx = -r; dx <= r; dx++) {
				for (int dz = -r; dz <= r; dz++) {
					for (int dy = -r / 2; dy <= r / 2; dy++) {
						m.set(centre.getX() + dx, centre.getY() + dy, centre.getZ() + dz);
						BlockState s = level.getBlockState(m);
						if (s.isAir()) {
							continue;
						}
						ResourceLocation id = BuiltInRegistries.BLOCK.getKey(s.getBlock());
						if (!id.getNamespace().equals(blockNs)) {
							continue;
						}
						if (shrineBlocks.contains(id.toString())) {
							return true;
						}
						for (String suf : shrineSuffixes) {
							if (id.getPath().endsWith(suf)) {
								return true;
							}
						}
					}
				}
			}
			return false;
		}
	}

	// ------------------------------------------------------------------ one streamed track with a fade

	private static final class Track extends AbstractTickableSoundInstance {
		final String id;
		final String cue;
		final boolean loop;
		boolean fading = false;

		Track(ResourceLocation event, String id, String cue, boolean loop) {
			super(SoundEvent.createVariableRangeEvent(event), SoundSource.MUSIC, RandomSource.create());
			this.id = id;
			this.cue = cue;
			this.loop = loop;
			this.looping = loop;
			this.delay = 0;
			this.volume = 0.01F;
			this.relative = true;
			this.attenuation = SoundInstance.Attenuation.NONE;
		}

		void fadeOut() {
			fading = true;
		}

		@Override
		public void tick() {
			if (fading) {
				this.volume -= 1.0F / 60.0F; // three seconds out
				if (this.volume <= 0.001F) {
					this.stop();
				}
			} else if (this.volume < 1.0F) {
				this.volume = Math.min(1.0F, this.volume + 1.0F / 40.0F); // two seconds in
			}
		}
	}
}
