# RelentlessImmortal 规则变更

原版：Immortal v0.10f。点击“文件名:行号”可查看当前源码。已删除的规则链接到跳过或替换它的代码。

## 0.0.2

### 新增规则

- 为原版未覆盖的 11 个文明补充开局、配兵和科技选择，包括契丹牧场和三国的牵引式投石机。 [civs.py:22](../civs.py#L22-L63)、[civs.py:292](../civs.py#L292-L382)
- 盟友可以用聊天口令指定进攻目标、调兵、建造、索要资源和指定生产。104 禁止 AI 主动投降，105 恢复自主判断。 [orders.py:113](../orders.py#L113-L178)、[orders.per:35](../orders.per#L35-L54)、[build.py:878](../build.py#L878-L903)
- 己方安全时，派兵和僧侣支援受攻的友军城镇中心或城堡。多家 RI 可以合攻同一段墙。 [breach.per:328](../breach.per#L328-L444)、[breach.per:472](../breach.per#L472-L502)
- 封建后期派斥候巡查外金、石矿和圣物。城堡时代优先派 5–8 名步弓或骑射找落单村民。 [frontier.per:107](../frontier.per#L107-L163)、[frontier.per:1021](../frontier.per#L1021-L1087)
- 派不出游猎队时，才考虑派 2–4 名机动近战兵守外金。护卫到位、归路畅通后再派矿工。 [frontier.per:198](../frontier.per#L198-L216)、[frontier.per:547](../frontier.per#L547-L598)、[frontier.per:894](../frontier.per#L894-L909)
- 附近部队可以点杀没有掩护的村民。正面交战约 50 秒没有推进时，另派 3–4 名机动兵袭扰。 [field.per:704](../field.per#L704-L879)、[raid.per:121](../raid.per#L121-L153)、[raid.per:317](../raid.per#L317-L330)
- 发现成群射手时，掷矛手分组射击。骑兵可以单独截击，也可以在正面接战后从侧翼包抄。 [battle.per:723](../battle.per#L723-L838)、[charge.per:12](../charge.per#L12-L38)
- 敌方冲车或装甲象单独攻打城堡或城镇中心时，附近空闲骑兵出击解围。 [support.per:102](../support.per#L102-L253)
- 行军中的士兵被猛兽攻击时，附近士兵可以就地反击。 [guard.per:32](../guard.per#L32-L103)

### 修改规则

- 攻墙从黑森林扩展到所有地图。能绕就绕，确认封路才为首辆冲车或装甲象留资源。 [breach.per:980](../breach.per#L980-L1052)、[siege.per:129](../siege.per#L129-L179)
- 护卫到位后，近战兵和冲车拆墙，重型攻城器打城防，射手打守军。破墙后能安全通过就进城，缺口太窄再拆一段。 [breach.per:1315](../breach.per#L1315-L1382)、[passage.per:169](../passage.per#L169-L222)、[passage.per:376](../passage.per#L376-L403)
- 巨投优先反击正在拆己方城堡或城镇中心的敌炮。同一台巨投接到反炮令后，本轮不再改令。 [treb.per:31](../treb.per#L31-L48)、[build.py:1002](../build.py#L1002-L1007)、[support.per:473](../support.per#L473-L494)
- 巨投有掩护才前推。已有巨投闲置或在途时，暂停追加。 [battery.per:239](../battery.per#L239-L251)、[support.per:396](../support.per#L396-L461)
- 反制射手只额外补轻骑系。远防或速度不够，先考虑骑甲或畜牧；升级后仍追不上就不补兵。 [field.per:284](../field.per#L284-L326)、[field.per:377](../field.per#L377-L423)、[battle.per:465](../battle.per#L465-L479)
- 骑兵近处可以拦截，远追必须比目标快。正面截击人数不足就换目标，闲置骑士也能参战。 [field.per:987](../field.per#L987-L1016)、[charge.per:268](../charge.per#L268-L284)、[charge.per:196](../charge.per#L196-L228)
- 其他部队正在点杀村民时，游猎队继续巡查，不再立即回家。 [frontier.per:1128](../frontier.per#L1128-L1180)、[field.per:451](../field.per#L451-L462)
- 主城周围 20 格内实际受击才启动 24 秒防守计时。只有外围受袭时，最多派 4 名附近闲兵，不撤回攻墙队。 [breach.per:185](../breach.per#L185-L237)、[charge.per:343](../charge.per#L343-L377)、[battle.per:423](../battle.per#L423-L456)
- 暂停 RI 额外调远军回家的攻击移动命令，保留原版防守。 [guard.per:2](../guard.per#L2-L28)
- 封闭地图上，家中安全且进攻没有进展时，提前建第二、第三座城镇中心。准备升帝时，补轻骑要给升代留粮。 [battle.per:149](../battle.per#L149-L176)、[field.per:330](../field.per#L330-L360)
- 市场按实际缺口买卖，常规交易至少间隔 30 秒，90 秒内不反向交易。 [build.py:363](../build.py#L363-L432)
- 分城、矿营和临时木墙短时间内不在原地重复下单。游牧开局找不到理想位置时，提前尝试其他位置。 [build.py:182](../build.py#L182-L197)、[build.py:288](../build.py#L288-L338)、[build.py:639](../build.py#L639-L654)
- 盟友离场后重选有效目标。黑森林集结点太近或走不到时，不再反复下达行军令。 [build.py:572](../build.py#L572-L615)、[build.py:618](../build.py#L618-L636)
- 僧侣取圣物前检查各家敌军和城防；已经带着圣物的僧侣优先送回修道院。 [relics.per:147](../relics.per#L147-L190)、[relics.per:47](../relics.per#L47-L86)

### 删除的原有规则

- 不再按时间、兵力、引猪路线或建筑位置自动拆自家墙门。增援确实被挡且附近没有门时，每局最多自动拆一格墙。 [build.py:665](../build.py#L665-L685)、[field.per:123](../field.per#L123-L280)
- 射手找不到其他目标时，不再集火敌方墙门。 [siege.per:37](../siege.per#L37-L44)、[build.py:941](../build.py#L941-L946)
- 巨投不再随主力追击移动单位，也不向它们的预计位置开火。 [battery.per:29](../battery.per#L29-L39)、[build.py:979](../build.py#L979-L981)
- 取消为首座城堡重复买石的第二笔订单。 [build.py:357](../build.py#L357-L361)、[build.py:417](../build.py#L417-L422)
- 取消 RI 早期的两条规则：优先补骑士反制射手；近战护卫不足时改派弓兵守矿。 [field.per:377](../field.per#L377-L398)、[frontier.per:434](../frontier.per#L434-L450)

## 0.0.1

### 新增规则

- 为印加增加聚落、蔷琵兵和相应升级。聚落优先覆盖多种资源，同一座只预留一次木材。 [economy.per:315](../economy.per#L315-L354)、[economy.per:230](../economy.per#L230-L276)、[build.py:130](../build.py#L130-L151)
- 黑森林先在林间通道建门，再从林边向门补墙，避开商路。遇到敌墙时，派有护卫的攻城器拆墙。 [forest.per:342](../../RelentlessRival/resources/_common/ai/RelentlessRival/forest.per#L342-L477)、[forest.per:594](../../RelentlessRival/resources/_common/ai/RelentlessRival/forest.per#L594-L665)、[support.per:748](../support.per#L748-L766)
- 城堡时代主动派僧侣取圣物，送回最近可达的修道院。 [relics.per:17](../relics.per#L17-L86)、[relics.per:256](../relics.per#L256-L269)
- 增加单人资源补助，默认关闭。仅允许作弊时由 1 号位人类开启，多人游戏不加载。 [handicap.per:9](../handicap.per#L9-L50)

### 修改规则

- 印加前六块田优先放在主城附近，放不下再试聚落附近。 [build.py:435](../build.py#L435-L452)
- 野鸡改由村民原地采集，优先两人采同一只。 [build.py:1102](../build.py#L1102-L1109)、[economy.per:459](../economy.per#L459-L550)
- 引猪改看野猪到主城的距离。猪还在追村民时不补射，进入主城附近再击杀。 [build.py:518](../build.py#L518-L559)

### 删除的原有规则

- 附近找不到野猪时，不再搜索全图。 [build.py:471](../build.py#L471-L474)
- 在黑森林停用会占用预留门位的临时围墙和清墙规则。 [build.py:1110](../build.py#L1110-L1114)

[逐条规则编号、版本和修改原因](RI-rule-reference.md#history)
