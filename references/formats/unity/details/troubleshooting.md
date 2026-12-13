# Unity 故障册：症状 → 可验证的分流

先锁定出现问题的**实际成品哈希与场景**；不要用旧报告代表玩家当下安装。下表的“历史证据”说明什么路径曾被证实，不能代替新游戏查证。静态通过不自动升级为开机、GPU、语音或实机结果。

| 症状 | 先查什么 | 历史结论和处理 | 验证与边界 |
|---|---|---|---|
| UnityPy 零对象/高熵头 | 输入区间、UnityFS header/declared size、更新版本、完整块表 | Despera 更新仅前0x20被破坏，在匹配本体与后续结构完整证据下重建头 | 全块解压和完整对象消费；新游戏禁用盲复制 header |
| 读到全是代理字符/乱码 | TextAsset原 bytes、BOM、编码 | LTE/.kaiso 为UTF-16LE；不能把默认UTF-8接口读到的 surrogate 再写回 | 原字节→严格解码→回编码/不变字段证明 |
| 新一轮改字体后旧UI翻译丢了 | 同对象先后set_raw_data和get_raw_data | 某 UnityPy 路径第二次读原backing data覆盖第一次修改 | 合并同对象计划或读obj.data；保存重开核对两项同时存在 |
| 开场后反复初始化或场景卡住 | 原物理CRLF、native BlockSearcher、ALR/label | TYB把原UTF-16LE CRLF规范化成LF，读者仍按CRLF及每行+4字节步进 | 原CRLF/坏LF/恢复CRLF负控；保留原no-final-newline，不跳过场景 |
| 选项点击后永久加载 | 实际target/av及空字段fallback；先读[选择身份与分支合同](../../../choice-identity-and-branch-validation.md) | Crown原EXSelect用显示Text回退生成op_1_はい；中文显示生成不存在标签 | 稳定row/key保留原target/value；所有分支、动态名、未知行passthrough；原禁用路线不“修开”；需要实例再读[Crown](../cases/crownbearer-pc-20261207.md) |
| 流程图/CG分组消失 | 路线表字段和native hash/exact compare | Berezinski裸路线名是查找键，翻译导致哈希未命中 | 还原Select/CG/Chart原键和七个裸literal；显示复合串翻译；恢复数据链不代表解锁实测 |
| 默认姓名仍日文 | saved profile/OnEnable/reset/default与资源初值 | Crown显示读PlayerSystemName，资源改了也被旧档默认值覆盖 | 仅exact旧默认转换；任意自定义名不迁移；确认保存路径照原生 |
| 起名后菜单不见 | 原脚本同场景显隐时序 | Crown Op122隐藏/Op480恢复，反馈截图在Op176，为原设计 | 对比原逻辑再决定；撤销不该提前恢复菜单的草稿 |
| 中文正常但角色语音/Log回放没了 | message字段所有消费者、actor识别、async存在性查询 | KALEIDO翻译display共享key，上游回看资格查询先清掉voice ID | 沿query→store→click→load核验及旧行为负控；保留默认/改名alternate和missing fallback；不修旧空log存档 |
| 仅设置/帮助栏缺字或字形不同 | 活动组件直PPtr、fileID外链、runtime map、fallback | Le Mirage FontInfoData.CN并未改写场景直接小字体引用 | 绑定已批准字体，字号/布局不顺改；source cmap PASS不能证明全部surface |
| 替换FontData后仍是方框 | m_FontNames、family、fallback与embedding | 神々旧版遗漏原字体别名；动态Font加载链不同于SDF | 保存包里读FontData和名字/引用；旧类型树失败对象仍需盘点 |
| 全角句号扁、中点低、字距怪 | glyph rect/metric quad/bearing/advance，SDF contour | KALEIDO可只修度量，不能见问题就重烘atlas | same-face ink测量、float32 span inverse、advance不变和非目标字形像素证明 |
| 黑边糙/偏色 | 纹理native通道、linear/block-linear、shader采样和材质色 | TYB RGBA4444截图红青边而CPU灰；模拟复现只是线索；后续Alpha8分层实现 | 解码相同不算GPU相同；保留目标端未测；别复制同源不同GXP shader blob |
| 逐字段宽度合格仍超框 | 一页累计段数、wait是否清框、runtime字号 | TYB FAN有21页累积溢出，改22记录可选break；神凪实际三存储行 | 累计页级audit，真实名字上限/样式；不造新点击掩盖 |
| 辞典首条漏处理、标题括号进正文 | CSV是否有header、列数、列表/详情双标题、quoted multiline | Berezinski299无表头；81标题两列需完整【编号】，分列时错误把】带进释义 | 独立CSV重读，首/末/所有列、去soft break恢复文本；固定15字是本作用户规则 |
| 改一个称呼后仍在某处出现旧词 | 原脚本/缓存/选项/DB多副本和最终解压流 | Berezinski修词需脚本、cache对象与DB同步，刷新对应catalog项 | 字段级计划+全stream残留扫描+其他字段不变；DB备份按行内容比，不只文件hash |
| Vita3K正常、实机保存C2-2000-2 | 补丁版本/装法、列表vs确认写、原版对照、native参数、thumbnail、内存 | TYB原字体Alpha8为8MiB，旧RGBA32为64MiB；保存native局部未改、固定参数未越界，但未锁根因 | 不宣称内存耗尽；不清档；按故障步骤单变量硬件候选，未测硬件保留未解决 |
| 看起来新build目录已存在却无成品 | receipt、final manifest、实际ZIP/hash、写入日志 | 源码可能只完成计划/备份；Berezinski后续已由v0.1.9正式报告补齐交付证据 | 最新完成步骤作为恢复点；不能把代码“将会写”当作已发布 |

## 一次修复如何收敛

1. 从玩家当前安装/正式ZIP和有效原版配对开始；记录不确定的版本，而不是擅自认定旧包就是故障包。
2. 在最短可检验链上复现错误：错误目标label、旧字段值、错误编码、上游voice清除，或具体PPtr。记录负控能否重现。
3. 限定修改面：一个display字段、一组fallback、一份font binding、一段既证float等。底层原因和视觉调整分开。
4. 用原始资源加声明修改重构“预期完整对象/文件”，对最终包实际载荷比对；不要只搜索中文是否出现。
5. 复核相邻消费者：default/custom name、backlog、choices、full screen、settings、各语言镜像与cache。没有实际证据的范围写待确认。
6. 新用户反馈可使旧“通过”失效，但不会自动证明另一个原因。保留旧版本/hash和真正失败项，避免覆盖历史证据。

## 证据定位

- [Crown 选项与默认名案例](../cases/crownbearer-pc-20261207.md)
- [Berezinski 路由/CSV/镜像案例](../cases/berezinski-majo-ns-20261212.md)
- [TYB 当前与历史版本](../cases/yamanote-psv-main-fan-20261205.md)
- [KALEIDO 原生初始化/语音/排版](../cases/sins-of-kaleido-ns-20261205.md)
- [设置字体引用](../cases/le-mirage-mystique-ns-settings-font-20261204.md)
- [完整审阅来源清单](../../../../scripts/materials/index.md)

