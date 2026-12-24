# Native MKW reference notes

PokeDinner-a-Eglantine-Fork was inspected at `393a851` on branch master:
https://git.eden-emu.dev/Franseven/PokeDinner-a-Eglantine-Fork/commits/branch/master

- `b41c41d32e1a209573b6e8f8df4627af4020240d`: MoltenVK shader output typing must handle unused render targets. The native port's `rt_answers` already skips null `R.rt.color` entries, so this patch is not directly applicable.
- `2d14cee8f1efa770c9befb6ba2823a4c43cc3a8c`: Switch 2 built-in font types use the SharedFontType numbering (0 through 5), passed through by the SDK. The new font service returns decoded TrueType/OpenType data, rather than the BFTTF wrapper expected by the older shared-font path. The native port's shared_font.c still implements the older path; data ownership and SDK interfaces need checking before adding the Switch 2 path.
- `1dd40d8`: merges an Apple silicon hypervisor execution backend. This is a separate execution architecture from the native port's rewritten game code; its existence does not establish Metal shader compatibility.

The fork's GPL graphics implementation is a reference for behavior, not vendored into the native MIT runtime. Neither of the two focused changes above resolves the unsupported attribute 0x5C diagnostics found in the native Ampere frontend.

Vivsi1/Eden-NS2-Android was inspected at `1278c6a7c1d8f0e8af98586c2acb63895ca2379d`:
https://github.com/Vivsi1/Eden-NS2-Android
Its README reports MKW 1.8.0 playable with slow loading and missing task/mesh geometry. It uses the Eden Vulkan path; this is not evidence of complete task/mesh support for Metal.

The attribute 0x5C diagnosis comes from Mesa NAK, commit `b5b73e5964bee5d9cdc2b7e813e791d948094e75`: `nak_private.h` names it VPRS_TABLE_INDEX, and `nak_nir.c` maps PRIMITIVE_SHADING_RATE to it on SM86. The native full-rate shading path removes only scalar static AST stores to that output, leaving other attributes and instruction addresses unchanged. Other unsupported attribute accesses still fail.


### User-supplied nxnative PRs (checked 2026-11-02)

