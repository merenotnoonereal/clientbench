package dev.patchwork.core.test;

import java.io.BufferedOutputStream;
import java.io.DataOutputStream;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.ByteBuffer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.LongAdder;

import net.minecraft.SharedConstants;
import net.minecraft.commands.Commands;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.registries.Registries;
import net.minecraft.server.Bootstrap;
import net.minecraft.server.WorldLoader;
import net.minecraft.server.WorldStem;
import net.minecraft.server.packs.repository.ServerPacksSource;
import net.minecraft.server.permissions.PermissionSet;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.LevelAccessor;
import net.minecraft.world.level.LevelHeightAccessor;
import net.minecraft.world.level.StructureManager;
import net.minecraft.world.level.WorldDataConfiguration;
import net.minecraft.world.level.biome.BiomeManager;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.PalettedContainerFactory;
import net.minecraft.world.level.chunk.ProtoChunk;
import net.minecraft.world.level.chunk.UpgradeData;
import net.minecraft.world.level.chunk.status.ChunkStatus;
import net.minecraft.world.level.levelgen.presets.WorldPresets;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.levelgen.NoiseBasedChunkGenerator;
import net.minecraft.world.level.levelgen.NoiseChunk;
import net.minecraft.world.level.levelgen.NoiseGeneratorSettings;
import net.minecraft.world.level.levelgen.NoiseSettings;
import net.minecraft.world.level.levelgen.RandomState;
import net.minecraft.world.level.levelgen.WorldGenerationContext;
import net.minecraft.world.level.levelgen.WorldOptions;
import net.minecraft.world.level.levelgen.blending.Blender;

public final class WorldgenCheck {
    private static final Class<NoiseBasedChunkGenerator> GENERATOR = NoiseBasedChunkGenerator.class;
    private static final Heightmap.Types[] MAPS = {Heightmap.Types.WORLD_SURFACE_WG, Heightmap.Types.OCEAN_FLOOR_WG};
    private static final ThreadLocal<ChunkAccess> CHUNK = new ThreadLocal<>();
    private static final ThreadLocal<BiomeManager> BIOMES = new ThreadLocal<>();

    public static void main(String[] args) throws Exception {
        boolean modern = args[0].equals("26.3");
        long seed = Long.parseLong(args[1]);
        int count = Integer.parseInt(args[2]), threads = Integer.parseInt(args[3]);
        var path = Path.of(args[4]);
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        var packs = new WorldLoader.PackConfig(ServerPacksSource.createVanillaTrustedRepository(),
                WorldDataConfiguration.DEFAULT, true, false);
        var config = new WorldLoader.InitConfig(packs, Commands.CommandSelection.DEDICATED, PermissionSet.ALL_PERMISSIONS);
        try (var stem = WorldLoader.load(config, data -> new WorldLoader.DataLoadOutput<>(
                (Object) null, data.datapackDimensions()), (manager, resources, layers, ignored) ->
                new WorldStem(manager, resources, layers, null), Runnable::run, Runnable::run).join()) {
            stem.dataPackResources().updateComponentsAndStaticRegistryTags();
            exercise(stem.registries().compositeAccess(), modern, seed, count, threads, path);
        }
    }

