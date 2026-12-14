# 战斗判定、QTE 与处决

做战斗统计时，先给每条记录附上组件、帧句柄和观测时间。一次攻击可能产生多个判定帧，同一帧也会经过查询、取结果、停止等多个入口。下面的地址均为当前样本的十六进制 RVA，箭头表示已核对的原生调用或跳转。表格顺序不代表每次攻击的执行顺序。

## 一次格挡该记在哪一步

| DeflectComponent 入口 | 入口 RVA → 实现 RVA | 能读到什么 |
|---|---|---|
| `GetNearestValidReceivedFrame` | `0x5FF20F0` → `0x5FE8F10` | 在接收端筛选候选帧，找不到时返回 `-1`。 |
| `GetSelfResultData` | `0x5FF24B0` → `0x5FE96C0` | 用句柄查接收帧，把传入的判定结果和该帧数据组装到输出。 |
| `ConsumeReceivedFrame` | `0x5FF1BC0` → `0x5FE7BE0` | 取出并移除接收帧。命中记录后，部分分支还会通知发送端停止。 |
| `StopReceiveDeflectFrame` | `0x5FF3040` | 独立的停止入口，读取句柄和布尔标志。 |

“最近”包含筛选规则。查询先看闪避标志与帧状态，当前句柄可跳过角度检查，有些候选会优先返回。若自己按命中时间排序得到另一帧，先对照这几项输入。

`GetSelfResultData` 命中时记录 `DeflectResult`，查不到记录时为 `ResultLookupMiss`。后者只能说明此次查找失败。若已经观察到消费，再拿同一句柄回查就可能错过数据。建议按组件和句柄暂存判定类别，在消费或停止时结束本次记录，重复通知只记一次。

在发送侧，`SendDeflectFrame`（`0x5FF2A20`）接收对象、结构和计时参数，`FindSendFrame`（`0x5FF1C50`）按句柄返回查询状态与输出结构。做双侧对照时还要记录关联对象。只凭相同的整数无法确定两端属于同一次判定。

## 输入、动作与事件

- `EnhancedInputUserSettings.GetActiveKeyProfile`（`0x4881EB0`）先取配置标识，再按标识取得配置对象。按键提示应取当前配置，手柄的物理键名本身不能说明游戏动作。
- `AnimInstance.Montage_GetPosition`（`0x3B3B0E0`）找不到匹配实例也会返回零。计算动作时间前先核对动画实例与当前蒙太奇，换动作时重置上一帧位置。
- `AbilitySystemBlueprintLibrary.SendGameplayEventToActor`（`0x4CA7C10`）按目标找到能力组件后通过虚方法派发。用它核对格挡类别时要同时记录接收方和事件标签，避免把双方事件各算一次。`GetGameplayTagCount`（`0x4CA0BB0`）查的是组件当前计数，缺键返回零，无法还原事件发生次数。

## QTE 提示消失后如何核对结果

演出管理器的 `PlayQTE` 经 `0x656B750` → `0x68A68E0` → `0x68B0CD0` 调度。末端检查任务和输入动作，并按分支进入下列工厂。两个工厂都准备 `GameplayEvent.UI.RegisterQTE`，只看事件名分不出任务类型。

| 任务入口 | 入口 RVA → 工厂 RVA | 本版初始化内容 |
|---|---|---|
| `RepeatedPressQTETask` | `0x65BC170` → `0x6A64FA0` | 类型 1，初始化次数和计时 |
| `LongPressQTETask` | `0x65BB8C0` → `0x6A57CE0` | 类型 2，初始化长按计时 |

控制器开启输入（`0x69818B0`）和结束输入（`0x698CA10`）都调用 `0x6587AB0`，分别以 1 和 0 通知 `OnQTEDelegate`。这对通知适合界定输入占用期。需要结果时再查 `PBZLevelSequenceManager.IsQTESuccess`（`0x656B1A0` → `0x68A1340`）。模式值为 1 且存在活动任务时，管理器还会检查任务自身的标志。

## 处决要沿同一频道核对

`ExecutionComponent.GetResolvedExecutionType`（`0x7A9B8A0`）先查频道解析结果，缺失时可能返回默认类型。即便有类型，仍需用同一频道查看 `CanPerformExecution`（`0x7A9AB80`）对目标和条件的判断。

`PerformExecution` 的注册入口 `0x7A9BCA0` 先跳到 `0x19E20A80`，这里解析频道，再调用 `0x7A97350`。执行时会重新核对目标及关联对象，目标消失可直接失败。记录触发率时，分列条件通过、发起请求与实际进入动画，便于定位目标在哪一步失效。

以上分支来自本版静态实现和注册记录。具体招式的可取消时间、完美格挡窗口和 QTE 时限仍需逐招实测。
