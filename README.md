# ClientBench

Open, reproducible FPS benchmarks of Minecraft Java clients, compared with vanilla on the same PC.

**Live site and leaderboard: https://clientbench.org/**

> **Disclosure:** ClientBench is run by the developer of [Patchwork](https://patchworkclient.com), one of the tested clients. Every result links its raw frame times, so you can check it yourself.

## Results

Minecraft 26.3, method 0.3. One machine so far: AMD Ryzen 5 4500, NVIDIA GeForce RTX 5060, 16 GB RAM (1 submission). Score: 100 = vanilla, 200 = twice as good.

| # | Client | Score | Avg FPS vs vanilla | 1% low vs vanilla | Stutter time vs vanilla |
|---|--------|------:|------:|------:|------:|
| 1 | Patchwork 0.7.14 (maintainer's client) | 213 | +121% | +128% | +73% |
| 2 | Lunar Client 2.23.29 | 172 | +108% | +66% | +26% |
| 3 | Sodium pack (Sodium 0.9.3, Lithium, FerriteCore) | 143 | +41% | +53% | +30% |
| 4 | OneClient 2.14.0 | 116 | +32% | +11% | -5% |
| – | Vanilla (baseline) | 100 | +0% | +0% | +0% |

Per-scene numbers and confidence intervals: [full leaderboard](https://clientbench.org/). Raw frame times for every run: [Releases](https://github.com/merenotnoonereal/clientbench/releases).

Visual parity checks (screenshots compared against vanilla) are still pending, so a client could be gaining FPS by lowering visual quality. Results are marked "pending" until that's done.

## Method

- Every client joins the same frozen world on a local server, and a datapack moves the camera along an identical path. Nothing is injected into the client.
- Frame times are captured outside the game with PresentMon, after warm-up, over 5 measured passes per scene; the median is reported, with a 95% confidence interval for average FPS.
- The score combines average FPS (40%), 1% low (40%) and stutter time (20%), each relative to vanilla on the same PC, averaged across scenes.

Full details: [Method page](https://clientbench.org/method.html) and [harness/CAPTURE.md](harness/CAPTURE.md).

## Run it yourself

The capture harness is still being built. [harness/CAPTURE.md](harness/CAPTURE.md) describes how it works; the scripts in `harness/reference/` are the maintainer's working scripts and need adapting to your PC. Test worlds with SHA-256 checksums are in [Releases](https://github.com/merenotnoonereal/clientbench/releases).

## Submit results

Ran it on your own hardware? See [contribute](https://clientbench.org/contribute.html) and open a [result submission](https://github.com/merenotnoonereal/clientbench/issues/new/choose). Low-end machines and laptops are the most useful.

## License

Code: MIT. Results data: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) — reuse it freely, just credit ClientBench.
