# TyranoScript / TyranoBuilder：宿主、分词器与标签行为

资料层级：剧情运行时；NW.js/Electron为宿主。

## 找到实际资源与版本

### Switch 双语 Data 与独立 Program

《アル管理人の恋》按内容类型分别配对本体和更新，校验有效视图。最大成员可能属于另一类型。包名 USA 不决定语言，按实际 `sf.language == 2`、日文 KS 和聊天标签选路。核对 `character.ks` 的 jname、`first.ks` 默认姓和名、`subroutine.ks` 的姓名宏。先展开正文宏，再处理图形控制。分别追踪 `#` 清名、动态名札、聊天 name 和被覆盖的声明。核对 mtext、s_ptext、脚本变量、glink 及纯图片等待，不用英文字符比例过滤测验。颜文字按原字段逐条核准。

本版 `[r]` 插入换行并自动推进，`[p]` 等待后换页，`[l]` 等待后检查下文。按标签顺序处理同行多段。`cm`、`er`、移除当前 mtext 的 free/s_free、换场、换名和分支均须复核。引号续句可影响冠名，不能用来跨页分组。用户说“双版对照”时直接按[版式](../extraction/layout.md)在原名 TXT 内交错输出，保留原段编号和正式行号映射。参见[同页分组工具](../../scripts/extraction/tyrano_pages.py)，输入由适配器提供已核实的等待及重置状态。

NW.js附加ZIP、Electron app目录或ASAR只是宿主封装。确认package.json、入口、Config.tjs与随游戏kag.parser/tag实现，再选KS方言。ASAR逐成员offset/size/hash核对，截断重复包不因为头相同就接受。

## 用本版解析器恢复token

普通正则会误解引号内空格、等号、@标签与iscript。可在隔离JS上下文运行随附纯分词器，提供必要trim/replaceAll接口；不执行剧情或脚本代码。每文件独立状态，保留源行和标签表；解析结果还需经过宏、选择及显示handler。

ミルキージャーニー的rhp宏展开为p，rhr为r；行首_是缩进转义，后面的全角空格仍保留。其它同名宏不能照搬。glink text、ptext/mtext、姓名emb与角色标签分别取实际显示字段。

## 等待、清页与文本层

可用 [分词工具](../../scripts/extraction/parse_tyrano.js) 配合随包 `kag.parser.js`。按本版 `chara_ptext` 的设名、切换和清空追踪名札。同一次推进内跨样式标签的 text 片段合并并保留各自来源。按跳转目标区分剧情 `glink` 和导航按钮，另查标题层实体与包外独立附件，分别注明收排范围。

l等待但不清页，p等待并在nextOrder清内层；cm/ct/er、名札层和隐藏/显示各有状态。标签跳转不自动清框，非消息窗ptext也可能是叙事。同屏多个元素需按实际层/等待关系组装，不每标签一点击。

defaultAutoReturn可按当前段落与框尺寸比例清页，需真实宽高/字号/行距，不能只量单串。ruby取基底、nbsp按HTML空格还原；字面缺括号或标签笔误只做有来源的局部处理，不全局“修正”。

## 覆盖与写回

从真实入口建立jump/call图；first、宏定义、系统、预览、回想与未达文件按用途分类，不凭文件名整份排除。记录同文不同显示实例，保留原宏和控制参数。文本可编辑仍需封装、缓存和字体部署验证。

## 封装与分词

NW.js 可将 ZIP 附加到 PE，按 ZIP 中央目录就地读取 `package.json`、`data/scenario/*.ks`、`data/system/Config.tjs` 与 `tyrano/plugins/kag/`。
结合配置版本、入口 `first.ks`、系统调用和剧情跳转核对来源范围，不从媒体目录推定正文。

Electron 变体可能把同一类资源放在 `resources/app.asar`。先从有效安装包定位完整 ASAR，
读取 `package.json` 和入口脚本；不要把安装器、ASAR 和临时解包出的重复副本混为同一层。
用[ASAR 读取器](../../scripts/extraction/asar_reader.py)检查所选成员的偏移、长度和可用的
SHA-256 完整性字段，再把成员摘要与导出文件核对。遇到同头但截断的重复副本，按越界成员拒绝，
并把实际选用的容器、尺寸、版本和摘要写进项目报告。
若 ASAR 来自跨卷 Inno Setup 安装包，先核对 `setup.exe` 和连续编号的 `setup-*.bin` 是否齐备；
外层另有分卷时，按该层的卷清单核对文件名、尺寸和可用 CRC，再解下一层。静态提取指定 ASAR 后，
检查解包器成功退出及实际读到的卷，再用 ASAR 成员边界和完整性字段复核。只出现目标文件名不表示提取完成；
已有截断目标时改用独立输出目录，分别记下失败和成功日志。