- Main HEAD remains `65501fbbaf8526f7aab0a1edd028135888590f8e`.
- [PR #983](https://github.com/seedds/nxnative/pull/983), pinned HEAD `b124b24` (mesh implementation `5ee98b6`, prerequisite Ampere changes `7390446`). MIT. `tools/dmsh_meshstage.py` is vendored from that revision with its copyright/license retained. Its compute stage-memory layout and Metal object/mesh wrapper are used by prepare_ampere_jobs.py and wrap_mesh_stage.py. No GPL frontend was imported.
- [PR #981](https://github.com/seedds/nxnative/pull/981) supplies Ampere fixes; #983 includes its rebased prerequisite. Keep the older external frontend intact for comparison, and use the separate PR checkout for mesh jobs.
- [PR #1003](https://github.com/seedds/nxnative/pull/1003) changes only Bananza's GPU timestamp profile and docs. Relevant performance context, not a mesh implementation. Do not blindly apply a different game's profile.

Local evidence: all25 private task/mesh shaders translate with the PR frontend, all25 wrapped Metal libraries compile, and our service produces all25 with no unfillable driver reads/unknown storage registers. A synthetic GPU test (tests/make_mesh_probe.py + mesh_probe.m) checks the task number -> payload -> mesh output -> raster chain and passes256 pixels. This is not native game integration: the runtime's mesh replay guard remains in place.

### kartnative rendering integration (2026-11-02)

Inspected https://github.com/pahorema/kartnative at
`47f2d1d5c8298a562190dd0493da8a4eb18e4626` (MIT, copyright 2026 seedds;
notice retained in `third_party/d2r_gfx/KARTNATIVE_LICENSE`). Imported its
`nvn_tex.c` sparse storage geometry (without the unrelated texture-buffer helper),
`nvn_sparse_tex.h/.m`, and adapted `tests/sparse_tex.m`. The host adapter uses
this port's per-64-KiB physical-page table and upload batch. CPU and GPU GOB
addressing now exchange Switch 2 offset bits 5/6; GPU region conversion also
uses the padded sparse row width. Shared physical tiles, per-layer mip tails,
and GPU-written sparse targets are implemented by the imported component.

Standalone actual GPU checks: sparse module 36/36, including mapped/unmapped
tiles, rewritten pages, tails, cross-texture physical sharing, GPU-written
R8 contents and lost-page diagnostics. The independent fixed GOB fixture checks
2,560 bytes across CPU read/write, GPU upload and GPU region read/write.
These checks do not establish correct full-game rendering.

### Dump folder importer (copy)

`scripts/import_dump.py` is a copy of `games/totk/scripts/import_dump.py` at `17f79ddc`, unchanged. `build_mkw.py --dump` runs it to
pack a dumped game folder's RomFS (no NCA) into `romfs.bin` the way the Switch 2 games do.

### MKW color and frame-time references (2026-12-23)

- **Termina** traced incorrect tonemapping to how its Vulkan cache joins 2D render targets into the 32³ LUT. The targets use offsets `base + (z / 16) * 0x20000 + (z % 16) * 0x200`. It preserves sibling planes during alias invalidation and bounds each target footprint by its last GOB. The local Metal backend already sets `depthPlane` for explicit 3D attachment views. A local test should write distinct values through all 32 address-aliased 2D targets and read them through the 3D texture to check the separate address aliasing path. Termina is GPL-3.0. Its sparse mip trimming is a separate visual-quality tradeoff. [Commit](https://github.com/Helloflixofficial/Termina/commit/0086c57e680ef6e6c240a4f6158c221693b19f3f) · [LUT test](https://github.com/Helloflixofficial/Termina/blob/0086c57e680ef6e6c240a4f6158c221693b19f3f/crates/vulkan/src/texture_cache/tests.rs#L3454) · [License](https://github.com/Helloflixofficial/Termina/blob/0086c57e680ef6e6c240a4f6158c221693b19f3f/LICENSE)
- **No Lag Kart** (MIT) reports 56→60, 46→60 and 21→30 FPS for one, two and four players in MKW 1.8.0 on an M2 Pro with 16 GB. The same-machine comparison with nxnative `b06f4e0e` used two runs per build of one docked race, with audio off and scripted extra players. The local `mesh_tasks_draw` ends the pass around each task/mesh draw. This makes No Lag Kart's pass merging (`0ebb2fe4`, `8f3c0077`, `fdc787c6`) a candidate after verifying attachment and hazard compatibility. Its layered cube filter measured 386→296 µs in a Metal harness, with bit-identical texels at the tested sizes. Its 128 MB upload ring cut transition frames by 20–28 ms under the tested settings. The project still reports 70–115 ms at scene cuts. [Benchmark](https://github.com/kingbumi31/no-lag-kart/blob/033cbe594bf8e0553320bc1dc343869921b541d2/README.md#how-much-better-than-nxnative) · [Patch log](https://github.com/kingbumi31/no-lag-kart/blob/033cbe594bf8e0553320bc1dc343869921b541d2/mkw/TRIAGE.md) · [Cube filter](https://github.com/kingbumi31/no-lag-kart/commit/55fcb2cd4991add597df0512d5fe54349f3b3bd8) · [Upload ring](https://github.com/kingbumi31/no-lag-kart/commit/1ec15ff8f9606b50b93bea36172d53a7127bd31a)
- **Kartography** (MIT) reports 56.7 presented FPS and 4.40 GB peak in 1.8.0 handheld sessions on a MacBook Neo (A18 Pro, 8 GB), with 28 frames over 100 ms attributed to first-pass pipeline builds. Its separate 300-frame race windows on the same machine report 32.5 FPS for warm 1.0.0 and 58.3 FPS for warm 1.8.0 at 1080p. The current MacNativeGames build pins 1.0.0. `warm_start` can consume local manifests, and `build_mkw.py` currently ships without a startup shader set. Capture local 1.0.0 manifest rows before testing prewarming. Kartography's compile-only change targets its own Metal 4 archive path. [Performance](https://github.com/MenAtCafe/kartography/blob/c5f8501bed85517fc9e47bfb5d9316b54271a4a0/PERFORMANCE.md) · [Prewarm implementation](https://github.com/MenAtCafe/kartography/commit/5d1f7ffad9b07f3b05f8f899fa509837b8b4a7e2)
- **MKW 1.0.0 references** include mkw-neo, which reports around 4 GB in warm-cache runs on an A18 Pro and uses a hardware-specific 469.9 MB pipeline archive. Its CPU upload gate is a profiling lead, and its texture-softening experiment caused terrain UV errors. Hermit's `switch2mac` branch reports 59.9 FPS versus 46.8 on an M1 Max in one race, including 1.7 versus 5.4 ms for reflection filters and 14.1 versus 11.2 GB memory use. Its MIT host sits alongside a GPL-3.0-or-later shader lowerer. Its optional performance mode skips an environment reflection update, which affects the color and fidelity comparison. [mkw-neo performance](https://github.com/dev-kenn/mkw-neo/blob/a44c64009e74fae6f907107866afda2224484575/PERFORMANCE.md) · [Upload gate](https://github.com/dev-kenn/mkw-neo/commit/00d76d51560d6f595608f4b77e97b2bf94890651) · [Terrain change](https://github.com/dev-kenn/mkw-neo/commit/d09d9e81c9945fe3f9225d539580232cf512828f) · [Hermit benchmark](https://github.com/azmasm/hermit-builds/blob/16a0af4a4623d2b604457b8f23442aeb46703caa/README.md) · [Hermit notices](https://github.com/azmasm/hermit-builds/blob/16a0af4a4623d2b604457b8f23442aeb46703caa/NOTICE.md)

These results come from the linked projects. Local color and FPS still need an A/B on the same course, game version, render resolution and cache state. Keep first-run pipeline compilation, warm race frame times and scene transitions in separate measurements.

### Same-version nxnative comparisons

- nxnative's MKW base-game rendering series measured submission, replay and GPU changes in Mario Bros. Circuit on an M3 Max. At the handheld 60 FPS cap, its two trials held 60.0 FPS and p95 frame time fell from 27.2 to 19.4 ms against that branch's baseline. The series also changes the shader toolchain and queue semantics. The individual changes are candidates for the parts of the local runtime that profiling identifies. [Series and measurements](https://github.com/seedds/nxnative/pull/2912)
- Its Ampere `.FTZ` change addresses isolated bright pixels where a subnormal lighting weight passed a comparison and the reciprocal overflowed. The local `AFset` and `AFsetp` still omit this flag. A screen-wide tint calls for checking the LUT write and sample path separately. [Shader comparison fix](https://github.com/seedds/nxnative/commit/84dea69835414b18a4351cd45054bb611e0e3185)
- Adapted the idea from nxnative's sparse tile upload patch to this fork's CPU block-linear converter. The local sparse path passes CPU-written tiles to `nvn_deswizzle`; the row address is now calculated once and complete GOB segments use fixed 16-byte copies. On this M2 Pro with clang `-O2`, 8,192 BC6H tile conversions cycling through 1,024 synthetic 64 KiB inputs took a median 839.3 ms before and 38.5 ms after, across six trials per build with equal checksums. The regression compares bytes against the bounded decoder and checks swizzle padding for BC6H tiles, sparse array levels and odd-width R8 volumes. ASan and UBSan passed for both GOB orders, and the native MKW check passed the Switch 2 GOB fixture and all 36 sparse texture GPU checks. This measures CPU conversion cost. [Upstream texture patch and measurements](https://github.com/seedds/nxnative/pull/3052)

Both signed 1.0.0 apps reached Mario Bros. Circuit in a docked 50cc Grand Prix on the same M2 Pro. With copies of the same warmed shader cache, the roughly ten-second driving samples measured 27.42 and 27.30 presented FPS for baseline and optimized builds, with GPU medians of 34.67 and 35.04 ms. In the optimized cold run the largest title-scene interval was 92.7 s, including 56.7 s of synchronous shader translation and 35.7 s of library and pipeline creation. Both race captures show washed-out scenery in bright areas. Console color parity and the 32-slice LUT aliasing path still need direct tests.

### First-invocation counter stores

`StructuredIr/FirstStoreHoist.cs` comes from [nxnative bb260083](https://github.com/seedds/nxnative/commit/bb2600836bfb73bea58dc830b3829a5bf9dbc8c9) under the vendored MIT license. The local IR marks call outputs as address-taken and uses the existing compute storage ABI at c0+0x310. The service carries the recognized stores into Metal reflection and the host queues them before dispatch. The captured 1.0.0 scenery kernel `2ce9071c2f22d74f` now reports four stores in its original order on storage slot 2. The previously built kernel reset that slot from inside the dispatch, where another threadgroup could append before the reset. See [the upstream scenery investigation](https://github.com/seedds/nxnative/blob/main/dm/games/0400C3F00006E000/README.md#vanishing-scenery).

The first local implementation stalled replay to read the three indirect grid dimensions before resetting counters. With the same warmed shader cache on the M2 Pro, replay logged 977 indirect readbacks through the roughly 1,200-frame handheld title run. Moving those resets into a Metal compute dispatch reduced the count to zero. The GPU snapshots the grid before resetting any buffer so that both dispatches use the original dimensions even if they share a buffer. `probe-gpu-indirect` checks that a zero grid leaves the target untouched and that aliasing preserves the original grid for a live dispatch.

In title frames 850–1000, both warm runs presented about 30 FPS at the game's two-tick interval. Presented frame interval p95 went from 41.67 to 33.33 ms. The signed app packaged 1,192 locally collected shaders with `--shader-cache`. Starting with an empty app profile, synchronous translation across the first 600 frames took 0.34 s, versus 115.63 s in the cold trial without a seed. That comparison also includes the GPU reset change and uses the macOS Metal cache. A change to the translation chain creates a separate translation cache.

The signed app reached and drove on Mario Bros. Circuit in handheld mode with zero indirect readbacks. In frames 4520–4850, GPU time p50 was 24.87 ms, and five game frames exceeded 100 ms. The largest stall entering the race was 3.19 s, with 1.41 s spent creating Metal libraries and pipelines. The packaged set covers the sampled title but still leaves first-use work in races.

The yellow van and bus still disappear and return in consecutive captured title frames with warm shaders. Separate runs reproduced it with the sample-count visibility override, with CPU readback for indirect compute, and with CPU readback for all indirect commands and the base-instance shader rewrite disabled. The disappearance also occurs between frames that keep the 1920×1080 viewport. The upstream scenery fix does not account for those captures. nxnative also fixed dynamic-resolution oscillation from GPU timestamp gaps, which it reproduced on distant mountains and bridges. [nxnative #1350](https://github.com/seedds/nxnative/pull/1350)
