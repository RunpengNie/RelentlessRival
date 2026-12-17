# RelentlessRival

《帝国时代 II：决定版》中世纪随机地图的原创电脑对手。单挑与组队同等优先，目标是在正常视野、双方相同资源条件下打出有压力、能转型的对局。

- [调研：玩家体验、两份参考脚本和补丁变化](docs/research.md)
- [设计：决策优先级、扩展方法与对局验收](docs/design.md)

`master` 保留调研与设计基线，`develop` 包含待实测的实现。参考 AI 统一放在本地 `references/` 目录，不是运行依赖，也不随仓库分发。目标补丁为 [188329](https://www.ageofempires.com/news/age-of-empires-ii-definitive-edition-update-188329/)。**尚无客户端实测胜率。**

## 在游戏本上安装

无需 VS Code、Python、其他 AI 或修改游戏安装目录。

1. 退出游戏。在资源管理器打开 `%USERPROFILE%\Games\Age of Empires 2 DE`，进入自己游戏档案的数字目录，再进入 `mods\local`。
2. 把仓库中的 [RelentlessRival 文件夹](RelentlessRival/) 复制到这里；也可以将项目根目录的本地安装包 `RelentlessRival.zip` 解压到 `mods\local\RelentlessRival`。确认这一层直接包含 `info.json` 和 `resources`，不要多套一层。若已存在同名模组，先备份。
3. 启动游戏，在模组管理器启用本地模组，必要时重启。单人遭遇战的电脑玩家下拉框应出现 `RelentlessRival`。空的 `.ai` 文件是正常入口，不能只复制 `.per`。

## 先试两局

设为中世纪随机地图、征服、黑暗时代、标准资源、正常视野、200 人口、100% 让分、**Extreme** 难度，开启记录游戏。脚本不主动降低难度，但引擎本身可能对低难度限速。

- **阿拉伯 1v1**：把[第一个玩家槽也切换为 AI](https://steamcommunity.com/app/813780/discussions/0/1639802081896421949/)，选择 RelentlessRival，对手选官方 AI（不是 HD/CD）。手动点开始后，无需操作单位。观察出村、升时代、首轮压力和受挫后的重整。
- **竞技场 3v3**：同队安排一位 RelentlessRival 边家和一位中家，检查破墙、支援与贸易。人类队友可以发 `48` 请求支援，或 `31` 请求出击；本土告急和正在支援时不会立刻转向。出兵不代表已抵达。

若弹出脚本错误，优先记录原始错误、文件名、行号与游戏构建号。

## 每局复盘：录像看结果，日志看决策

**手动开局，不需要自动对战工具。** 建议先连打两局，确认游戏本上的录像与日志设置正常，再批量跑图。

1. **每局检查「记录游戏 / Record Game」已勾选。** 遭遇战大厅的[记录选项](https://forums.ageofempires.com/t/how-to-find-recordings-aoe2-de/111546)由玩家控制，AI 无法强制启用。正常结束后打开「单人 → 载入游戏 → 录像」，核对新增的 `.aoe2record`，通过「打开存档文件夹」备份。参见[官方录像说明](https://support.ageofempires.com/hc/en-us/articles/9897722830100-Age-II-DE-Replays-on-PC)。保留对应的游戏构建号、地图/种子和结果；补丁升级可能影响旧录像播放。
2. **Steam 版在首次启动前设置日志。** 在游戏属性的启动选项中追加 `LOGSYSTEMS=AIScript VERBOSELOGGING CONSTANTLOGGING`，区分大小写，保留已有选项。前两项启用 AI 日志，第三项让客户端持续写入，不必每局退出游戏。详细日志可能较大，不再需要时移除这三项。参见 [AIRef](https://airef.github.io/commands/commands-details.html#up-log-data)。
3. **每局确认有 `RR:P数字:START`。** 通常在 `%USERPROFILE%\Games\Age of Empires 2 DE\logs` 的本次客户端日志中。每位 RelentlessRival 会在开局、升时代、警报、重整、出击、求援和支援时记录事件，并在开局约 2 秒和此后每 60 个游戏秒记录经济与兵力。`SEC` 对应游戏时钟，不是现实时间。若找不到标记，检查是否加载了新模组及启动选项，先保留录像；关掉日志、脚本加载失败或客户端异常退出时，不能保证有完整记录。

### 连续多局导出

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

`--export` 只做复盘整理，不判胜负。输出 `match-001.csv`、`match-002.csv` 等，按 `PLAYER` 区分同局多个 AI。未升城的短局也保留。每次用新目录，不覆盖旧结果。分局依据为开局标记、玩家槽和局内时钟，不是客户端提供的比赛 ID；若在首次采样前立即重开并换槽，须对照录像核实分界。字段详见[设计文档](docs/design.md#复盘记录)。日志导出已用合成输入验证，真实客户端输出仍待游戏本确认。

## 离线测试是什么

把一个局面交给实际 `.per` 规则，观察它发什么命令。例如，给城堡时代的 AI 16 名士兵和目击到的围墙，检查它是否先等攻城单位；再给它一辆冲车，或让游戏时钟走过等待上限，确认它会出发。只模拟规则需要的条件、计时器和状态，不模拟这些单位能否走到城下。

在仓库根目录用 Python 3 标准库运行。场景测试只需第一条命令；矩阵检查另需下载 [AoE2TechTree 数据](https://raw.githubusercontent.com/SiegeEngineers/aoe2techtree/e56728e76b7d08301fba7b18d5f16bc8554c109a/data/data.json) 与 [AIRef 指令表](https://raw.githubusercontent.com/airef/airef.github.io/2ebcdc2cabd8a21a0abaee9f0c8960e3aa2492ac/js/commands.js)，作为只读输入传入：

```sh
python3 -m unittest discover -s tests -v
python3 tests/check_matrix.py /path/to/data.json /path/to/commands.js
```

矩阵用真实脚本和提供的可用性条件检查 56 个文明 × 127 个候选地图 ID × 4 种角色（单挑、2v2、多人边家、中家）。它只检查经济起步、时代建筑、主力与攻城决策，**不运行地图生成、资源模拟、寻路或战斗**。新 DLC 还需用新快照与新地图实测。

额外语法检查可用 [AOE2 AI Parser](https://github.com/joerollman/aoe2-ai-parser/tree/3dfa2583b7c2ec36b85ccb421ebd0abe9ff276ba) 的 `lint-package`。其该次快照在 Linux 上强制把加载路径转换成 Windows 反斜杠，本次校验仅在临时工具副本中修正路径分隔符，未更改诊断规则。