    private static void exercise(RegistryAccess registries, boolean modern, long seed, int count,
                                 int threads, Path path) throws Exception {
        var dimension = WorldPresets.getNormalOverworld(registries);
        var generator = (NoiseBasedChunkGenerator) dimension.generator();
        var settings = generator.generatorSettings().value();
        var random = createRandom(modern, registries, settings, seed);
        var noise = settings.noiseSettings();
        var height = LevelHeightAccessor.create(noise.minY(), noise.height());
        var palettes = PalettedContainerFactory.create(registries);
        var level = (LevelAccessor) Proxy.newProxyInstance(WorldgenCheck.class.getClassLoader(),
                new Class<?>[]{LevelAccessor.class}, (self, method, arguments) -> switch (method.getName()) {
                    case "registryAccess" -> registries;
                    case "getChunk" -> CHUNK.get();
                    case "getMinY" -> height.getMinY();
                    case "getHeight" -> height.getHeight();
                    default -> throw new UnsupportedOperationException(method.toString());
                });
        var structures = new StructureManager(level, new WorldOptions(seed, false, false), null);
        var biomeFactory = biomeFactory(modern, generator, random, seed);
        var terrain = terrain(modern, generator, structures, random, settings);

        boolean measure = Boolean.getBoolean("patchwork.test.worldgen.measure");
        var cpu = ManagementFactory.getThreadMXBean();
        if (measure && !cpu.isCurrentThreadCpuTimeSupported()) throw new IllegalStateException("thread CPU clock unavailable");
        if (measure) cpu.setThreadCpuTimeEnabled(true);
        var workerNanos = new LongAdder();
        var tasks = new ArrayList<Callable<byte[]>>();
        for (int index = 0; index < count; index++) {
            int x = index % 40 + (index / 400 % 2 == 0 ? -20 : 1100);
            int z = index / 40 - (index / 400 % 2 == 0 ? 20 : 870);
            tasks.add(() -> {
                var chunk = new ProtoChunk(new ChunkPos(x, z), UpgradeData.EMPTY, height, palettes, null);
                CHUNK.set(chunk);
                try {
                    if (BIOMES.get() == null) BIOMES.set(biomeFactory.call());
                    long cpuStart = measure ? cpu.getCurrentThreadCpuTime() : 0;
                    try (var filled = terrain.fill(chunk)) {
                        if (measure) workerNanos.add(cpu.getCurrentThreadCpuTime() - cpuStart);
                        byte[] before = snapshot(chunk);
                        cpuStart = measure ? cpu.getCurrentThreadCpuTime() : 0;
                        filled.surface();
                        if (measure) workerNanos.add(cpu.getCurrentThreadCpuTime() - cpuStart);
                        byte[] after = snapshot(chunk);
                        return ByteBuffer.allocate(before.length + after.length).put(before).put(after).array();
                    }
                } finally {
                    CHUNK.remove();
                }
            });
        }
        try (var workers = Executors.newFixedThreadPool(threads);
             var out = new DataOutputStream(new BufferedOutputStream(Files.newOutputStream(path)))) {
            long start = System.nanoTime();
            for (var result : workers.invokeAll(tasks)) out.write(result.get());
            double seconds = (System.nanoTime() - start) * 1e-9;
            var fills = nativeCount("nativeFills");
            var surfaces = nativeCount("nativeSurfaces");
            System.out.printf("chunks=%d native_fill=%d native_surface=%d%n", count, fills, surfaces);
            if (fills != 0 && Boolean.getBoolean("patchwork.test.worldgen.profile")) {
                var hooks = Class.forName("dev.patchwork.core.runtime.WorldgenHooks");
                System.out.println(hooks.getMethod("profile").invoke(null));
            }
            if (measure) System.out.printf("chunks_per_sec=%.3f worker_cores=%.3f worker_cpu_sec=%.3f%n",
                    count / seconds, workerNanos.sum() * 1e-9 / seconds, workerNanos.sum() * 1e-9);
        }
    }

    static long nativeCount(String method) throws Exception {
        try {
            return (long) Class.forName("dev.patchwork.core.runtime.WorldgenHooks").getMethod(method).invoke(null);
        } catch (ClassNotFoundException absent) {
            return 0;
        }
    }

    private static RandomState createRandom(boolean modern, RegistryAccess registries, NoiseGeneratorSettings settings,
                                            long seed) throws Exception {
        for (var method : RandomState.class.getMethods()) {
            if (!method.getName().equals("create") || method.getParameterCount() != 3) continue;
            var noise = registries.lookupOrThrow(Registries.NOISE);
            if (modern && method.getParameterTypes()[1] == long.class) {
                return (RandomState) method.invoke(null, noise, seed, settings);
            }
            if (!modern && method.getParameterTypes()[0] == NoiseGeneratorSettings.class) {
                return (RandomState) method.invoke(null, settings, noise, seed);
            }
        }
        throw new NoSuchMethodException("RandomState.create");
    }

    private static Callable<BiomeManager> biomeFactory(boolean modern, NoiseBasedChunkGenerator generator,
                                                        RandomState random, long seed) throws Exception {
        var source = generator.getBiomeSource();
        long zoom = BiomeManager.obfuscateSeed(seed);
        if (modern) {
            var method = source.getClass().getMethod("createCachingResolver", RandomState.class);
            var constructor = BiomeManager.class.getConstructors()[0];
            return () -> (BiomeManager) constructor.newInstance(method.invoke(source, random), zoom);
        }
        var samplerMethod = RandomState.class.getMethod("sampler");
        Object sampler = samplerMethod.invoke(random);
        var getBiome = source.getClass().getMethod("getNoiseBiome", int.class, int.class, int.class, samplerMethod.getReturnType());
        var constructor = BiomeManager.class.getConstructors()[0];
        Class<?> resolver = constructor.getParameterTypes()[0];
        return () -> (BiomeManager) constructor.newInstance(Proxy.newProxyInstance(resolver.getClassLoader(),
                new Class<?>[]{resolver}, (self, method, values) -> getBiome.invoke(source, values[0], values[1], values[2], sampler)), zoom);
    }