剧情范围从已确认的实际入口和显示/跳转调用建立图；`first.ks`、标题菜单、路线选择、staffroll、
系统菜单和媒体脚本要按用途分类。可达与否只说明当前入口调用关系，不单独证明某文件是开发废稿；
检查未达文件中的文字 token、初始化／配置作用和其他入口，再记录收录或排除依据。共享宏、系统脚本
可能被场景引用，即使其菜单文案不在叙事 TXT 中，也要纳入依赖解析并与叙事范围分开记账。

优先调用游戏附带 `kag.parser.js` 的 `parseScenario`，为每个脚本创建独立 parser 状态，保留 token 的源行及标签表。
已证旧版 `makeTag` 会移除引号内 ASCII 空格、临时替换等号并将 `undefined` 还原为空值；通用正则分词可能与运行时参数不同。
仅在隔离的 JavaScript 上下文执行分词器，提供所需 `$.trim`、`$.replaceAll`、警告接口；无需执行游戏剧情代码。
可用[随包 Tyrano 分词器](../../scripts/materials/index.md)批量列出 KS token；该输出仍是
解析中间层，需再关联 story graph、显示 handler、名札状态和选项调用，才能计算阅读行与覆盖率。
原生 `text` token 仍须区分 `iscript`、宏定义、设置预览及叙事正文。

## 显示与动态值

以下规则仅适用于实际 handler 与配置匹配的构建，变化时重查实现。

| 调用 | 已证处理 |
|---|---|
| `l` | 点击等待，不设置清框标记 |
| `p` | 点击等待，设置 `flag_ref_page`；后续 `nextOrder` 分发清消息内层 |
| `r` | 追加 `<br />`，合并排版换行 |
| `cm/ct/er` | 按实现清消息内层；名札是否保留另查字层 |
| `#名前` / `chara_ptext` | 更新独立可见名札，空字符串清名札 |
| `emb`、参数首字符 `&` | 在显示点求表达式，姓名值来自初始化和改名回退 |
| `glink` | 参数 `text` 为文字选项；图片按钮不推定文字 |
| `ptext/mtext` 或对应宏 | 按调用用途收剧情提示，排除菜单标题 |

标签不隐式清框；条件跳转、选择停止及系统子调用要核对是否保留待显示段。
选择前已显示正文即使没有 `p` 也收录，等待而没有新增文字不产生空行。
同页跨点击的原文括号或引号保持同一包装状态，不能因后段没有开括号而另补台词引号；姓名包装差异用 `merged_text` 验证。
Builder 的原生代码标记可能是空宏，显示隐藏宏可能只改可见性；以当前宏定义为准。

`defaultAutoReturn` 可能在新文本开始前比较当前段落尺寸与消息外层尺寸的 80%，超出后清空内层。
使用生效宽高、字号、行距和显式换行核对容量，不能凭单条文本长度否定同页累计溢出。
`ruby` 保留基底，`&nbsp;` 按实际 HTML 参数还原为不换行空格。

独立 `ptext` 也可承载屏幕叙事。核对文字层、追加／删除、显示隐藏及点击处理，将同屏多个文本元素按实际阅读顺序合成一屏；不能将每个标签都当一次点击，也不能因不在消息窗而排除。
编辑器预览的排除须同时证明其执行用途和与正式剧情的对应，不能仅凭文件名中含 preview 就整份跳过。

## 近期适配差异

需要查近期作品的额外载体、选择通路、遗漏或未完成范围时，再读[近期提取实践](practice/recent-extractions.md)。已证格式合同仍以本页和具体作品来源为准。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `parse_tyrano.js`：在技能目录运行 `python -B scripts/materials/find.py parse_tyrano.js --kind source`。

- `asar_reader.py`：在技能目录运行 `python -B scripts/materials/find.py asar_reader.py --kind source`。

- [ミルキージャーニー・レイルウェイ：材料检索](../../scripts/materials/index.md)。

- [アガスターシェルゴサ：材料检索](../../scripts/materials/index.md)。

- [星と鴉の屑籠影絵旅：材料检索](../../scripts/materials/index.md)。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。

## アル管理人の恋

准备独立项目，将有效脚本放在 `PROJECT/input/html-document/0.htdocs/data/scenario/`。从技能根目录用 `python -B scripts/extraction/aru_extract.py PROJECT` 检查统计。再加 `--publish` 生成初稿和证据，随后运行 `python -B scripts/extraction/aru_dual.py PROJECT` 对照原段生成合并候选。保留原稿和映射，具体排除位置只适用于已核对版本。见[初稿工具](../../scripts/extraction/aru_extract.py)与[对照工具](../../scripts/extraction/aru_dual.py)。
