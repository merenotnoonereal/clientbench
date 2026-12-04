package dev.patchwork.core.test;

import java.io.BufferedOutputStream;
import java.lang.management.ManagementFactory;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import jdk.jfr.Configuration;
import jdk.jfr.Recording;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;

import com.mojang.serialization.Lifecycle;
import net.minecraft.SharedConstants;
import net.minecraft.commands.Commands;
import net.minecraft.gametest.framework.GameTestServer;
import net.minecraft.server.Bootstrap;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.WorldLoader;
import net.minecraft.server.WorldStem;
import net.minecraft.server.level.ChunkResult;
import net.minecraft.server.packs.repository.PackRepository;
import net.minecraft.server.packs.repository.ServerPacksSource;
import net.minecraft.server.permissions.PermissionSet;
import net.minecraft.world.Difficulty;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.LevelSettings;
import net.minecraft.world.level.WorldDataConfiguration;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.status.ChunkStatus;
import net.minecraft.world.level.levelgen.WorldGenSettings;
import net.minecraft.world.level.levelgen.WorldOptions;
import net.minecraft.world.level.levelgen.presets.WorldPresets;
import net.minecraft.world.level.storage.LevelDataAndDimensions;
import net.minecraft.world.level.storage.LevelStorageSource;
import net.minecraft.world.level.storage.PrimaryLevelData;

public final class WorldgenServerCheck {
    public static void main(String[] args) {

        try {
            run(args);
        } catch (Exception | LinkageError failure) {
            failure.printStackTrace();
            System.exit(1);
        }
        System.exit(0);
    }

    private static void run(String[] args) throws Exception {
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        var status = ChunkStatus.class.getField(args[0].equals("26.3") ? "TERRAIN" : "SURFACE");
        var target = (ChunkStatus) status.get(null);
        long seed = Long.parseLong(args[1]);
        int count = Integer.parseInt(args[2]);
        var output = Path.of(args[3]);
        var worldFolder = Files.createTempDirectory(Path.of("."), "server-world-");
        var repository = ServerPacksSource.createVanillaTrustedRepository();
        try (var world = LevelStorageSource.createDefault(worldFolder).createAccess("overworld");
             var stem = load(repository, seed)) {
            var constructor = GameTestServer.class.getDeclaredConstructor(Thread.class,
                    LevelStorageSource.LevelStorageAccess.class, PackRepository.class, WorldStem.class,
                    Optional.class, boolean.class, int.class);
            constructor.setAccessible(true);
            var server = constructor.newInstance(Thread.currentThread(), world, repository, stem, Optional.empty(), false, 1);
            var init = GameTestServer.class.getDeclaredMethod("initServer");
            init.setAccessible(true);
            var stop = MinecraftServer.class.getDeclaredMethod("stopServer");
            stop.setAccessible(true);
            try {
                if (!(boolean) init.invoke(server)) throw new IllegalStateException("headless server did not initialize");
                long fillsBefore = WorldgenCheck.nativeCount("nativeFills");
                long surfacesBefore = WorldgenCheck.nativeCount("nativeSurfaces");
                boolean measure = Boolean.getBoolean("patchwork.test.worldgen.measure");
                String jfr = System.getProperty("patchwork.test.worldgen.jfr");
                try (var recording = jfr == null ? null : new Recording(Configuration.getConfiguration("profile"))) {
                    if (recording != null) recording.start();
                    var before = measure ? workerCpu() : Map.<Long, Long>of();
                    long start = System.nanoTime();
                    generate(server, target, count, output);
                    double seconds = (System.nanoTime() - start) * 1e-9;
                    if (measure) {
                        var after = workerCpu();
                        long nanos = after.entrySet().stream().mapToLong(e ->
                                e.getValue() - before.getOrDefault(e.getKey(), 0L)).sum();
                        System.out.printf(Locale.ROOT, "chunks_per_sec=%.3f worker_cores=%.3f worker_cpu_sec=%.3f%n",
                                count / seconds, nanos * 1e-9 / seconds, nanos * 1e-9);
                    }
                    if (recording != null) {
                        recording.stop();
                        recording.dump(Path.of(jfr));
                    }
                }
                if (Boolean.getBoolean("patchwork.test.worldgen.profile") && WorldgenCheck.nativeCount("nativeFills") > 0) {
                    var hooks = Class.forName("dev.patchwork.core.runtime.WorldgenHooks");
                    System.out.println(hooks.getMethod("profile").invoke(null));
                }
                System.out.printf("server_chunks=%d native_fill=%d native_surface=%d%n", count,
                        WorldgenCheck.nativeCount("nativeFills") - fillsBefore,
                        WorldgenCheck.nativeCount("nativeSurfaces") - surfacesBefore);
            } finally {
                stop.invoke(server);
            }
        }
    }

