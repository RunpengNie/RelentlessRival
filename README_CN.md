# RelentlessRival

[English](README.md)

这个仓库有两套《帝国时代 II：决定版》的 AI，适用于中世纪随机地图（[补丁 188329](https://www.ageofempires.com/news/age-of-empires-ii-definitive-edition-update-188329/)）。两套 AI 可以单独安装。

- RelentlessRival（RR）是从头编写的 AI，使用正常视野和标准资源。
- RelentlessImmortal（RI）是 Immortal 的改版。在本地构建时需要自备原版脚本。

## 文档导航

### [RelentlessRival（RR）](RelentlessRival/docs/)

| 文档 | 内容 |
|---|---|
| [design.md](RelentlessRival/docs/design.md) | 各地图和文明的开局、配兵、支援规则，以及兼容性和强度的测试标准。 |
| [research.md](RelentlessRival/docs/research.md) | 玩家反馈、参考脚本、补丁变化和阿拉伯对局记录。 |
| [match-review.md](RelentlessRival/docs/match-review.md#简体中文) | 如何保存录像、开启日志，把每局的 `RR:` 记录导出为 CSV。 |

### [RelentlessImmortal（RI）](RelentlessImmortal/docs/)

| 文档 | 内容 |
|---|---|
| [design.md](RelentlessImmortal/docs/design.md) | RI 对原版开局、经济、攻城和支援的改动，以及实机测试设置。 |
| [RI-rulebook.md](RelentlessImmortal/docs/RI-rulebook.md) | 各版本新增、修改和删除的规则，附源码行号。 |
| [RI-rule-reference.md](RelentlessImmortal/docs/RI-rule-reference.md) | 按[规则编号](RelentlessImmortal/docs/RI-rule-reference.md#history)查修改原因，按[日志事件](RelentlessImmortal/docs/RI-rule-reference.md#events)查对应规则。 |
| [known-issues.md](RelentlessImmortal/docs/known-issues.md) | 已知问题的优先级、复查方法和仍待验证的现象。 |
| [research.md](RelentlessImmortal/docs/research.md) | 原版 Immortal 的规则分析，以及原版和 RI 分别对战官方极限 AI 的结果。 |
| [match-review.md](RelentlessImmortal/docs/match-review.md#简体中文) | 如何对照录像读 `RI:` 日志，联机失同步时要保存哪些文件。 |
| [RI-0.0.2-map-review.md](RelentlessImmortal/docs/RI-0.0.2-map-review.md) | 竞技场、超级随机和游牧的六局早期战报及赛后改动。 |
| [RI-0.0.2-arena-review.md](RelentlessImmortal/docs/RI-0.0.2-arena-review.md) | 早期竞技场不列颠镜像战报，主要记录拆墙、护送冲车和反制长弓兵的情况。 |

## 版本更新记录

### RelentlessImmortal 0.0.2

[官网模组 1.6](https://www.ageofempires.com/mods/details/616134/) 的脚本版本是 0.0.2。[1.6 的三局复测](RelentlessImmortal/docs/research.md#ri-16-duels)和[早期竞技场测试](RelentlessImmortal/docs/RI-0.0.2-arena-review.md)用的脚本不同。

- 给[原版缺少的 11 个文明](RelentlessImmortal/docs/design.md#ri-civs)补了开局、配兵、升级、敌军预判和袭扰规则。56 个中世纪文明都有开局方案，区分有无围墙和边家、中家。契丹用牧场，马普切、穆伊斯卡和图皮用聚落和蔷琵兵。
- 开局有围墙或道路被堵时，如果主城安全、进攻受阻，RI 会提前建分城。RI 不再整圈拆掉自家围墙。
- [攻墙](RelentlessImmortal/docs/RI-rule-reference.md#siege)前先看能否绕行。绕不过去才为首辆冲车留资源，等护卫到齐再进攻。近战兵和冲车拆墙门，火炮、巨投和骆驼投石机优先打城防。射手掩护，不打墙门。
- 墙段是否已拆除还不确定时，原队再检查两轮。缺口安全就进城，太窄或要绕远才多拆一段。
- [对付射手](RelentlessImmortal/docs/RI-rule-reference.md#charge)时，RI 按敌军数量调整掷矛手人数。骑兵就近拦截，跑得比目标快才远追，人手不够就换目标。
- 反制射手可以借用闲置骑士，但只额外训练斥候骑兵系。补兵前先看兵力、骑甲、畜牧和训练费用。常规配兵不变。修复了骑兵数量上限溢出的问题。
- 巨投由步骑、远程部队或己方城堡掩护，失去掩护就收起撤回。确定目标和炮位后才逐台补造，缺金时优先为巨投留金。
- 城堡或城镇中心受攻时，巨投原地还击敌方巨投，附近的空闲骑兵截击落单的冲车。巨投接到还击命令后，同一轮不再改令。
- 封建后期开始[巡查外金、石矿和圣物](RelentlessImmortal/docs/RI-rule-reference.md#frontier)。城堡时代优先派 5–8 名空闲射手找落单的村民，派不出人时再考虑护矿或侦察。集火人数取决于目标的血量、护甲、距离和己方火力。其他部队集火时，射手继续巡查。
- 城堡时代起，正面交战约 50 秒没有推进时，另派 3–4 人袭击视野内无人保护的村民。玛雅优先派羽箭手，土耳其派骑射手，意大利派轻骑系，法兰克派骑士系。人手不足时可改派快速近战兵或少量补兵。主城遇袭、目标跑远或守军出现就撤回。
- 外围单独受袭时，只调附近的闲兵，不撤回攻城队。主城安全时，可以派兵和僧侣支援盟友受攻的城镇中心或城堡。同版 RI 可以合攻一处，受阻后撤回重整。
- 修正了盟友离场后部队走错方向、在黑森林反复集结的问题。行军中的步兵和射手可以反击猛兽。
- 订阅版和本地版都沿用[联机测试时的设置](RelentlessImmortal/docs/research.md#ri-mp-recall)。弓兵仍会连续收到两次相同的移动命令。规则 9133 仍计时并记录哪些部队能回援，暂停发送回援的攻击移动命令。
- 减少重复建分城、矿营和临时木墙的命令，调整游牧首城选址和搜墙时的边界检查。僧侣取圣物前会检查各家敌军。这些改动、袭扰规则和新增文明都在[六局测试](RelentlessImmortal/docs/RI-0.0.2-map-review.md)之后加入。
- 限制了[市场买卖](#ri-市场买卖与进贡)的频率，调整了研究行会的条件。
- 支持聊天面板的 `1–105` 号口令。`104` 禁止 RI 主动投降，`105` 恢复自动判断。

### RelentlessImmortal 0.0.1

- 首个编号版本，基于 TheMaximalBeing 的 Immortal v0.10f。构建时校验原文件，保留原版规则的跳转地址。局内名称、开局消息和本地包说明都显示 RI 版本，入口文件名不变。
- 印加可以建聚落、训练和升级蔷琵兵。每座聚落预留 125 木，尽量靠近多种资源，与其他建筑留出间距，方便种田和建防御工事。
- 印加前六块田优先放在主城旁，放不下再试聚落附近。先派两名村民采同一只野鸡，再考虑浆果。减少了追赶野鸡和在远离主城处射杀野猪的情况。
- 僧侣更早出门取圣物，拿到后送回修道院。在黑森林，修门墙前先检查通道、避开商路，攻墙时派兵护送攻城器械。
- 单人资源补助默认关闭，可用聊天口令开关。多人局不加载这项功能。

### RelentlessRival（未发布，尚未编号）

- RR 可以单挑或组队，按文明选择主力，按敌军组成补反制兵种。支持陆地和水上经济、向盟友求援和协同进攻。
- 在阿拉伯，RR 会在封建时代袭扰，召回追得太远的部队，建塔护矿，在第二处矿点补矿营，缺粮或木材时用市场调剂。在黑森林，RR 会检查通道和商路。
- 出兵前检查编组人数，攻城时派兵护送器械，追击有距离和时间限制。经济和决策日志可以按局导出。

## 安装 RelentlessRival

安装 RR 不需要 VS Code、Python 或其他 AI，也不用改游戏安装目录。

1. 退出游戏。打开 `%USERPROFILE%\Games\Age of Empires 2 DE`，进入自己账号对应的数字文件夹，再打开 `mods\local`。
2. 新建 `mods\local\RelentlessRival`。如果已有同名模组，先备份。
3. 从仓库的 [RelentlessRival 文件夹](RelentlessRival/)复制 `info.json` 和 `resources`，不用复制 `docs`。也可以直接解压 `RelentlessRival.zip`。打开目标文件夹就应该能看到 `info.json` 和 `resources`，中间不要多套一层目录。
4. 启动游戏，在模组管理器里启用本地模组，必要时重启。在单人遭遇战的电脑玩家列表中选择 `RelentlessRival`。

`.ai` 是入口文件，内容为空是正常的。只复制 `.per` 文件无法安装。

## 构建和安装 RelentlessImmortal

仓库只提供补丁工具和新增规则，不含原版 Immortal 或打包好的 RI。RI 的版本号由 [build.py](RelentlessImmortal/build.py) 中的 `VERSION` 指定，和原版分开编号。

1. 将自备的原版脚本放在仓库根目录下的 `resources\DE_VERSION Immortal v0.10f\Immortal v0d10f.per`。保留文件名、编码和换行格式。
2. 如果以前构建或安装过 RI，先备份并移走旧包。在仓库根目录运行 `python .\RelentlessImmortal\build.py`。原文件校验不通过时，构建会停止。
3. 退出游戏。把生成的 `resources\RelentlessImmortal` 整个文件夹复制到游戏档案的 `mods\local`。不要复制仓库根目录下的同名源码文件夹，也不要覆盖原版、订阅目录或 `RRLocal`。
4. 在模组管理器里启用 `RelentlessImmortal`，完全退出并重启游戏。在遭遇战的电脑玩家列表中选择 `RelentlessImmortal`。

局内名称是 `RelentlessImmortal 0.0.2`。开局消息分别显示 RI 的版本号 `RelentlessImmortal v0.0.2` 和所用的原版脚本 `Base: Immortal v0.10f`。日志事件见[设计文档](RelentlessImmortal/docs/design.md#ri-design)。

更新后要新开一局。单人存档（`.aoe2spgame`）沿用保存时的规则，播放录像（`.aoe2record`）也不会运行新脚本。

只有复现以前的联机对照测试时，才需要运行 `python .\RelentlessImmortal\build.py --control-9133`。这条命令读取 `RelentlessImmortal-0.0.2-civs.zip`，不会覆盖已有文件。

### RI 加载错误

- `ERR5001: File open failed`：检查 `resources\_common\ai` 下是否只有一套 `RelentlessImmortal.ai`、`RelentlessImmortal.per` 和 `RelentlessImmortal` 模块目录。入口文件名不要加版本号，也不要把 `.per` 改成 `.per2`。更新后在大厅重新选择各个电脑席位，避免重玩时引用旧文件名。
- 多人局在 `handicap.per2` 第 12 行报 `ERR2005`，日志里还有 `ERR2004: Missing identifier: rim-mode`：游戏加载了旧补助脚本。新版 `handicap.per` 的四个 `defconst` 都在 `#load-if-not-defined UP-MULTIPLAYER-GAME` 之前。使用订阅版时先禁用同名本地版，更新后重启游戏并新建房间。

### RI 聊天指令

在聊天框选中 RI，发送数字口令，不用开启作弊。要把 `104` 发给对手，频道选「所有人」。每家 RI 单独响应。

下表列出中世纪遭遇战面板上的口令，不含战役、调试和电脑内部信号。除公开问候、挑衅和投降指令外，发令的人类玩家必须仍在场，且双方都把对方设为盟友。

| 口令 | 作用 |
| --- | --- |
| `1–2`、`7–30`、`39–41` | 回应问候和挑衅，不因聊天改变外交关系。人类盟友的 `12/16/23` 请求救援，`18` 要僧侣，`19` 要攻城器械。 |
| `3/4/5/6` | 分别要食物、木材、黄金、石料。RI 有市场且该资源至少有 130 时，进贡 100。 |
| `38`、`58/59` | `38` 分享一次，每种资源留 300。`58` 每 30 个游戏秒分享一次，不留这 300，`59` 停止。每次按可分享数量的 75% 进贡，留出手续费。 |
| `31`、`36`、`45`、`61–68` | 立即进攻、等信号、撤退、指定攻击 1–8 号玩家。目标不能是自己、盟友或已离场玩家。`31`、指定有效敌人或指定兵种进攻都会解除待命。 |
| `42/43/44/46` | 报时代（0–3）、策略和目标、资源、标出军队位置。 |
| `47/48/51` | 朝标记进攻、支援求援者、跟随盟军。能否出兵取决于兵力、视野和家里是否遇袭。 |
| `49/50/52/53/54/55` | 标记处建前哨兵营、塔、市场、重建城镇中心；`54` 用两个标记连木墙，`55` 规划城镇围墙。 |
| `32/33`、`34/35`、`37` | 暂停训练村民或恢复后补村，发展海军或停造战舰，建奇观。已排队的单位不会取消。 |
| `56/57`、`60`、`72–75` | 开启或停止额外训练反制兵种、准备大军、优先训练步兵/骑兵/远程部队/战舰。 |
| `76–82` | 民兵、步弓、掷矛、弓矛混编、斥候骑兵、装甲步兵、鹰斥候进攻。 |
| `83–90` | 塔、弩手、骑射、特色兵、骑士、战象、弩炮、僧侣进攻。 |
| `91–96` | 僧侣与投石车、鹰勇士、长戟与冲车、精锐鹰勇士、劲弩手、冠军剑士进攻。 |
| `97–102` | 箭船、喷火筏、爆破筏、大型箭船、喷火船、特色战舰进攻。 |
| `69/70/71/103` | 删除新标记格上的一个己方对象，满人口时减一名过量村民或一艘多余战舰，用已升级的投石车向标记处的树开火。 |

需要标记位置时，先发数字。看到 `mark-location` 后，在游戏时间 45 秒内发地图信号。`54` 需要标两个不同地点。RI 忽略旧信号和其他玩家的信号。

回复里的 N 是口令编号。`request-N` 表示收到请求，`issued-N` 表示已经下令。建筑是否完工、部队是否到达，要看局内情况。

指定兵种后，RI 会在接下来的 5 分钟内优先训练该兵种。资源、时代、科技树、视野和建造位置的限制照常生效。同一条口令在不同文明下可能对应不同兵种：

- `87`：蜀、魏、吴出黑光铠骑兵，女真、契丹出草原枪兵。
- `85`：马普切出飞索骑兵，魏出鲜卑掠骑兵，丹麦、撒克逊、瓦兰吉出骑弩手。

用 `103` 砍树需要中型或重型投石车。

### RI 投降指令

默认由 RI 自己决定是否投降。人类盟友和对手都可以发送以下口令：

| 口令 | 作用 | 回执示例（5 号） |
| --- | --- | --- |
| `104` | 禁止主动投降。如果已经开始倒计时，立即取消。 | `RI:P5:no-resign` |
| `105` | 恢复自动判断，不会命令 RI 立即投降。 | `RI:P5:resign-auto` |

`104` 不能让已离场的玩家回到游戏，也不改变胜负条件。`205` 让 RI 更容易主动投降，但不能解除 `104`。`104/105` 都会重置这项调整。

盟友还可以用 `221` 把行军指挥权交还给 RI，用 `222` 发出进攻信号。RI 有多个市场时，`147` 会拆掉其中一个。

### RI 单人资源补助

资源补助每局默认关闭，只在单人遭遇战中可用。开局前勾选「允许作弊」，由 1 号位的人类玩家发口令。对手是 RI 时选「所有人」频道，收到口令的 RI 都会响应。

- `241` 或 `241 cheat on` 开启补助，RI 回复 `RI:cheat-on`。
- `242` 或 `242 cheat off` 关闭补助，RI 回复 `RI:cheat-off`。
- `RI:cheats-disabled` 表示本局没有允许作弊。

单独发 `cheat on` 或 `cheat off` 无效。[聊天接口](https://airef.github.io/commands/commands-details.html#up-store-player-chat)只能稳定读到最后一个词。为免把普通聊天里的 `on` 当作开关，RI 只认开头的[数字口令](https://airef.github.io/commands/commands-details.html#taunt-detected)。

开启后，RI 根据库存补充食物、木材、黄金和石料，最多每 30 个游戏秒一次。关闭后不扣回已发的资源。多人局、纯 AI 观战和 RR 都没有这个开关。统计战绩时，开过补助的对局单独计算。

### RI 市场买卖与进贡

RI 缺资源时先靠采集。市场每次买卖 100 单位，任何两笔交易至少间隔 30 秒。买入后至少等 90 秒才能卖出，卖出后也一样。时间按游戏内的时钟计算。

城镇中心全毁后，RI 可以破例买木材和石料重建，两次购买至少间隔 8 秒。升时代前先留足黄金，通常只在缺粮不超过 100 时买粮。25 分钟后，严重缺粮时也可能买粮。

帝王时代的[行会](https://ageofempires.fandom.com/wiki/Guilds)基础费用为 300 食物、200 黄金，能把标准买卖手续费从 30% 降到 15%。

单挑和组队都一样：RI 本局至少下过 6 笔买卖指令，最近 90 秒内至少有一笔，且库存至少有 600 食物、400 黄金，才会考虑研究行会。是否研究还取决于科技树、主城是否安全和其他科技的优先级。

铸币和银行降低进贡手续费，商队提高贸易单位的移动速度。进贡和贸易不占用市场买卖的间隔。

## 游戏设置

测试用中世纪随机地图，征服模式，黑暗时代开局，标准资源、正常视野、200 人口、100% 让分。难度选极限（Extreme），勾选「记录游戏」。脚本没有按难度分级，低难度下游戏引擎可能会限制 AI 的执行速度。

纯 AI 观战时，可以把[第一个玩家槽也设为 AI](https://steamcommunity.com/app/813780/discussions/0/1639802081896421949/)。和 RR 组队时，发 `48` 请求支援，发 `31` 请求出击。

RI 对战测试只用[官网订阅版](https://www.ageofempires.com/mods/details/616134/)。把 RI 放在 1 号位，默认视角就能看到它的操作。3v3 时，RI 队用 1、3、5 号位。

测试前把同名本地版移出游戏模组目录。不同的包可能显示相同的脚本版本号，更新后先逐项核对下载的 AI 文件和目标 ZIP，再记录战绩。

开局不出村民或弹出 `AI Script Error` 时，记下原始错误、文件名、行号和游戏构建号。按 [RR 复盘指南](RelentlessRival/docs/match-review.md#简体中文)或 [RI 复盘指南](RelentlessImmortal/docs/match-review.md#简体中文)开启日志，在本次启动的 `logs\<date-time>\MainLog.txt` 中搜索 `AI file Error`。

如果弹窗只显示 `ERR2005: Invalid identifier`，看日志里紧接着的 `ERR2004: Missing identifier`，后面会写明缺少的名称。RR 加载失败时不会写入 `RR:PN:START`，其中 N 是玩家槽号。

### 加速单人测试（Steam）

退出游戏，在 Steam 启动选项中追加 `DEBUGSPEEDS`，保留原来的日志参数。只想用一次，可以运行 `Steam.exe -applaunch 813780 DEBUGSPEEDS`。

单人遭遇战大厅选「快」，不要锁定速度。进图后按「加快游戏速度」（本机为 `=`），从 2 倍切到 4 倍，再按一次切到 8 倍。倍率显示在游戏时钟旁，不用选大厅里的「加速模式」。[操作参考](https://home.gamer.com.tw/artwork.php?sn=4765091)

加速适合检查 AI 是否停滞或加载失败。比较不同版本时用相同速度，关键操作再用正常速度复查。

## 离线测试

两套 AI 共用根目录 [tests](tests/) 下的 `.per` 解析器、规则执行器和单位控制模拟。RR 的用例在 `test_ai.py` 和 `test_field.py`，RI 的用例在 `test_immortal.py`。

在仓库根目录运行以下命令，只需要 Python 3 标准库：

```powershell
python -m unittest discover -s tests -v
```

测试给出坐标、可见对象、能否到达和能否建造等条件，检查脚本下了什么命令。有原版 Immortal 时，还会检查 RI 的规则地址、开局、反制权重、生产、升级和牧场决策。没有原版时跳过这部分。

RI 科技树检查和 RR 的批量测试还需要 [AoE2TechTree 数据](https://raw.githubusercontent.com/SiegeEngineers/aoe2techtree/e56728e76b7d08301fba7b18d5f16bc8554c109a/data/data.json)和 [AIRef 指令表](https://raw.githubusercontent.com/airef/airef.github.io/2ebcdc2cabd8a21a0abaee9f0c8960e3aa2492ac/js/commands.js)。把两个文件放进根目录的 `resources/`，测试不会修改它们。单独运行 RR 的批量测试：

```powershell
python .\tests\check_matrix.py .\resources\data.json .\resources\commands.js
```

脚本先对照 AIRef 检查参数个数、条件和动作的位置、每条规则的长度。再逐一组合 56 个中世纪文明、127 个候选地图 ID 和 4 种位置（1v1、2v2、多人边家、中家），检查开局经济、升级所需建筑、主力兵种和攻城选择。在阿拉伯和黑森林还会检查帝王时代遇到骑兵和弓兵混编时的反应。

离线测试不生成地图，也不模拟资源变化、寻路或战斗。新 DLC 发布后需要更新数据，在新地图上实际对战。

额外的语法检查可以用 [AOE2 AI Parser](https://github.com/joerollman/aoe2-ai-parser/tree/3dfa2583b7c2ec36b85ccb421ebd0abe9ff276ba) 的 `lint-package`。在解析器根目录运行，保留同一提交的 `docs/extracted/inventories` 符号表。检查路径指向模组的 `resources\_common\ai`，不要指向整个仓库。这个版本的解析器按 Windows 路径加载文件。

## 仓库目录

`master` 保留最初的调研和设计，脚本和离线测试在 `develop`。

根目录的 `resources/` 和旧目录 `references/` 存放本地参考资料、测试数据和构建产物，不提交到仓库。`RelentlessRival/resources/` 存放 RR 运行所需的脚本，需要提交。
