# RelentlessRival

《帝国时代 II：决定版》中世纪随机地图的原创电脑对手。单挑与组队同等优先，目标是在正常视野、双方相同资源条件下打出有压力、能转型的对局。

- [调研：玩家体验、两份参考脚本和补丁变化](docs/research.md)
- [设计：决策优先级、扩展方法与对局验收](docs/design.md)

`master` 保留调研与设计基线，`develop` 包含待实测的实现。参考 AI 只在本地分析，不是运行依赖，也不随仓库分发。目标补丁为 [188329](https://www.ageofempires.com/news/age-of-empires-ii-definitive-edition-update-188329/)。**尚无客户端实测胜率。**

## 在游戏本上安装

无需 VS Code、Python、其他 AI 或修改游戏安装目录。

1. 退出游戏。在资源管理器打开 `%USERPROFILE%\Games\Age of Empires 2 DE`，进入自己游戏档案的数字目录，再进入 `mods\local`。
2. 把仓库中的 [RelentlessRival 文件夹](RelentlessRival/) 复制到这里；使用压缩包时，解压到 `mods\local\RelentlessRival`。确认这一层直接包含 `info.json` 和 `resources`，不要多套一层。若已存在同名模组，先备份。
3. 启动游戏，在模组管理器启用本地模组，必要时重启。单人遭遇战的电脑玩家下拉框应出现 `RelentlessRival`。空的 `.ai` 文件是正常入口，不能只复制 `.per`。

## 先试两局

设为中世纪随机地图、征服、黑暗时代、标准资源、正常视野、200 人口、100% 让分、**Extreme** 难度，开启记录游戏。脚本不主动降低难度，但引擎本身可能对低难度限速。

- **阿拉伯 1v1**：把[第一个玩家槽也切换为 AI](https://steamcommunity.com/app/813780/discussions/0/1639802081896421949/)，选择 RelentlessRival，对手选官方 AI（不是 HD/CD）。手动点开始后，无需操作单位。观察出村、升时代、首轮压力和受挫后的重整。
- **竞技场 3v3**：同队安排一位 RelentlessRival 边家和一位中家，检查破墙、支援与贸易。人类队友可以发 `48` 请求支援，或 `31` 请求出击；本土告急和正在支援时不会立刻转向。出兵不代表已抵达。

若弹出脚本错误，优先记录原始错误、文件名、行号与游戏构建号。录像可从「单人 → 载入游戏 → 打开存档文件夹」找到，扩展名为 `.aoe2record`。

## 自动化的边界

**没有自动启动客户端、连开多局或判定胜负的程序。** 以下检查都能在开发机完成，游戏本只需安装模组并手动开局。

### 可选：实机开局后的自动检查

Steam 版可在游戏属性的启动选项中临时追加 `LOGSYSTEMS=AIScript VERBOSELOGGING`（区分大小写，保留原有选项）。只打一局普通陆图并退出客户端，在 `%USERPROFILE%\Games\Age of Empires 2 DE\logs` 查找 `RR:P` 标记。参考 [AIRef 日志说明](https://airef.github.io/commands/commands-details.html#up-log-data)。详细日志可能很大，测试后移除这两项。

只取这一局的 `RR:P数字:事件` 标记，按原顺序保存为 UTF-8 文本，不需要分享完整日志。可在日志目录用 Windows PowerShell 提取（将文件名改为实际日志名）：

```powershell
(Select-String -LiteralPath '.\game.log' -Pattern 'RR:P[1-8]:[A-Z]+' -AllMatches).Matches.Value | Set-Content -Encoding UTF8 .\rr-events.txt
```

将文本带回开发机，在仓库根目录执行：

```sh
python3 tests/check_match.py rr-events.txt
python3 tests/check_match.py rr-events.txt --players 2
```

两条命令分别用于 1 个、2 个 **RelentlessRival 槽位**，不是全场人数。检查器要求每个实例均有加载、已有城镇中心且达到 10 村、到达封建、到达城堡及下达进攻命令的证据。缺失、重复开局或槽位数不符时返回非零。帝王与支援命令另列。短局、海图、未开启日志都可能缺项；这不判定输赢、交战或成功登陆。检查器已用合成输入测试，真实客户端的日志输出仍待核实。

### 离线回归

在仓库根目录用 Python 3 标准库运行。场景测试只需第一条命令；矩阵检查另需下载 [AoE2TechTree 数据](https://raw.githubusercontent.com/SiegeEngineers/aoe2techtree/e56728e76b7d08301fba7b18d5f16bc8554c109a/data/data.json) 与 [AIRef 指令表](https://raw.githubusercontent.com/airef/airef.github.io/2ebcdc2cabd8a21a0abaee9f0c8960e3aa2492ac/js/commands.js)，作为只读输入传入：

```sh
python3 -m unittest discover -s tests -v
python3 tests/check_matrix.py /path/to/data.json /path/to/commands.js
```

矩阵用真实脚本和提供的可用性条件检查 56 个文明 × 127 个候选地图 ID × 4 种角色（单挑、2v2、多人边家、中家）。它只检查经济起步、时代建筑、主力与攻城决策，**不运行地图生成、资源模拟、寻路或战斗**。新 DLC 还需用新快照与新地图实测。

额外语法检查可用 [AOE2 AI Parser](https://github.com/joerollman/aoe2-ai-parser/tree/3dfa2583b7c2ec36b85ccb421ebd0abe9ff276ba) 的 `lint-package`。其该次快照在 Linux 上强制把加载路径转换成 Windows 反斜杠，本次校验仅在临时工具副本中修正路径分隔符，未更改诊断规则。
