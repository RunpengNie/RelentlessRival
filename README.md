# RelentlessRival

《帝国时代 II：决定版》中世纪随机地图 AI，目标补丁为 [188329](https://www.ageofempires.com/news/age-of-empires-ii-definitive-edition-update-188329/)。**RelentlessRival（RR）** 是原创对手，使用正常视野和资源；**RelentlessImmortal（RI）** 是基于用户自备 Immortal 的独立本地改版。两者可以单独安装。

- [调研：玩家体验、两份参考脚本和补丁变化](docs/research.md)
- [设计：决策优先级、扩展方法与对局验收](docs/design.md)

`master` 保留调研与设计基线，`develop` 包含脚本与离线测试。仓库根目录的 `resources/` 和旧目录 `references/` 只存本地参考、离线数据与构建产物，不随仓库分发。模组内部的 `RelentlessRival/resources/` 是运行必需的源码，须提交。

## 版本更新记录

### RelentlessImmortal 0.0.1

- **首次固定版本**：以 TheMaximalBeing 的 Immortal v0.10f 为基础，校验原件指纹并保留原版的规则跳转地址。版本显示在局内名称、开局消息和本地包说明中；文件入口保持不变。
- **印加适配**：支持聚落、蔷琵兵和升级。聚落按 125 木预算，优先覆盖多种资源，避开已有聚落和普通建筑，保留防御与种田空间。
- **早期食物**：印加前六块田优先尝试主城近位，受阻可改在聚落附近。优先让两名村民采同一只野鸡，再考虑浆果；减少追赶野鸡和远离主城射杀野猪的情况。
- **地图与经济**：提前搜集圣物并护送回修道院；黑森林增加通道检查、贸易避让、门墙及带护卫的破墙逻辑。
- **单人选项**：增加默认关闭的资源补助和聊天开关。多人局不加载该功能。

### RelentlessRival（未发布，尚未编号）

- 支持单挑和组队、文明主力与反制兵种、海陆经济、友军求援和协同出击。
- 阿拉伯增加封建袭扰、越界召回、护矿箭塔、二矿补营和食木短缺时的市场调配；黑森林增加通道与贸易路线检查。
- 增加攻城护卫、有限追击、分组核验，以及按局导出经济和决策日志的工具。

## 安装 RelentlessRival

无需 VS Code、Python、其他 AI 或修改游戏安装目录。

1. 退出游戏。在资源管理器打开 `%USERPROFILE%\Games\Age of Empires 2 DE`，进入自己游戏档案的数字目录，再进入 `mods\local`。
2. 把仓库中的 [RelentlessRival 文件夹](RelentlessRival/) 复制到这里；也可以将项目根目录的本地安装包 `RelentlessRival.zip` 解压到 `mods\local\RelentlessRival`。确认这一层直接包含 `info.json` 和 `resources`，不要多套一层。若已存在同名模组，先备份。
3. 启动游戏，在模组管理器启用本地模组，必要时重启。单人遭遇战的电脑玩家下拉框应出现 `RelentlessRival`。空的 `.ai` 文件是正常入口，不能只复制 `.per`。

## 构建和安装 RelentlessImmortal

仅使用自己已有的原版文件；仓库只保存补丁工具和新增规则，不包含原版或改版成品。RI 的版本由 [build.py](RelentlessImmortal/build.py) 中的 `VERSION` 指定，和上游版本分开。

1. 把原版 `.per` 放在项目根目录的 `resources\DE_VERSION Immortal v0.10f\Immortal v0d10f.per`，不改文件名、编码和换行。在仓库根目录运行 `python .\RelentlessImmortal\build.py`。输入指纹不符会停止，不对新版本猜测规则地址。
2. 退出游戏，将**生成的** `resources\RelentlessImmortal` 整个目录复制到游戏档案的 `mods\local`，不是同名的源码目录。重建或替换前先备份并移走旧包，避免新旧入口并存。不要覆盖原版、订阅目录或 `RRLocal`。
3. 启用本地模组 `RelentlessImmortal`，彻底退出并重启客户端，在遭遇战电脑列表中选 **`RelentlessImmortal`**。局内名称为 `RelentlessImmortal 0.0.1`，开局消息 `RelentlessImmortal v0.0.1` 是当前版本，`Base: Immortal v0.10f` 标识上游来源。事件含义见[适配说明](docs/design.md#relentlessimmortal-的边界)。

若出现 `ERR5001: File open failed`，先确认 `resources\_common\ai` 下只有一组同名的 `RelentlessImmortal.ai`、`RelentlessImmortal.per` 和配套的 `RelentlessImmortal` 模块目录。不要给入口文件名追加版本号，也不要手动把 `.per` 改为 `.per2`。更新后需在大厅重新选择各个电脑席位，不能直接重玩仍引用旧文件名的对局。

### RI 单人资源补助

**每局默认关闭。** 单人遭遇战先勾选「允许作弊」，由第 1 玩家槽的人类把消息发给 RI。对手是 RI 时，选择所有人频道；所有收到口令的 RI 都会响应。`241` 开、`242` 关，也可以写 `241 cheat on`、`242 cheat off`。以 `RI:cheat-on` / `RI:cheat-off` 回话为准；`RI:cheats-disabled` 表示本局未允许作弊。

实际识别的是开头的数字，**单独发 `cheat on` 或 `cheat off` 无效**。[聊天读取](https://airef.github.io/commands/commands-details.html#up-store-player-chat)只能稳定取得末词，不能据普通对话中的 `on` 开启补助。[数字口令](https://airef.github.io/commands/commands-details.html#taunt-detected)有明确的发送者和确认机制。开启后按库存补粮、木、金、石，最多每 30 个游戏秒一次；关闭不扣回已发资源。多人局、纯 AI 观战和 RR 不提供这个开关。开过补助的对局不能与正常局比较。

## 游戏设置

设为中世纪随机地图、征服、黑暗时代、标准资源、正常视野、200 人口、100% 让分、**Extreme** 难度，开启记录游戏。脚本不主动降低难度，但引擎本身可能对低难度限速。

纯 AI 观战可将[第一个玩家槽也切换为 AI](https://steamcommunity.com/app/813780/discussions/0/1639802081896421949/)。人类队友可以向 RR 发送 `48` 请求支援、`31` 请求出击。这两个口令不属于 RI 的资源补助。

若开局不出村或弹出 `AI Script Error`，记录原始错误、文件名、行号与游戏构建号。启用下方日志后，在本次启动的 `logs\日期-时间\MainLog.txt` 搜索 `AI file Error`。弹窗可能只显示 `ERR2005: Invalid identifier`，日志中紧随其后的 `ERR2004: Missing identifier` 会给出具体名称。脚本加载失败的对局不会生成 `RR:P数字:START`。

### 加速单人测试（Steam）

退出游戏，在 Steam 启动选项中追加 `DEBUGSPEEDS`，保留原来的日志参数。也可以只对本次启动使用 `Steam.exe -applaunch 813780 DEBUGSPEEDS`。单人遭遇战大厅选「快」、不锁定速度，进入地图后按「加快游戏速度」（本机为 `=`）从 2 倍切到 4 倍，再按一次切到 8 倍。看游戏时钟旁的倍率，不是大厅的「加速模式」。[操作参考](https://home.gamer.com.tw/artwork.php?sn=4765091)。

高速适合筛查停滞和加载错误。比较不同版本时保持相同速度，关键决策用正常速度复核。

## 每局复盘：录像看结果，日志看决策

**手动开局，不需要自动对战工具。** 录像用于回看游戏结果，脚本日志用于查看决策。

1. **每局检查「记录游戏 / Record Game」已勾选。** 遭遇战大厅的[记录选项](https://forums.ageofempires.com/t/how-to-find-recordings-aoe2-de/111546)由玩家控制，AI 无法强制启用。正常结束后打开「单人 → 载入游戏 → 录像」，核对新增的 `.aoe2record`，通过「打开存档文件夹」备份。参见[官方录像说明](https://support.ageofempires.com/hc/en-us/articles/9897722830100-Age-II-DE-Replays-on-PC)。保留对应的游戏构建号、地图/种子和结果；补丁升级可能影响旧录像播放。
2. **Steam 版在首次启动前设置日志。** 在游戏属性的启动选项中追加 `LOGSYSTEMS=AIScript VERBOSELOGGING CONSTANTLOGGING`，区分大小写，保留已有选项。前两项启用 AI 日志，第三项让客户端持续写入，不必每局退出游戏。详细日志可能较大，不再需要时移除这三项。参见 [AIRef](https://airef.github.io/commands/commands-details.html#up-log-data)。
3. **确认开局标记。** 在 `%USERPROFILE%\Games\Age of Empires 2 DE\logs` 的本次客户端日志中查找 `RR:P数字:START` 或 `RI:P数字:START`。RR 另在开局约 2 秒和此后每 60 个游戏秒记录经济与兵力。`SEC` 对应游戏时钟。若找不到标记，检查模组和启动选项，先保留录像。

### RR 连续多局导出

游戏日志可能混有其他信息。无需分享完整日志。在游戏本的日志目录打开 PowerShell，将 `game.log` 换成本次实际日志名。每个客户端日志单独提取，**不要只摘事件而丢掉数字字段**：

```powershell
$rr = Select-String -LiteralPath '.\game.log' -Pattern '\bRR:(?:P[1-8]:[A-Z]+|[A-Z]+=-?\d+)\b' -AllMatches
if (-not $rr) { throw 'No RelentlessRival markers found' }
$rr.Matches.Value | Set-Content -Encoding UTF8 ("rr-{0:yyyyMMdd-HHmmss}.txt" -f (Get-Date))
```

把生成的文本带回开发机，替换下面的示例文件名和输出目录。在仓库根目录执行一次：

```sh
python3 tests/check_match.py rr-20261216-190000.txt --export reviews/session-01
```

`--export` 仅整理 `RR:` 记录，不统计 RI，也不判胜负。输出 `match-001.csv`、`match-002.csv` 等，按 `PLAYER` 区分同局多个 AI。每次用新目录，不覆盖旧结果。分局依据是开局标记、玩家槽和局内时钟；若在首次采样前立即重开并换槽，须对照录像核实分界。字段详见[设计文档](docs/design.md#复盘记录)。

## 离线测试是什么

离线测试向实际 `.per` 规则提供坐标、可见对象、可达性和建造许可，检查输出命令，不代表游戏引擎一定能执行。

在仓库根目录用 Python 3 标准库运行。场景测试只需第一条命令；有原版 Immortal 时还会检查派生脚本的规则地址与驱鹿过滤，缺少原版时跳过这部分。矩阵检查另需下载 [AoE2TechTree 数据](https://raw.githubusercontent.com/SiegeEngineers/aoe2techtree/e56728e76b7d08301fba7b18d5f16bc8554c109a/data/data.json) 与 [AIRef 指令表](https://raw.githubusercontent.com/airef/airef.github.io/2ebcdc2cabd8a21a0abaee9f0c8960e3aa2492ac/js/commands.js)，作为只读输入传入：

```sh
python3 -m unittest discover -s tests -v
python3 tests/check_matrix.py resources/data.json resources/commands.js
```

矩阵检查 AIRef 的命令参数个数、条件与动作位置、规则长度，再用 56 个中世纪文明 × 127 个候选地图 ID × 4 种角色（单挑、2v2、多人边家、中家）检查经济起步、时代建筑、主力和攻城决策。阿拉伯与黑森林另查帝王时代面对骑兵和弓兵混编的反应。**没有运行地图生成、资源模拟、寻路或战斗。** 新 DLC 还需用新快照与新地图实测。

额外语法检查可用 [AOE2 AI Parser](https://github.com/joerollman/aoe2-ai-parser/tree/3dfa2583b7c2ec36b85ccb421ebd0abe9ff276ba) 的 `lint-package`。从解析器根目录运行并保留同提交的 `docs/extracted/inventories` 符号表，目标是模组的 `resources\_common\ai`，而非含第三方资料的整个仓库。该快照按 Windows 路径处理加载指令。