    private static Terrain terrain(boolean modern, NoiseBasedChunkGenerator generator, StructureManager structures,
                                   RandomState random, NoiseGeneratorSettings settings) throws Exception {
        Blender blender = Blender.empty();
        Set<?> possible = generator.getBiomeSource().possibleBiomes();
        NoiseSettings noise = settings.noiseSettings();
        if (modern) {
            try {
                Class.forName("dev.patchwork.core.runtime.WorldgenHooks")
                        .getMethod("prepare", GENERATOR, RandomState.class, StructureManager.class)
                        .invoke(null, generator, random, structures);
            } catch (ClassNotFoundException off) {

                if (Boolean.getBoolean("patchwork.test.worldgen.requireNative")) throw off;
            }
            var create = method("createNoiseChunk", ChunkAccess.class, StructureManager.class,
                    Blender.class, RandomState.class, NoiseSettings.class);
            var fill = method("doFill", NoiseChunk.class, ChunkAccess.class);
            Class<?> ruleClass = Class.forName("net.minecraft.world.level.levelgen.material.rule.MaterialRule");
            var rule = ((net.minecraft.core.Holder<?>) NoiseGeneratorSettings.class.getMethod("materialRule").invoke(settings)).value();
            var surface = method("buildSurface", ChunkAccess.class, NoiseChunk.class,
                    RandomState.class, BiomeManager.class, Set.class, ruleClass);
            return chunk -> {
                var nc = (NoiseChunk) create.invoke(generator, chunk, structures, blender, random, noise);
                fill.invoke(generator, nc, chunk);
                return new Filled() {
                    @Override public void surface() throws Exception {
                        surface.invoke(generator, chunk, nc, random, BIOMES.get(), possible, rule);
                    }

                    @Override public void close() throws Exception {
                        ((AutoCloseable) (Object) nc).close();
                    }
                };
            };
        }
        int cell = (int) NoiseSettings.class.getMethod("getCellHeight").invoke(noise);
        var fill = method("doFill", Blender.class, StructureManager.class, RandomState.class, ChunkAccess.class, int.class, int.class);
        var surface = method("buildSurface", ChunkAccess.class, WorldGenerationContext.class, RandomState.class,
                StructureManager.class, BiomeManager.class, Blender.class, Set.class);
        return chunk -> {
            fill.invoke(generator, blender, structures, random, chunk, noise.minY() / cell, noise.height() / cell);
            return () -> {
                chunk.setPersistedStatus(ChunkStatus.BIOMES);
                surface.invoke(generator, chunk, new WorldGenerationContext(generator, chunk), random, structures, BIOMES.get(), blender, possible);
            };
        };
    }

    private static Method method(String name, Class<?>... types) throws Exception {
        var method = GENERATOR.getDeclaredMethod(name, types);
        method.setAccessible(true);
        return method;
    }

    static byte[] snapshot(ChunkAccess chunk) throws Exception {
        var states = ByteBuffer.allocate(chunk.getHeight() * 1024);
        for (var section : chunk.getSections()) {
            for (int y = 0; y < 16; y++) for (int z = 0; z < 16; z++) for (int x = 0; x < 16; x++) {
                states.putInt(Block.BLOCK_STATE_REGISTRY.getId(section.getBlockState(x, y, z)));
            }
        }
        var digest = MessageDigest.getInstance("SHA-256");
        var hashes = ByteBuffer.allocate(96).put(digest.digest(states.array()));
        for (var type : MAPS) {
            var raw = chunk.getOrCreateHeightmapUnprimed(type).getRawData();
            var data = ByteBuffer.allocate(raw.length * 8);
            for (long value : raw) data.putLong(value);
            hashes.put(digest.digest(data.array()));
        }
        return hashes.array();
    }

    private interface Terrain {
        Filled fill(ProtoChunk chunk) throws Exception;
    }

    private interface Filled extends AutoCloseable {
        void surface() throws Exception;
        @Override default void close() throws Exception {}
    }
}