    private static Map<Long, Long> workerCpu() {
        var threads = ManagementFactory.getThreadMXBean();
        if (!threads.isThreadCpuTimeSupported()) throw new IllegalStateException("worker CPU time unavailable");
        if (!threads.isThreadCpuTimeEnabled()) threads.setThreadCpuTimeEnabled(true);
        var readings = new HashMap<Long, Long>();
        for (var info : threads.getThreadInfo(threads.getAllThreadIds())) {
            if (info == null || !info.getThreadName().startsWith("Worker-Main-")) continue;
            long nanos = threads.getThreadCpuTime(info.getThreadId());
            if (nanos >= 0) readings.put(info.getThreadId(), nanos);
        }
        if (readings.isEmpty()) throw new IllegalStateException("no worldgen worker threads to measure");
        return readings;
    }

    private static WorldStem load(PackRepository repository, long seed) {
        var packs = new WorldLoader.PackConfig(repository, WorldDataConfiguration.DEFAULT, true, false);
        var config = new WorldLoader.InitConfig(packs, Commands.CommandSelection.DEDICATED, PermissionSet.ALL_PERMISSIONS);
        return WorldLoader.load(config, data -> {
            var input = data.getClass().getRecordComponents()[2].getAccessor();
            net.minecraft.core.HolderLookup.Provider registries;
            try {
                registries = (net.minecraft.core.HolderLookup.Provider) input.invoke(data);
            } catch (ReflectiveOperationException e) {
                throw new IllegalStateException(e);
            }
            var dims = WorldPresets.createNormalWorldDimensions(registries);
            var baked = dims.bake(data.datapackDimensions().lookupOrThrow(net.minecraft.core.registries.Registries.LEVEL_STEM));
            var level = new LevelSettings("Patchwork worldgen check", GameType.SURVIVAL,
                    new LevelSettings.DifficultySettings(Difficulty.NORMAL, false, false), false, data.dataConfiguration());
            var world = new PrimaryLevelData(level, baked.specialWorldProperty(), Lifecycle.stable());
            var gen = new WorldGenSettings(new WorldOptions(seed, true, false), dims);
            var cookie = new LevelDataAndDimensions.WorldDataAndGenSettings(world, gen);
            return new WorldLoader.DataLoadOutput<>(cookie, baked.dimensionsRegistryAccess());
        }, (manager, resources, layers, data) -> {
            resources.updateComponentsAndStaticRegistryTags();
            return new WorldStem(manager, resources, layers, data);
        }, Runnable::run, Runnable::run).join();
    }

    private static void generate(GameTestServer server, ChunkStatus status, int count, Path output) throws Exception {
        var chunks = server.overworld().getChunkSource();
        try (var out = new BufferedOutputStream(Files.newOutputStream(output))) {
            for (int batch = 0; batch < count; batch += 16) {
                int first = batch;
                var requests = CompletableFuture.supplyAsync(() -> {
                    var pending = new ArrayList<CompletableFuture<ChunkResult<ChunkAccess>>>();

                    for (int i = first; i < Math.min(count, first + 16); i++) {
                        pending.add(chunks.getChunkFuture(32 + i % 32, 29 + i / 32, status, true));
                    }
                    return pending;
                });
                var done = requests.thenCompose(pending ->
                        CompletableFuture.allOf(pending.toArray(CompletableFuture[]::new)));
                server.managedBlock(done::isDone);
                done.join();
                var pending = requests.join();
                for (var future : pending) {
                    var result = future.join();
                    var chunk = result.orElseThrow(() -> new IllegalStateException(result.getError()));
                    out.write(WorldgenCheck.snapshot(chunk));
                }
            }
        }
    }
}
