import java.nio.file.Path;
import java.util.*;
import jdk.jfr.consumer.*;

public class Worldgen {
    static final String TASKS = "net.minecraft.world.level.chunk.status.ChunkStatusTasks";
    static final String GEN = "net.minecraft.world.level.levelgen.NoiseBasedChunkGenerator";

    public static void main(String[] args) throws Exception {
        int top = args.length > 1 ? Integer.parseInt(args[1]) : 12;
        Map<String, Long> stage = new TreeMap<>(), thread = new TreeMap<>();
        Map<String, Map<String, Long>> selfByStage = new HashMap<>();
        Map<String, Map<String, Long>> inclusiveByStage = new HashMap<>();
        long total = 0, nativeSamples = 0;
        try (RecordingFile f = new RecordingFile(Path.of(args[0]))) {
            while (f.hasMoreEvents()) {
                RecordedEvent e = f.readEvent();
                String type = e.getEventType().getName();
                boolean nat = type.equals("jdk.NativeMethodSample");
                if (!nat && !type.equals("jdk.ExecutionSample")) continue;
                RecordedStackTrace st = e.getStackTrace();
                RecordedThread t = e.getThread(nat ? "sampledThread" : "sampledThread");
                if (st == null || t == null) continue;
                String tn = t.getJavaName() == null ? "?" : t.getJavaName().replaceAll("-\\d+$", "-N");
                List<RecordedFrame> frames = st.getFrames();

                if (nat && frames.stream().noneMatch(fr -> name(fr).startsWith("dev.nativegen."))) continue;
                long w = nat ? 2 : 1;
                total += w;
                if (nat) nativeSamples += w;
                thread.merge(tn, w, Long::sum);
                String s = classify(frames, tn);
                stage.merge(s, w, Long::sum);
                String self = frames.isEmpty() ? "?" : name(frames.get(0)) + (nat ? " [native]" : "");
                selfByStage.computeIfAbsent(s, k -> new HashMap<>()).merge(self, w, Long::sum);
                Set<String> seen = new HashSet<>();
                for (RecordedFrame fr : frames) {
                    String n = name(fr);
                    if (seen.add(n)) inclusiveByStage.computeIfAbsent(s, k -> new HashMap<>()).merge(n, w, Long::sum);
                }
            }
        }
        System.out.printf("CPU samples: %d (%d in nativegen native code)%n%n", total, nativeSamples);
        System.out.println("By thread group:");
        print(thread, total, 10);
        System.out.println("\nBy chunk-generation stage (all threads):");
        print(stage, total, 40);
        List<Map.Entry<String, Long>> stages = new ArrayList<>(stage.entrySet());
        stages.sort(Map.Entry.<String, Long>comparingByValue().reversed());
        for (var se : stages.subList(0, Math.min(8, stages.size()))) {
            System.out.printf("%n== %s (%.1f%%): hottest methods (self)%n", se.getKey(), 100.0 * se.getValue() / total);
            print(selfByStage.get(se.getKey()), total, top);
            System.out.printf("   inclusive (method or its callees on the stack)%n");
            Map<String, Long> inc = new HashMap<>(inclusiveByStage.get(se.getKey()));
            inc.keySet().removeIf(k -> !k.startsWith("net.minecraft.") || k.startsWith(TASKS) || k.contains("$$Lambda")
                    || k.contains("lambda$") || k.startsWith("net.minecraft.util.thread.") || k.startsWith("net.minecraft.server.level.")
                    || k.startsWith("net.minecraft.TracingExecutor") || k.startsWith("net.minecraft.util.Util"));
            print(inc, total, top);
        }
    }

    static String name(RecordedFrame f) {
        RecordedMethod m = f.getMethod();
        return m == null ? "?" : m.getType().getName() + "." + m.getName();
    }

    static String classify(List<RecordedFrame> frames, String thread) {
        String task = null, gen = null;
        boolean aquifer = false, nativeDensity = false, vanillaFinal = false, beard = false, blend = false;
        for (int i = frames.size() - 1; i >= 0; i--) {
            String n = name(frames.get(i));
            if (n.startsWith(TASKS + ".")) {
                String m = n.substring(TASKS.length() + 1);
                if (!m.startsWith("lambda$")) task = m;
            } else if (n.startsWith(GEN + ".")) {
                String m = n.substring(GEN.length() + 1);
                if (!m.startsWith("lambda$")) gen = m;
            }
            if (n.startsWith("net.minecraft.world.level.levelgen.NoiseBasedAquifer") || n.startsWith("net.minecraft.world.level.levelgen.Aquifer")) aquifer = true;
            if (n.startsWith("dev.nativegen.Native.")) nativeDensity = true;
            if (n.equals("net.minecraft.world.level.levelgen.densityfunction.DensitySampler$Bound.sampleVolume")) vanillaFinal = true;
            if (n.startsWith("net.minecraft.world.level.levelgen.Beardifier")) beard = true;
            if (n.startsWith("net.minecraft.world.level.levelgen.blending.")) blend = true;
        }
        if (task == null && gen != null) {

            task = switch (gen) {
                case "doCreateBiomes", "createBiomes" -> "generateBiomes";
                default -> "buildTerrain";
            };
        }
        if (task == null) {
            for (RecordedFrame fr : frames) {
                String n = name(fr);
                if (n.startsWith("net.minecraft.world.level.chunk.ChunkGenerator.") || n.startsWith("net.minecraft.world.level.chunk.ChunkAccess.fillBiomesFromNoise"))
                    return n.contains("Biome") ? "generateBiomes" : "other ChunkGenerator (" + n.substring(n.lastIndexOf('.') + 1) + ")";
            }
            if (thread.startsWith("Worker-Main") || thread.startsWith("Server thread")) {
                for (RecordedFrame fr : frames) {
                    String n = name(fr);
                    if (n.startsWith("net.minecraft.world.level.lighting.")) return "light (engine)";
                    if (n.startsWith("net.minecraft.world.level.chunk.storage.") || n.startsWith("net.minecraft.nbt.")) return "chunk I/O + serialization";
                }
            }
            return "other (" + thread + ")";
        }
        if (!task.equals("buildTerrain")) return task;
        if (gen != null && gen.equals("buildTerrain")) gen = null;
        if (gen == null) return "buildTerrain/other";
        if (gen.equals("doFill")) {
            if (nativeDensity) return "buildTerrain/doFill: final_density (native)";
            if (vanillaFinal) return "buildTerrain/doFill: final_density (vanilla" + (beard ? ", structures" : blend ? ", blending" : "") + ")";
            if (aquifer) return "buildTerrain/doFill: aquifer";
            return "buildTerrain/doFill: block placement";
        }
        return "buildTerrain/" + gen;
    }

    static void print(Map<String, Long> m, long total, int n) {
        if (m == null) return;
        m.entrySet().stream().sorted(Map.Entry.<String, Long>comparingByValue().reversed()).limit(n)
                .forEach(e -> System.out.printf("  %6.1f%%  %7d  %s%n", 100.0 * e.getValue() / total, e.getValue(), e.getKey()));
    }
}
