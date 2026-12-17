# 调研：强在哪里，玩家又是怎么破解的

调研日：2026-12-16。范围是 PC 决定版、中世纪文明、普通随机地图（RM）。**人类体验、脚本里确实存在的行为、我们希望达到的强度是三件事。** 下文没有把论坛票选、作者战绩或单场感受换算成天梯分。

## 先看和人打的体验

按对战场景归纳公开发言。部分论坛和 Reddit 正文只能通过搜索索引阅读；发言时的补丁和 AI 版本未必与本地样本相同。每条都转成可以在录像里检查的问题。

| 场景与来源 | 玩家观察（转述） | 应该检验什么 |
| --- | --- | --- |
| [对 Immortal 与 Rehoboam 的比较，2024-02](https://www.reddit.com/r/aoe2/comments/1amfc3k/immortal_ai_is_super_impressive/) | 有人欣赏 Immortal 接近真人的开局、优势时敢进经济区；也有人提到不安全的采集点和对目标价值判断失误。Rehoboam 的少量远程单位能赢数量劣势的交战，但也有人遇到对手攒兵却不进攻。 | 记录首轮压力、损兵后是否重整、家中遇袭时是否还在向外扩张，而不只看击杀比。 |
| [AI Scripters 上的试玩反馈](https://aiscripters.com/forums/viewtopic.php?t=4156&start=30) | 有玩家即使知道某些对手更强，仍因官方 AI 的文明覆盖、策略变化和后期表现偏爱它。 | 随机文明也要能走到后期；不能把最强文明的战果当成总体。 |
| [玩家实战与脚本对照，2026-11](https://github.com/daominah/age_of_empires_ror_hd/blob/f028311cfb299df4f7d217adb7789215b4150ab5/data2_daominah/aoe2de_ai/how_ai_scripts_work.md) | 测试者遇到 Immortal 绕墙、Rehoboam 看到围墙后转为长时间防守，以及近战跟随远程反复移动。与前面部分玩家的好评并不矛盾：完整围墙、零星墙段、是否已有攻城单位需要分开测。 | 同种子分别测试缺口、全围、前置建筑；不让远程小队的走位支配整支军队。 |
| [对官方 Extreme 的复盘](https://www.reddit.com/r/aoe2/comments/1bql3mx/i_just_beat_extreme_ai_for_the_first_time_have_i/) · [连续送兵的反馈](https://www.reddit.com/r/aoe2/comments/17c7s4m/aoe2_extreme_ai/) · [中文竞技场讨论](https://www.zhihu.com/question/2050245645844459727) | 早期骚扰、前置塔和成片城堡容易吸走注意力，放任发展却会面对很强的经济。中文讨论还涉及不同难度，不宜混用战绩。 | 同时压两处资源点、前置后撤走、卡住出口；检查经济恢复、增援成队与攻城转型。 |
| [队友 AI 的表现](https://www.reddit.com/r/aoe2/comments/12cuv0o/how_does_the_ally_ai_works/) · [单挑与组队的差别](https://www.reddit.com/r/aoe2/comments/1c3p9gd/rookie_question_i_beat_the_ai_in_1_vs_2_but_i_get/) | 人类队友抱怨边家被打时中家仍在发展；另一些人认为 AI 队的贸易和后期协同很强。会不会用聊天指令也影响体验。 | 分开测人机混队和纯 AI 队。检查求援响应、真正抵达的援兵、协同目标和贸易，不用一句聊天回复代替援助。 |
| [Gequi 的 Steam AI 测试记录](https://steamcommunity.com/sharedfiles/filedetails/?id=3491589853) | 作者把会用运输船把陆军送到敌方岛屿作为水图能力的重要区别，指出补丁更换可能破坏旧 AI。 | 观察实际登陆与接战，升级后重跑同一地图，不靠造船数量判定。 |

## 直接核对指定样本

作者发布帖：[Immortal](https://forums.aiscripters.com/viewtopic.php?f=8&t=4156)、[Rehoboam](https://forums.aiscripters.com/viewtopic.php?t=4012)。以下行号来自用户提供的原始 `.per`，不是其他版本或网页摘要。仅记录行为，不移植规则、表或生成器。

| 文件 | 行数 | SHA-256 |
| --- | ---: | --- |
| `Immortal v0d10f.per` | 115901 | `3880d7ab3ab1d1e5718cfc43a7f55754d760273d863ac46696262b1d65316db7` |
| `Rehoboam 1.80k.per` | 108427 | `36a267b5c6e8523905be6dc28afc2891932bc70639d105aa24c9aa010e6244e6` |

**Immortal**（TheMaximalBeing）。第 48632 行附近自报 v0.10f，生成于 2024-05-11。拿到的是可读的游戏规则，没有原作者的 C++ 生成器。

- 第 17174 行起的函数表把采集点、建筑放置、开局选择、分队和不同单位的状态机分开；第 56252 行起有 28 种具名路线，第 56725 行附近还能通知队友换打法。策略名存在不等于每条都已在当前补丁验证。
- 第 53819 行附近有两次援助评估及限时状态。启发：组队支援是有退出条件的任务，不应无限接管本队。
- 第 49171 行关闭引擎自动打墙；大量跳转依赖生成规则的位置。在这类脚本中插入规则风险很高。新项目保留引擎基础能力，只在有明确收益时短暂接管小队。

**Rehoboam**（The_Night_Panda）。文件名为 1.80k，**头注第 3 行仍写 1.80f**。公开的逐段分析也记录此差异，故以文件名和哈希标识样本，不擅改版本。

- 第 10 行起给出阿拉伯式地图和文明偏好；第 4186 行附近主动警告围墙与选文明风险。第 8246 行起按边中家和地图调开局。借鉴分工，不把法兰克、波斯或玛雅作为运行前提。
- 第 17281、17365、17642 行附近分别控制等待齐射的上限、残血目标和预期过量伤害。第 8611 行附近考虑大队局跳过部分计算。适合先实现有数量限制的局部选敌，再用录像判断是否值得做逐单位伤害预测。
- 第 76680 行附近把目击多段墙或门记为持久状态。看到墙不等于没有通路；我们的设计应提高攻城优先级，并给等待设上限。

[社区 AI 档案：Immortal](https://aoeaidatabase.pythonanywhere.com/ai?name=Immortal) 与 [Rehoboam](https://aoeaidatabase.pythonanywhere.com/ai?name=Rehoboam) 适合挑对照组，不足以证明当前版本的 Elo。[数据库作者解释](https://forums.ageofempires.com/t/guide-how-to-get-more-ai-options/266583)区分了上传者估算与玩家投票，建议以 Extreme 测试自定义 AI。

## 当前补丁改变了什么

调研日能核实的最新正式补丁是 [Update 188329（2026-10-27）](https://www.ageofempires.com/news/age-of-empires-ii-definitive-edition-update-188329/)。它修复了部分狩猎、竞技场造房和大编队寻路问题，加入了控制进攻组运输的战略数值。不能把[冬季公开测试版](https://forums.ageofempires.com/t/winter-2026-pup-notes/291374)当作正式服。每次实测还要记录客户端显示的构建号。

- [185872](https://www.ageofempires.com/news/age-of-empires-ii-definitive-edition-update-185872/) 涉及新文明、Arabian Desert、欧洲骑射替代线、后期 AI 计算量、岛图运输和贸易。[177723](https://www.ageofempires.com/news/age-of-empires-ii-definitive-edition-update-177723/) 修复过侦察、可见单位计数和攻击计时。新版本要同时回归脚本接口与数据。
- [Siege Engineers 科技树快照](https://github.com/SiegeEngineers/aoe2techtree/blob/e56728e76b7d08301fba7b18d5f16bc8554c109a/data/data.json) 对应 188329。只统计 `era=base` 的 56 个文明。可用性是**科技树集合**，不是实战表现：

| 能力 | 静态结果 | 设计影响 |
| --- | --- | --- |
| 开局 | 55 个有房屋，50 个有常规伐木场和采矿场；4 个用聚落，2 个用骡车 | 不用房屋数量判断开局完成，不要求每个文明都有磨坊和双营地。波兰的庄园按脚本接口用磨坊，契丹用牧场而非普通农田。 |
| 主力 | 56 个都有弓兵、投矛手和长枪兵；54 个有弩手，41 个有骑士，二者并集 56 个 | 城堡时代根据实际可训练、可升级的兵种选主力；不能要求所有中家都出骑士。 |
| 破局 | 52 个有基础冲车，另 4 个有装甲象；53 个有常规巨投，魏蜀吴有另一条路线 | 用功能选兵，不能把某一种攻城单位当成唯一出征条件。 |
| 海图与组队 | 56 个都有码头、渔船、运输船、基础战船、市场与贸易车 | 科技树存在不代表船能下水、陆军能登陆或贸易可达，须在对应地图单测。 |

地图参考 [AIRef MapType](https://airef.github.io/parameters/parameters-details.html#MapType) 和 [AoE2 DB 地图分类](https://aoe2db.com/maps)。两者口径不完全一致，例如后者调研时没列 Arabian Desert，且 Random 还包含其他模式。地图名只作初始提示，不能代替侦察。

## 实现依据

[AIRef 指令](https://airef.github.io/commands/commands-index.html) · [战略数值](https://airef.github.io/strategic-numbers/sn-index.html) · [对象](https://airef.github.io/tables/objects.html) · [科技](https://airef.github.io/tables/techs.html) · [条件加载](https://airef.github.io/tables/load-if.html) · [直接单位控制 DUC](https://airef.github.io/resources/articles/leif-duc-tutorial-1.html) · [引擎上限](https://airef.github.io/resources/articles/data-limits.html) · [聊天指令对照](https://pillarofgaming.com/age-of-empires-2-how-to-use-taunts/)。社区文档和解析器均不能替代引擎测试。
