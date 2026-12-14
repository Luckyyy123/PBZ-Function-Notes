# 全局量、子系统实例与虚表槽

本版静态镜像基址为 `0x140000000`。下表均写十六进制 RVA。运行时地址为模块实际加载基址加 RVA。带加号的数值是相对当前对象、结构或虚表的字节偏移。

## 先确认全局量的存储形式

| 名称 | RVA | 本版存放的内容 |
|---|---|---|
| `GEngine` | `0xDFE3470` | 8 字节引擎对象指针，实机样本为 `GameEngine`。 |
| `GWorld` | `0xDFE0DA8` | 8 字节世界对象指针。需要结合调用上下文判断世界归属。 |
| `GUObjectArray` | `0xDE22C50` | 内嵌对象总表，表内 `+0x18` 为分块指针表，`+0x20` 为索引上界。 |
| `FNamePool` | `0xDD80AC0` | 内嵌名称池，`+0x8` 为当前块号，`+0x10` 起为块指针数组。 |
| `GFrameCounter` | `0xDD29800` | 64 位帧计数。顺序读取多个对象时，前后帧号可能不同。 |
| `GGameThreadId` | `0xDD29820` | 32 位游戏线程标识，每次启动后重新确认。 |

两个内嵌结构都直接以表中地址为起点。若按指针槽再多取一次指针，后面的字段会全部错位。对象弱引用解析见 `0x1674D80`，它检查索引范围、标志与序列号。对象槽会复用，跨场景只保存索引可能认错实例。

## 核对当前世界与主角

`UEngine.GetWorldFromContextObject`（`0x4742600`）接收空上下文时可直接返回空。通常通过上下文虚表 `+0x180` 取世界。模式值为 2 的路径还会检查解析标志，允许回退时才取 `GWorld`。

两次同场景样本中，下列关系均成立。跨图、读档或重生时应重新核对。

1. `GameEngine +0xC88` 指向视口，视口 `+0x78` 取得 World。World `+0x228`、引擎 `+0x12E0` 和视口 `+0x80` 都指向同一个 GameInstance。
2. `GameInstance +0x38` 为 `LocalPlayers` 数组。样本首个 LocalPlayer 的 `+0x30` 指向本地控制器。存在多个玩家时，先确认目标玩家。
3. 控制器 `+0x300` 为 Character，主角 `+0x2E0` 指回控制器。样本中控制器 `+0x2F0` 和 `+0x358` 恰好也指向该主角，切换控制对象时这三处可能暂时不同。

## 类缓存和活跃实例

以背包为例，`0xE089A00` 和 `0xE089A08` 两个缓存槽在采样时指向同一个 `PBZBackPackSubsystem` 类型。`UClass +0x160` 指向类默认对象，适合核对虚表。要看实际库存，应从当前世界的子系统集合取实例。

| 持有者 | 集合起点 | 按类精确查找表 | 样本中可找到 |
|---|---|---|---|
| `GameEngine` | `+0x11F0` | `+0x11F8` | `GameViewportSubsystem` |
| `World` | `+0x9D8` | `+0x9E0` | `PBZBackPackSubsystem`、`MapSubsystem`、`BellManager` |
| `GameInstance` | `+0x110` | `+0x118` | `PBZSaveLoadSubsystem`、`PBZUIManagerSubsystem` |
| `LocalPlayer` | `+0x138` | `+0x140` | `CommonInputSubsystem`、`EnhancedInputLocalPlayerSubsystem` |

背包查询 `0x694CA50` 经 `0x45EE280` 解析世界和子系统类型，优先查 World 的精确映射。存档查询 `0x6622A90` 先经 `0x3F77440` 取 GameInstance，再由 `0x45EE0B0` 查集合。精确查找 `0x45EBA00` 未命中时，集合查询还有按匹配实例回退的分支。切图后即使游戏实例未变，也应重新取得 World 上的地图与背包对象。

## 按接收类区分虚表入口

本版槽号从 0 开始，表内偏移等于槽号乘 8。主表指针位于对象起点。表项 RVA 指向存放函数指针的槽，目标 RVA 指向该槽直接引用的入口。

| 接收类与方法 | 槽号 | 表内偏移 | 表项 RVA | 目标 RVA |
|---|---:|---|---|---|
| `Object.GetWorld` | 48 | `+0x180` | `0xA6FCEE8` | `0x15B8630` |
| `Actor.GetWorld` | 48 | `+0x180` | `0xB03FE38` | `0x3AC39B0` |
| `Object.ProcessEvent` | 76 | `+0x260` | `0xA6FCFC8` | `0x1632EE0` |
| `Actor.ProcessEvent` | 76 | `+0x260` | `0xB03FF18` | `0x3ACA250` |
| `MapSubsystem.Initialize` | 87 | `+0x2B8` | `0xBFE07A0` | `0x68EE170` |
| `PBZBackPackSubsystem.Initialize` | 87 | `+0x2B8` | `0xC12DF30` | `0x695B3D0` |
| `PBZSaveLoadSubsystem.Initialize` | 87 | `+0x2B8` | `0xC152F78` | `0x6B70B10` |
| `BP_Renewal_Hun_C.Tick` | 163 | `+0x518` | `0xC017F18` | `0x67D9580` |
| `WB_MapNew_C.NativeTick` | 110 | `+0x370` | `0xBFE1AE0` | `0x39381A0` |

例如 `Object.GetWorld` 的默认实现沿 Outer 继续查询，`Actor.GetWorld` 还会检查对象标志和归属。相同槽号只说明分派位置相同。地图子系统的 `Initialize` 能定位初始化过程，进度恢复另见 `0x68F7190`。

次级表要从接口起算。 `GameViewportClient.Draw` 使用对象 `+0x28` 的副表，其第 4 槽在表内 `+0x20`，表项 `0xB204398` 指向 `0x3F6FDA0`。同一类的 `PostRender` 走主表第 111 槽，表项 `0xB204338` 指向 `0x3F87FC0`。两条路径不能共用表首。

## 样本限制

同一场景的两次采样可用于核对对象归属和槽位。`GameEngine.Tick`、`Engine.LoadMap`、`Actor.BeginPlay`、`Actor.EndPlay` 及 LocalPlayer 次级表的命令处理入口，现场首 16 字节与原始映像存在差异。原因未定。即使表项指针与原版一致，这五处的现场执行逻辑仍需单独验证。
