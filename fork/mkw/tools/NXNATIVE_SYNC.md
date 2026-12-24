# MKW 与 nxnative 对齐清单

本轮以 nxnative `main` 的 `74cb334775e0af05cefefc0df23ad1b1543977a8` 为查阅终点，以本项目 `92e8b7b5c58d8ae09de64e276f85297b812cd1da` 和工作区已实测的天空修复为比较对象。表中的本机验收范围是 **MKW 1.0.0（上游 v0）和 Apple M2 Pro**。来自 1.8.0、1.9.0 或其他机型的结果可用于选择复测项目。 [nxnative 快照](https://github.com/seedds/nxnative/tree/74cb334775e0af05cefefc0df23ad1b1543977a8) · [上游 MKW 实测记录](https://github.com/seedds/nxnative/blob/74cb334775e0af05cefefc0df23ad1b1543977a8/dm/games/0400C3F00006E000/README.md) · [本地版本锁](../assets/expected-v1.0.0.json)

本项目的 Git 上游仍是 `ly05010419/MacNativeGames`，继续通过 `fork/sync.py` 回放发布分支。nxnative 是着色器前端的来源和 Metal 实现的对照。其前端基底记录为 PR #983 的 `b124b24a0af5ca9f96a15f92482357bb28d55573`，随后已移植首线程计数器重置。要更新前端基底，应同时核对 `dmsh_xlate`、`ryujinx` 和本地服务的反射字段、绑定 ABI、着色器缓存指纹。宿主侧按功能移植到 `nvn_mtl.m` 和对应模块，一项一项保留来源和验收记录。 [Fork 维护流程](../../README.md) · [前端来源](../third_party/nxnative/README.md) · [已有来源记录](SOURCE_NOTES.md)

## 首批着色器修复验证

已移植部分颜色输出的深度寄存器计算、Ampere 比较指令的 `.FTZ` 和草丛计数器的派发前初始化。用旧版和新版各重译了本机采集的 1,441 个 MKW 1.0.0 着色器变体，两版都成功。两个草丛内核都新增了 `reg 1, word 2, value 0` 的反射记录，已有的基础景物重置保持一致。深度金字塔的写入源由 R2 改为 R5，延迟光照的 Metal 源码增加了次正规数比较所需的阈值。由构建脚本生成新翻译链标识，首次使用时为新链收集缓存。 [三项上游提交见下表](#优先同步的绘制正确性)

运行 `python3.14 fork/mkw/tests/check_shader_alignment.py <外部构建目录>/mkw/build` 可复跑 11 个合成用例，覆盖深度输出、带和不带 `.FTZ` 的比较，以及可安全提取与必须留在着色器中的初始化。 [回归用例](../tests/check_shader_alignment.py)

本机 M2 Pro 的新链 `mkw-sm86-66aa323ec9bf1656` 跑过夜间碧姬海滩自由行驶和 50cc 马力欧兄弟赛道起跑直道。两个场景的通道抓帧都用到了深度金字塔、延迟光照和两个草丛内核。两次抓帧中，562 次 task/mesh 存储绑定均取到了实际缓冲区。GPU 间接派发和驱动缓冲区探针分别通过 25 项和 106 项检查。

赛道首次驶过的 120 帧中有 4 帧超过 100 ms，最大约 803 ms，主要开销是新着色器和 Metal 管线的创建。驶过后停在同一路段取样 301 帧，观测到 30.0 游戏帧每秒、GPU 时间中位数 24.55 ms，这一窗口内没有新的着色器翻译、Metal 库或管线创建。夜间灯光遮挡和草丛外观仍需同机位的修前修后对照，帧率也尚无同路线热缓存基准。

## 优先同步的绘制正确性

| 候选 | 本项目对应路径和处理 | 验收 | 上游 |
| --- | --- | --- | --- |
| 部分颜色通道输出后的片元深度 | MKW 的 `TranslatorContext.GetDepthRegister` 按通道数计数。深度应位于每个启用的颜色目标四个寄存器之后，再越过 sample mask。在临时副本复用主项目 OOT 的 `4038b491`，对照编译后，1.0.0 的深度金字塔 `3738806f0474308c`（`OmapTargets=0x100`）在 MSL 只改变了 `gl_FragDepth` 的来源，R2 改为 R5。OOT 合成 fixture 的深度从 0.25 改为 0.75。 | 已完成编译对照。合入后用 GPU 读回复验掩码 `0x10f` 的深度值，并在夜间赛道检查车灯和路灯遮挡。上游夜间路测来自 1.8.0。 | [473c9026](https://github.com/seedds/nxnative/commit/473c90266b293f26c180d79629a9a78030f347d0) · [MKW 夜间确认](https://github.com/seedds/nxnative/blob/74cb334775e0af05cefefc0df23ad1b1543977a8/dm/games/0400C3F00006E000/README.md#180) |
| Ampere 浮点比较的 `.FTZ` | 本地 `AFset` / `AFsetp` 直接比较操作数。按 SM86 的指令标志在比较前把次正规数按零处理。1.0.0 有触发该路径的延迟光照 shader `635061c90d75a8d1`。该修复对应远处细几何上的部分闪亮像素。整体偏色继续用 LUT 写入和取样的独立测试确认。 | 移植 `CompareFtz` 测试。用零、正负次正规数和正常值验证两种比较指令，重编目标 shader，在移动镜头下对比栏杆和道路边缘。 | [84dea698](https://github.com/seedds/nxnative/commit/84dea69835414b18a4351cd45054bb611e0e3185) · [上游测试](https://github.com/seedds/nxnative/blob/74cb334775e0af05cefefc0df23ad1b1543977a8/dm/gfx/tests/test_dmsh_ampere_alu.py) |
| 草丛计数器竞态 | 本地 `FirstStoreHoist` 已为基础树木和灌木的 kernel `2ce9071c2f22d74f` 生成四项重置。1.0.0 的 `a52144763f3f4d33` 和 `9d65b36d2c14177f` 两个草丛 kernel 的 MSL 仍有 dispatch 内清零和后续原子加，反射均没有 `first_store`。上游新一轮变更可折叠不可变 `c[1]` 和不逃逸的块内临时量。 | 移植后核对两个 1.0.0 kernel 均反射 `reg 1, word 2, value 0`，检查重置在实际 dispatch 前执行并且零网格不写，再录制赛道边草丛连续帧。上游已离线检查 1.8.0，实机草丛复测待补。 | [e7946ec1](https://github.com/seedds/nxnative/commit/e7946ec1fcc636f54fc5efdb9e2f85b9ce9756e1) · [上游问题 #3868](https://github.com/seedds/nxnative/issues/3868) |
| 写 image 时的纹理视图类型 | MKW 1.0.0 的阴影贴花读取两张 R8 纹理数组。`image_fast_rid` 按 shader 声明绑定 2D / 2D array 可写视图，保留像素格式和 mip、层偏移。此改动在 Metal 宿主中，沿用同一着色器翻译缓存。 | Apple M2 Pro 上，旧版通过 `texture2d` 向一层 R8 数组视图写入，mip 1 读回 0。修复后 `probe-gpu-storage-view` 的 15,861 项检查通过，覆盖 mip 1/2、相邻层、视图类型缓存和描述符换绑。1.0.0 标题、主菜单及 50cc 马力欧兄弟赛道发车画面中的车底方块消失，赛道上的车身和轮胎投影可见。 | [32335650](https://github.com/seedds/nxnative/commit/32335650600f82eb93e866452e1d19ce8cb04f15) · [上游画面说明](https://github.com/seedds/nxnative/blob/74cb334775e0af05cefefc0df23ad1b1543977a8/docs/reference/rendering.md#image-views-of-the-type-a-shader-declares) |

## 优先同步或测量的帧时改动

| 候选 | 本项目对应路径和处理 | 验收 | 上游 |
| --- | --- | --- | --- |
| GPU 时间戳与动态分辨率 | NVN2 报告写入纳秒，沿用已有 Metal 命令缓冲分段。每段使用 GPU 起止时间，扣除同一提交内相邻缓冲区的空闲间隔。完成时统一写回报告，遮挡计数仍从可见性缓冲区读回。 | 三段 GPU 提交、两个空闲间隔、缺失反馈与报告顺序探针通过。M2 Pro 的 1.0.0 圈赛对照见下文。 | [#1229 / #1350 合入提交](https://github.com/seedds/nxnative/commit/3304d6a0d7edebc4bb5b57c73e6d7b431721c8f5) · [NVN2 时间单位](https://github.com/seedds/nxnative/commit/d6bb5894ce6f4a59c82f58717461c7e2d9132cf5) |
| 大块间接绘制的通道拆分、task/mesh 通道划分 | 本地已让 indexed indirect 在 GPU 执行。`count_draw_gpu` 仍会结束 render pass 才能在 GPU 准备计数记录。`mesh_tasks_draw` 也会结束前后的 pass。先测这两处各自的额外 load/store，再分别评估提前准备 draw records 或合并相容通道。 | 计数由 compute 及 draw 产生、材质切换、深度/模板和后续读取都做 GPU 对照。赛道记录每帧因间接绘制或 mesh 产生的 pass、附件读写量、画面差分和 GPU 帧时。 | [a4705fe1](https://github.com/seedds/nxnative/commit/a4705fe1a98df98701973c262ece62e4bf56b6f5) · [上游通道拆分分析](https://github.com/seedds/nxnative/blob/74cb334775e0af05cefefc0df23ad1b1543977a8/docs/reference/rendering.md#indirect-count-multi-draws-split-the-pass-an-earlier-draw-opened) · [本地其他 mesh 参考](SOURCE_NOTES.md#mkw-color-and-frame-time-references-2026-12-23) |
| 动态分辨率目标的堆复用 | 在时间戳改动后，若本机记录到尺寸变化与分配时间相关，再评估复用 render target、纹理组和反馈快照的 heap。上游 M6 对照每 300 帧 residency commit 从 970 到 272，replay CPU p50 从 6.94 到 6.36 ms，GPU 和整帧用时基本相同。 | 确认旧纹理的 GPU 生命周期、跨尺寸 heap 的内容保护和预算。使用同样的动态尺寸序列统计提交次数、驻留量、每帧耗时和峰值。 | [707cac95](https://github.com/seedds/nxnative/commit/707cac957fa8ed7d3d505ed253a55026da210a17) |
| 提交时边拷贝边回放 | `5588e99d` 在 guest 提交复制命令节点时就开始 replay，作用点在本地 `92e8b7b5` Metal render command stream 之前。M3 Max v1.0 的 #2996 不封顶对照，主机模式 76.1 → 81.7 FPS，掌机模式 97.9 → 108.4 FPS，同时出现一次未解释的 2.9 秒长帧。 | 单独核对命令所有权、栅栏和快照时序，再做 A/B/B/A。记录从提交到首命令编码、replay CPU、GPU 空闲、p99 和最长一帧。 | [5588e99d](https://github.com/seedds/nxnative/commit/5588e99da78895b3136a815a170e7f23a917deb1) · [#2996](https://github.com/seedds/nxnative/pull/2996) |
| 赛道首次用到的 Metal 管线 | 本地 `stage_shader_seed` 已能打包着色器翻译和已记录的管线描述，宿主启动时用本地 `MTLBinaryArchive` 预热。用 1.0.0 的实机路线补种子范围，优先收集标题、杯赛菜单、发车阶段用到的管线。上游 1.8.0 驾驶员/载具预热将一个 1.250 s 的首用卡顿压到 0.414 s，准备阶段约增加 3.8 s，仍有遗漏管线。 | 分别记录全冷、只有翻译缓存、管线已热三种启动。核对新建库、管线数、等待时间、启动首帧和赛道入口最大帧。 | [上游预热对照](https://github.com/seedds/nxnative/blob/74cb334775e0af05cefefc0df23ad1b1543977a8/dm/games/0400C3F00006E000/README.md#metal-startup-crash) · [本地构建参数](../README.md#building-the-app) |

[#2912](https://github.com/seedds/nxnative/pull/2912) 整组已关闭且未合并，里面的部分补丁已单独进入 nxnative 主线。把它当作测量和候选索引即可。优先检查能量化的 cube face split/merge、批量清理相邻层、按实际使用省去深度/模板 load/store，以及 rangeless compute 的屏障规则。本地已有 `g_cg` / `g_lay` 和纹理类型缓存 `view_tt`，用 GPU probe、传输量和活跃路径统计判断差额。上游 `6212f018` 的 uniform 逐行边界比较依赖有界绑定和范围证明，应该随翻译链复验。 [上游层合并与立方体路径](https://github.com/seedds/nxnative/blob/74cb334775e0af05cefefc0df23ad1b1543977a8/docs/reference/rendering.md#a-draw-into-the-six-faces-of-a-cube-level-at-once-ran-short-of-threads) · [6212f018](https://github.com/seedds/nxnative/commit/6212f018)

## 已有覆盖及按版本保留的项目

| 项目 | 对齐状态与复测边界 | 来源 |
| --- | --- | --- |
| 半边天空 | 上游 task/mesh 的 c0 存储表修复已移植到工作区的 Metal 宿主和着色器服务。旧版 GPU probe 故障，修复版 106 项通过。1.0.0 奖杯城和阳光铁道共 557 次相关缓冲区绑定读取实际数据，采样画面无原断边。 | [5ae0d9ae](https://github.com/seedds/nxnative/commit/5ae0d9aea5bfb458e31e483aef0a4885f3648046) |
| 基础景物重置和索引间接绘制 | `c591e1f3` 携带首线程计数器重置和 GPU 执行，`92e8b7b5` 让 GPU indexed indirect 继续走本地 render stream。标题交通车辆动画另由 `713fce89` 修复。 | [上游景物说明](https://github.com/seedds/nxnative/blob/74cb334775e0af05cefefc0df23ad1b1543977a8/dm/games/0400C3F00006E000/README.md#vanishing-scenery) · [本地验收记录](SOURCE_NOTES.md#first-invocation-counter-stores) |
| 稀疏页和 CPU 纹理上传 | 本地有 placement sparse、共享物理页的实现和 `65fb21e4` 的 GOB 行复制优化。维持原尺寸和 mip 的前提下，低内存时再查上游大池按需分块与先前本地稀疏页的差额。 | [上游 #3052](https://github.com/seedds/nxnative/pull/3052) · [大池分块](https://github.com/seedds/nxnative/blob/74cb334775e0af05cefefc0df23ad1b1543977a8/docs/reference/nvn-objects.md#large-pools-wrapped-in-chunks) |
| 管线预测与窗口管线档案定时写入 | 本地 `pso_predict_rest` 通过纹理描述预测，已覆盖 `5012821e` 避免提前解析和上传附件的行为。运行中出现的新管线追加到 `pso_user.tsv`，二进制档案由后续预热或填充生成。上游 #3060 针对其运行中定时序列化路径，本项目先统计档案写入与长帧是否重叠。 | [5012821e](https://github.com/seedds/nxnative/commit/5012821eff71f469ec98c307c4ab8d8af23be0c0) · [#3060](https://github.com/seedds/nxnative/pull/3060) |
| VP9 赛后画面偶发崩溃 | 上游 1.0.0 的注册解码缓冲区过早发出信号。本地 `codec_host` 以 ticket 和 `slot.ready` 等待实际解码输出或 EOS。独立运行已有 `tests/codec_host.c` 已确认解码前未发出信号，解码后发出信号。赛后实机循环待验。 | [#3173](https://github.com/seedds/nxnative/pull/3173) · [上游版本记录](https://github.com/seedds/nxnative/blob/74cb334775e0af05cefefc0df23ad1b1543977a8/dm/games/0400C3F00006E000/README.md#rendering) |
| 小纹理渲染后重映射 | 1.8.0 自由行驶船只消失修复。小 GPU staging texture 过阈值检查时会退回普通纹理，跨映射丢掉 GPU 写入。本地 `sparse_tex_new` 也对 GPU 写入路径使用 32 MiB 阈值。先做 512² 写入、重映射至 4096²、含 sRGB view 的测试，再抓 1.0.0 实际大小和物理页复用。 | [4d256070](https://github.com/seedds/nxnative/commit/4d256070b736e17c9ac57daedcf29b510ec06834) · [#3441](https://github.com/seedds/nxnative/issues/3441) |
| 更高游戏版本的专用适配 | 1.8.0 的 SDK 服务和模块、1.9.0 多人切换 active swap chain 和离线 archive batch 重用各有适用条件。按需单独评估版本的导入、模块表、shader 分流、启动和比赛。现有 1.0.0 的本地缓存仍按本项目指纹校验。 | [1.8.0 适配记录](https://github.com/seedds/nxnative/blob/74cb334775e0af05cefefc0df23ad1b1543977a8/dm/games/0400C3F00006E000/README.md#180) · [#4290](https://github.com/seedds/nxnative/pull/4290) · [#4119](https://github.com/seedds/nxnative/pull/4119) |

## 后续增量复查

把已审阅的上游提交、已移植的本地提交和实际验收结果都留在本文件。本轮的 vendor 基底来自 PR 分支，和 nxnative 主线不是祖先关系，查阅终点只是审计游标。下轮使用外部的 nxnative 源码 checkout，重点查看游戏说明及其引用的宿主、工具和测试。

### 2026-12-23 增量审阅

- nxnative 从 `74cb3347` 到 `85304c10` 新增 5 个提交。渲染相关的 `85304c10` 把 SSBO 与附件的重叠检查扩展到非 bindless 绘制。MKW 实机日志确认会续用同一目标的通道，本地 `draw_samples_rt` 只按纹理序号检查直接采样和 image，需按本地的 SBUFP/SBUFU 绑定补上范围检查。先用重叠与不重叠的缓冲区做 GPU 写回对照，再查实际赛道的通道拆分率。 [nxnative 增量](https://github.com/seedds/nxnative/compare/74cb334775e0af05cefefc0df23ad1b1543977a8...85304c10e52bddc47a98f32cd0b837691faa7822) · [缓冲区重叠修复](https://github.com/seedds/nxnative/commit/85304c10e52bddc47a98f32cd0b837691faa7822)
- `1e8feb89` 修复 nxnative 的 MSL 区间分析，当前 MKW 翻译链没有使用其中的 Python 重写器。其余三个提交属于 Velocity 2X、Monolith 相机工具和 nxnative GUI 存档备份。本地 MKW 1.0.0 在自由行驶和比赛抓帧中均使用 `TIMESTAMP_TOP`、`TIMESTAMP` 两类 NVN 报告，GPU 时间戳仍优先于引入更大范围的通道合并。 [区间分析修复](https://github.com/seedds/nxnative/commit/1e8feb8953e05c86c60d77c3e3d80a95b9e9bb9d) · [GPU 时间戳](https://github.com/seedds/nxnative/commit/3304d6a0d7edebc4bb5b57c73e6d7b431721c8f5)
- MacNativeGames 上游从 `e50c2e11` 到 `73493477` 新增 16 个提交，主要修改 Launcher。独立候选 `1486b8c3` 重放了 4 个已有主题和 7 个后续提交，MKW 源码树与 `5dfac34d` 一致。候选通过 fork 重放测试、MKW `check.py --gpu` 和 15,861 项存储视图检查。 [主项目增量](https://github.com/ly05010419/MacNativeGames/compare/e50c2e111dd313aa00059fdb402900254a992374...73493477cf110802d6c963c1b5dabb9ac0777d60)
- 主项目的代码更新清单需要与本 fork 的 Launcher 打包范围对齐。候选的源码包包含 0 个 MKW 文件，但仅修改 MKW 阴影就改变了 31 个上游游戏的全部代码指纹。试验在 `tools/game_code.py` 顶层排除集中加入 `fork` 后，同一提交改变的上游游戏指纹为 0。 [Launcher 代码更新](https://github.com/ly05010419/MacNativeGames/commit/3e751107)

### 合入与本机复测

本地 `a899fe39` 合入 MacNativeGames `73493477`，已更新 `fork/base` 与 `fork/patches`。Launcher 指纹及归档共 27 项检查通过。MKW 的 `check.py --gpu`、计时（8 项）、通道存储（260 项）、存储视图（15,861 项）和间接绘制（25 项）探针通过。测试应用叠加了工作区已有的天空和着色器修复，随包提供翻译链 `mkw-sm86-66aa323ec9bf1656` 下的 1,259 个缓存着色器。

在 Apple M2 Pro 上用同一应用、掌机模式及 50cc 马力欧兄弟赛道起跑直道，各采集 181 帧。CPU 提交计时与 GPU 分段计时分别测得约 29.24 游戏帧每秒，GPU p50 为 24.40 和 23.62 ms。两轮均有一次约 254 ms 的长帧。直道单帧通道的内部场景附件分别为 1920×1080 和 1248×700，最终输出均为 1920×1080。动态分辨率连续变化与远景闪烁仍需更长路线的连续帧验证。

```sh
nxnative_repo=/path/to/nxnative
reviewed=85304c10e52bddc47a98f32cd0b837691faa7822
git -C "$nxnative_repo" fetch origin refs/heads/main:refs/remotes/origin/main &&
next=$(git -C "$nxnative_repo" rev-parse origin/main) &&
git -C "$nxnative_repo" merge-base --is-ancestor "$reviewed" "$next" &&
git -C "$nxnative_repo" log --oneline "$reviewed..$next" -- \
  dm/games/0400C3F00006E000 dm/gfx/nvn dm/gfx/tools dm/gfx/tests \
  dm/third_party/ryujinx dm/host dm/tools docs/reference
```

如果祖先检查失败，先对比新旧源码树和共同祖先，核对历史改写，再设新的查阅终点。

每个改动用小提交记录 nxnative SHA、触发的游戏版本、变更路径和缓存影响。优先验证深度寄存器、`.FTZ` 和草丛重置。同批通过的 shader 改动一起打包，以新翻译链重建缓存。先跑 `python3.14 fork/mkw/check.py <外部构建目录> --gpu` 和对应回归，再用相同版本、机型、画面和缓存设置跑标题、自由行驶、50cc Mario Bros. Circuit。正确性用同机位画面和 GPU 读回，性能用 `DM_NVN_TSV` 和 `TOTK_BENCH_FRAMES` 对齐冷启动、首次发车和热跑的分段帧时及 GPU/CPU 数据。改动结束后将结论和复测证据写回本表，下轮只追新增提交和仍处于待测状态的项。
