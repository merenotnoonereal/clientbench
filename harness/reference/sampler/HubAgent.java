import java.io.*;
import java.lang.instrument.Instrumentation;
import java.lang.reflect.*;

public final class HubAgent {
    public static void agentmain(String out, Instrumentation inst) {
        Thread t = new Thread(() -> run(out, inst), "hub-sampler");
        t.setDaemon(true);
        t.start();
    }

    static void run(String out, Instrumentation inst) {
        try (PrintWriter w = new PrintWriter(new BufferedWriter(new FileWriter(out), 1 << 18))) {
            Class<?> mcClass = null;
            for (Class<?> c : inst.getAllLoadedClasses()) if (c.getName().equals("net.minecraft.client.Minecraft")) mcClass = c;
            Object mc = mcClass.getMethod("getInstance").invoke(null);
            Method fps = mcClass.getMethod("getFps"), active = mcClass.getMethod("isWindowActive");
            Object overlay = mcClass.getMethod("getDebugOverlay").invoke(mc);
            Field lf = null;
            for (Class<?> c = overlay.getClass(); lf == null; c = c.getSuperclass())
                try { lf = c.getDeclaredField("frameTimeLogger"); } catch (NoSuchFieldException e) { }
            lf.setAccessible(true);
            Object log = lf.get(overlay);
            Class<?> lc = log.getClass();
            Field fs = lc.getDeclaredField("start"), fz = lc.getDeclaredField("size"), fa = lc.getDeclaredField("samples");
            fs.setAccessible(true); fz.setAccessible(true); fa.setAccessible(true);
            long[][] s = (long[][]) fa.get(log);
            int cap = s.length, prev = fs.getInt(log) + fz.getInt(log);
            boolean full = fz.getInt(log) == cap;
            if (full) prev = fs.getInt(log);
            w.println("# wall_ms frame_ns | F wall_ms getFps windowActive pollGapMs");
            long lastPoll = System.nanoTime(), nextInfo = 0, gap = 0;
            while (true) {
                Thread.sleep(5);
                long now = System.nanoTime(), wall = System.currentTimeMillis();
                gap = Math.max(gap, now - lastPoll);
                lastPoll = now;
                int st = fs.getInt(log), sz = fz.getInt(log);
                if (sz < cap) {
                    if (st + sz < prev || full) { prev = 0; full = false; }
                    for (; prev < st + sz; prev++) { w.print(wall); w.print(' '); w.println(s[prev % cap][0]); }
                } else {
                    if (!full) { for (int i = prev; i < cap; i++) { w.print(wall); w.print(' '); w.println(s[i][0]); } prev = 0; full = true; }
                    for (; prev != st; prev = (prev + 1) % cap) { w.print(wall); w.print(' '); w.println(s[prev][0]); }
                }
                if (now > nextInfo) {
                    nextInfo = now + 1_000_000_000L;
                    w.println("F " + wall + " " + fps.invoke(mc) + " " + active.invoke(mc) + " " + gap / 1_000_000);
                    gap = 0;
                    w.flush();
                }
            }
        } catch (Throwable t) {
            try (PrintWriter e = new PrintWriter(new FileWriter(out + ".error"))) { t.printStackTrace(e); } catch (IOException x) { }
        }
    }
}
