# 薄桜鬼異聞 ベレジンスキーの魔女：CSV 路由键、剧情缓存与增量修订

本页按2026-12-12实际报告整理。当前完成凭证为2026-12-12 15:17:35写入的 v0.1.9 验收报告；v0.1.8为此前人称修订基础。版本状态来自实际交付报告，不能只按构建目录名推断。不要凭旧 assets README 的“Latest v0.1.7”继续构建。

## 已证来源与当前状态

Unity 6000.3.19f1、IL2CPP v39；本体 `01007FF023A0E000`/v0 与更新 `01007FF023A0E800`/CNMT65536。当前 v0.1.9 ZIP SHA256为 `3c6694d3ff04c8b1a2704fe7197eb91efa8c7cb1f2bbd25c3ff22b5f0506eed5`，179成员。按Atmosphère SD根目录布局，LayeredFS指向本体ID、要求上述更新。这个来源/TitleID/CRC合同不可作为别作默认。

原文提取报告确认：148个事件脚本，28210条SET_TALK、1044条SET_NOVEL，351个小说页（340多段页附合并行）、72实际选择点/164有效选项及299辞典。旧报告把辞典写298而后实证为无表头299，选择及统计应以最新独立重读为准。

运行状态：所有版本报告均未启动游戏/模拟器；Chart五分支的实际解锁状态、控件最终布局与GPU显示未验证。用户对某个修订认可与代理runtime_tested须分开。

## 资源与原生读者

- UTF-8 `Data/StreamingAssets/Script/*.h`，STORYFLOW第一次出现顺序决定脚本排列；SET_TALK五参、SET_NOVEL四参；NEXT_PAGE/NOVEL_END清小说缓冲。
- CHOICE.csv使用实际调用的非空跳转目标数限制有效选项。源CSV有一条超过实际分支数的选项与两组未调用选项，不能凭表内存在就算当前可见。
- 同剧情在Addressables场景cache `SetTalkLineData.dataList`重复储存，字段有lineNumber/record_index。补丁与后续术语修订均须对两者同步，保持脚本路径、顺序、actor/voice/branch及page身份。
- 初提取发现一条DSL缺引号/右括号，只有精确对应cache记录后才恢复阅读字段。脚本与缓存对账29213完全同、27仅ASCII空格差异、14含制作尾注；这些是分类差异，不能一律把缓存文本覆盖脚本。
- UI分散于事件/曲目/选择/辞典CSV、Unity文本字段与IL2CPP可见literal。名札和剧情选项已证为原生文字/CSV，图像候选未进入补丁。

## 失败一：路线汉字看似显示名，实际上是键

初版将 `SelectDataBase`、`CgDataBase`、`ChartDataBase` 路线名与七个裸metadata字面量翻成中文，Chart原生 `GetChNumber` 用编译期哈希分派识别原键，结果未命中；CG分组还有精确string filter。

修复保留三表原键与七个裸literal，复合的可见UI句子仍翻译。静态验证147条Chart记录的五字段、编号、章节、脚本、flag不变；98行CG分组同原键集合。v0.1.0–0.1.2不是可继续基线。恢复原键使静态链路闭合，**不证明**五分支解锁在实际游戏可用。

通用化结论：日文字符串应按所有消费者分类；显示、route/group/resource key使用独立记录；词面相同不构成可全局替换的证据。

## 失败二：无表头 CSV、列表/详情双标题与括号

DICT.csv无header，共299条。v0.1.4误当首行、造成第一条不换行，同时81个 `【编号】` 标题缺右括号。v0.1.5只修列表标题，详情标题仍缺，释义中还多一个前置 `】`；v0.1.6才同时修两标题列和释义。

验收必须独立CSV读取所有行（含第一/末条）、逐列比较。第2列为列表标题、第5列为详情标题；81个编号后缀的开闭括号及原编号须完整。源边界标点不能因简单split/截取混进正文。

用户为此辞典单独指定每行最多15字；全部299条核验且去新软换行恢复旧正文。此规则与项目通用“超过15字开始评估”不同，也不是Unity固定宽度。旧静态记录中的758×532.39视口、TMP44、spacing11/58及滚动Content只描述序列化参考尺寸，非游戏内测量。

## 失败三：词句修订只改一层会留下旧文

v0.1.7称呼修订同步DB的807条/810处、剧情脚本822字段/825处、cache820字段/823处及7选择，87cache对象重开比较；译库原日文及其他列逐条保留。SQLite backup文件hash可因页布局不同，备份验证要比记录内容。

v0.1.8再按日文及邻句核对11207无名札叙述候选，改38译库记录/40剧情位置，25cache对象重建。女主主观叙述和男角第一人称回忆均随**当前视角**判断，不能把全部旁白机械改为“我”。范围只限筛出的自称/代词，不称全篇精校。字库已覆盖，修订行最大1138.5/1150，保持先前软换行/控制边界。

v0.1.9报告补足后续术语同步的完成凭证：修订称呼、第一人称及特定语境的人类称谓；脚本旧词29处、缓存字段27处同步，Addressables CRC/大小/Hash128已更新，179成员封包及manifest/缓存回读通过。新增修改1条译库记录，之前暂存术语也进入补丁。该报告没有补足游戏运行或流程图五分支解锁证据。

## 字体及 Addressables

原生两面BO Ryumin EB-KL38pt、BO TBMincho E40pt，候选Source Han Serif SC Heavy，四份原生字体副本。最终repertoire与直接使用cmap须分开核验；源专用U+203E/U+2044保持原映射。预览基于原SDF/metric，静态图不是运行截图。

当前有效更新只有catalog.bin，没有catalog.hash。三改bundle各匹配一个AssetBundle options项；原CRC全0但实际已计算原decompressed stream CRC。该版验证写入解压UnityFS块串联CRC32、bundle文件size及16字节cache Hash128（该构建使用原bundle bytes MD5），只改options字段。后续词修只重算受影响cache项，其余两个bundle与catalog其他字段冻结。

源码中通过KALEIDO的 [CRC审计](../../../../scripts/materials/objects/5e/5ea6dbc520a0472b649a8bbe04acd6e4daf43a9fe979ce80a5e873b52dc540e7.py) 找记录并验证解压数据；复用前本作已重新证明record布局。不能推广为“所有Addressables Hash128=MD5”。

## 源码与证据怎么接续

- 旧案例与来源身份保留初始构建和v0.1.7信息；当前状态优先本页和最新正式报告。
- v0.1.8验收、人称逐条依据、v0.1.6括号修订。
- 现存原自制入口在本机工作区；统一游戏工具归档后按 `scripts/materials/catalog.json` 查源路径/哈希。历史builder含直接DB更新、正式补丁输出，不能在skill里直接运行。
- 复验顺序：锁最新完成ZIP→冻结script/cache/choice/DB身份→selector级修改计划→保存重开cache、其他对象raw不变→重算准确catalog项→最终ZIP179成员/manifest/解压stream残留与字形宽度检查。


- v0.1.9正式报告：本次维护时实际阅读；本文所列成品哈希引用该报告，未重新构建游戏。
