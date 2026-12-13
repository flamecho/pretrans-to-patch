# Unity：资源身份、剧情子系统与原生补丁

资料层级：宿主运行时，必须继续判剧情格式。

## 路由：Unity不是统一剧情格式

先确认Unity版本、Mono/IL2CPP、序列化资产/UnityFS及有效更新；然后选择Utage、Naninovel、LTE、Orange ADV、CSR或当前自研消费者。TextAsset、MonoBehaviour和Addressables是载体/加载机制，不能据类型名就决定文本语法。

| 已观察层 | 应确认的证据 | 后续处理 |
|---|---|---|
| Utage | AdvImportBook/ScenarioSheet、chapter/scenarios与命令处理器 | 表头、rowIndex、实体串、PageCtrl、设置表 |
| Naninovel | ScriptLine、managed reference RID、PrintText.parts与textMap | 按RID解析并顺序组装动态片段 |
| LTE | LTE原生插件、BOM标签文本与读取函数 | 标签/名字/点击，二进制UI另解析 |
| Orange ADV | AdvGame读取原语与moji.tbl | 严格指令消费、字表和等待 |
| CSR或自研VM | 实际record、指令分派及字符串引用 | 独立方言与受限读取/写回 |
| 未确认剧情层 | 只有UnityFS、MonoBehaviour或可读日文 | 继续追字段/消费者，不按池序宣布全量 |

## 资源身份与一次盘点

稳定键至少含资源相对路径、assets文件身份、pathID、类型、字段/记录身份。相同pathID在不同文件可重复；m_FileID按所属文件externals解，不能全局匹配。保留原对象摘要、程序/metadata或Mono/AOT配对、选择器、文本来源、镜像和缓存关系。

本体/更新需先归属有效文件。魔女と亡霊更新替换metadata及全部脚本bundle并新增序章；不用更新会漏内容。旧metadata偶然能解新bundle只在完整字段/消费已证时作为限定兼容，不变成跨版本默认。UnityPy零对象也可能是区间、损坏头、缺依赖或剥除字段树，不自动等于加密。

## 读取结构与显示模型

TextAsset先存m_Script原字节，UTF-16LE数据不走默认UTF-8写回。MonoBehaviour缺字段树时从匹配程序恢复，对齐、array/vector及原字节完整消费验证后才使用，不全局修改依赖库。

快速读取器回退纯读取器或修复字段对齐，必须有实际字节证据，限定到所观察字段／类型；解析错误保留，一处标志修复不能推广到全部 Unity 构建。AdvImportBook 还须核对网格维度、单元字符串编码／对齐、UTF-16 单元总数、逐表缓存长度和模板展开；原始与展开缓存可以合法采用不同宏语法，各自保留，活动本地化镜像及命令设置也在覆盖范围内。

Crown的book/scenarios含entityIndexTbl与entityDataList，显示实体优先originalStrings，避免导入阶段求值覆盖动态模板。Utage空Command/Character带Text也可生成正文；Input、InputBrPage、BrPage、Next/Br、标签与选择结束分开建事件。同一Text字段和一次点击不是恒等。

Naninovel的RID分ScriptLine与Command，正文parts按id查textMap或保留expression，按顺序组装。AuthorId、GotoPath、角色/语音/回看资格键可在显示前参与查找；不能将一处日文姓名的所有用途一起翻译。LTE和Orange另依自身等待/字表合同，不套Utage规则。

Naninovel 衍生参数还可能共用正文查找、演员及语音 ID，包含按原参数数量选择的分支和异步／回看查询。沿播放及日志插入检查真实语义，不能只验证稍后的已存语音加载；另设显示通道前须分别证明其合同。原生代码也可能显式连接多条物理脚本行，不能预设由组件自动折行。

## 可见文案与内部键

表、正文、菜单、名字输入、默认名、辞典、章节/曲名、提示、日志和额外组件分别盘点。旧阅读排除UI不构成完整汉化范围。

Crown的空target/av曾回退到翻译后的选项文案，破坏跳转和变量；固定原SelectTbl身份。Berezinski路线字面量参与原生哈希；神凪关联姓名跨两表；Blackish NameText可能是本地化key。先列所有消费者，再决定显示别名与稳定键分离。

选择回退按稳定行键保存原身份，并包含动态姓名上下文、重复标签的先后次序和原禁用选项；显式 target／value 保持，未知生成行回到原路径，不借修复翻译恢复原本缺失的路线。仅用于显示的自称注释不得进入存储身份。内部角色名、表键、标志及资源标识即使与可见文案同文，也只改已证显示列／调用，采用明确白名单与精确别名；文字 getter 的布尔参数可能控制遮罩等状态，不能猜作“允许翻译”。

资源默认值可能被个人资料遮住，姓名面板激活、Default、确认及持久化分别追踪。可定点转换已证旧默认回退，不改任意自定义名，也不全局迁移存档；显示自称、存储身份与正文展开各自保留。界面暂时消失时先比原脚本同场景时序，源命令可能有意隐藏后恢复，截图差异不授权新建菜单显示时序。

Mono 修改须锁定程序集与 AOT 配对，静态检查保存后的 IL、非目标方法、栈合流、异常流和引用；不为检查而执行游戏程序集。补丁器源码编译成功不能证明保存的 IL 及配对原生代码正确，外部检查／编辑工具从[依赖说明](../dependencies.md)取得。

## 写回与无修改重建

先完整读者与原文无修改重建/逆向恢复，批量合并同一对象的修改后只保存一次。输出重开比较对象集合与无关raw字节，不用“typetree等价”掩盖归一化。set_raw_data后get_raw_data可能仍读原backing data，编辑计划须基于当前obj.data，最终以重开为准。

Utage text_length可按UTF-16单元累计全部格，CSR label是代码相对偏移，LTE有索引镜像；不是同一种写回公式。变长字符串、引用和缓存逐层检查；未解字段留明示未知，不静默丢弃。

少数固定浮点字段变化，只有在原始字节范围和逆向恢复均带断言时才可定点处理，不能因此接受广泛序列化归一化。bytes 与整数数组仅在对应字节等价已证明处转换，FontData 的字节比较也不能放宽其他字段相等要求。

严格 JSON 失败可能来自字符串内未转义 CR／LF，不能据此称为“没有文本”。明确记录严格失败，仅为该缺陷启用有边界回退，保留精确段落和标记归属，仍拒绝重复键及非有限数。空原生占位另计，纯汉字及拉丁可见标签也需分类；使用稳定类型／字段选择器，不靠日文原串搜索定位。[Utage 构件](../../scripts/_lib/utage_book.py)和[JSON 读入构件](../../scripts/_lib/json_text_intake.py)均不是统一 Unity 解析器或可见性分类器。

## IL2CPP 字面量池与真实初始化

先建立完整 metadata 头、区段结构、表数量、原生字面量加载器及源版本身份；版本号不能独自选择双字段／三字段行或偏移基准。真实读取器允许时，优先保持字面量 ID，追加对齐字符串池，仅修改所选记录和池字段，非字面量区原样保留；逆向／截断后恢复原字节。显示文案与标志／资源／语音键分别分类。

必须增加 ID 时，追 metadata 初始化、token 分派／缓存、实际加载点、对象分配及 GC 写屏障。检查冷／热调用、拥有者／重入／等待状态及多个重定位基址，并以返回未解析 token 为负例确认测试确实失败。代码洞归属与内存权限分别证明，零填充不证明可作为可执行空间或空闲载荷区。

未知或未标记值保持原行为，每个最终加载消费者单独核对；回看及异步续程可能在已测播放函数前再次覆盖值。启动、文字／语音路由、metadata 和 IPS 绑定同一最终包身份，资源同时变化时只更新 IPS 可能无效。[字面量构件](../../scripts/_lib/il2cpp_literals.py)与[同索引追加构件](../../scripts/_lib/il2cpp_pair_pool_append.py)仅接受显式受限结构，不自动发现 schema、修复可执行文件加载点或保证各调用者初始化。

## 字体定位、预览和版面

从场景/Prefab的Text/TMP走PPtr到Font/FontAsset、glyph/character、atlas、stream和material/shader。正文、名札、设置、辞典、输入及日志可有不同face与字号；仅改FontInfoData或FontData不保证重绑。

盘点内嵌 FontData、旧版 CharacterRects、TMP 字符／字形表、材质、回退数组及内联／外部图集。语言映射已翻译不代表设置组件的直接字体 PPtr 已重绑；同时追运行时语言、预制体实例化、自动字号和逐消息覆盖。旧版 UGUI horizontal overflow 与 TMP 换行／溢出分别确认；滚动面板检查 preferred-height 和 content-size，固定对白框按实际激活配置量测。

轮廓源、烘焙字号、padding、FaceInfo、bearing、advance、组件size与运行期scale分别记录。纹理Format数字不证明GPU排布，核对上下方向、mip、linear/block-linear和外部流extent。十字预览取实际原图集与保存重开的候选，说明全部必需字覆盖；源cmap与成品图集是两项检查。

TMP 另记 SDF 烘焙格、padding、图集极性、四边形／边距、point size 和运行期缩放。纹理未改时，扩大 quad 也可能让句号扁平或中点移位；按已证 alpha 轮廓及同字体墨迹对齐标点，仅改墨迹时保留前进量，不能猜轮廓阈值或纹理上下方向。流读取标志、预处理、尺寸、mip 和原生解码共同决定线性、由下至上或块线性布局；外部流范围与无关纹理字节保持，受限 Alpha8 编码器不支持任意布局。

TMP 稀疏增补保留旧表前缀、图集尺寸、字形度量及声明 padding 矩形外全部像素，重开保存对象并核对最终资源归属。烘焙覆盖与运行阴影分别验证，动态轮廓可能依赖 shader，不能把批准描边重复叠加。后加显示注释引入新字符时，重算最终字集，仅按批准字体合同增补，再回读最终包。

软行按真实窗口、tracking、行距、自动缩放、overflow、动态姓名和富文本量宽。先句号/逗号，再其它合适标点，必要时自然短语，不为均衡字数拆句。15字是特定用户评估阈值，不是Unity固定宽度。冻结措辞后只改已证软行，宏/分支/真实页不动。

对应受限工具为 [PPtr 清单](../../scripts/trace_unity_level_font_refs.py)、[内嵌字体验证](../../scripts/verify_unity_embedded_fonts.py)、[TMP 度量](../../scripts/_lib/tmp_sdf_metrics.py)及[稀疏增补验证](../../scripts/verify_tmp_sparse_append.py)；其断言不能证明字体在实际运行中活跃绘制。

## 封包与按需细节

最终ZIP重开核对对象选择器、程序/metadata配对、font/atlas/stream、全部改动成员和加载索引。Addressables的CRC、Hash128及sidecar语义从原catalog证明；不是所有bundle改完统一算MD5，也不向原本无sidecar的游戏发明一个。

Addressables 的 bundle、catalog、CRC／size 元数据及已有 hash 文件属于同一发布集合，只改相应类型的 catalog 项并保留语音／资源键，独立核对本作哈希格式。未改 bundle 字节一致时可复用该项验证，最终正文变化仍须重新闭合字集及版面。

需要细节再读：[剧情合同](unity/details/scenario-contracts.md)、[故障诊断](unity/details/troubleshooting.md)、[工具说明](unity/details/tools.md)、[Utage/TMP](unity/details/utage-unity-tmp-workflow.md)、[SDF度量](unity/details/unity-tmp-sdf-metrics.md)、[Mono状态](unity/details/unity-mono-display-and-state.md)、[IL2CPP字面量](unity/details/il2cpp-native-literal-initialization.md)。历史CPU/静态检查、用户反馈与代理实际启动分别报告，不能把原文窗口观察升级为汉化运行成功。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `crownbearer_unpack.py`：在技能目录运行 `python -B scripts/materials/find.py crownbearer_unpack.py --kind source`。

- `crownbearer_extract.py`：在技能目录运行 `python -B scripts/materials/find.py crownbearer_extract.py --kind source`。

- `naninovel_extract.py`：在技能目录运行 `python -B scripts/materials/find.py naninovel_extract.py --kind source`。

- `dd_utage.py`：在技能目录运行 `python -B scripts/materials/find.py dd_utage.py --kind source`。

- `unity_textasset_dump.py`：在技能目录运行 `python -B scripts/materials/find.py unity_textasset_dump.py --kind source`。

- [冠を持つ神の手 Unity版：材料检索](../../scripts/materials/index.md)。

- [ハンサムロンダリング -the mystic lover-：材料检索](../../scripts/materials/index.md)。

- [魔女と亡霊のヴォロンテ：材料检索](../../scripts/materials/index.md)。

- [TOKYOヤマノテBOYS for V MAIN DISC：材料检索](../../scripts/materials/index.md)。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。

## 资源清单与按症状直达

不要每轮重新扫描几千个 bundle。第一次输出以下索引，后续以输入哈希判断是否可复用：

| 记录 | 至少保存什么 | 能解决的问题 |
|---|---|---|
| 有效版本 | 本体/更新身份、源哈希、当前实际加载文件清单；静态解析与运行观察分列 | 旧本体能够解析，但更新把全部脚本 bundle 换名了 |
| 资源对象 | 相对路径、序列化文件名、path ID、类型、m_Name、原始对象 SHA256 | 同一 path ID 在不同文件里重用，不能全局匹配 |
| 程序配对 | Mono DLL 与 AOT 模块，或 IL2CPP 主程序与 global-metadata 的哈希/版本 | 旧 typetree、旧 token 表、旧 AOT 地址混入新包 |
| 文本来源 | 稳定 selector、原始字段、字节/行区间、读者/显示用途、缓存/本地化镜像关系 | 同文不同分支被误去重；只改文本副本而运行仍读缓存 |
| 页面合同 | 消息提交、追加、输入等待、清页、模式切换和选择结束 | 一行字段能放下，但累计一页超框 |
| 字体消费者 | 组件/字体/材质/图集/stream 的完整 PPtr 链、字号、运行时覆盖 | 正文正常而设置小字缺字；只改 FontData 未改真实引用 |
| 当前恢复点 | 已完成步骤、输入/输出哈希、批准字体与冻结译文、已知失败与下一步 | 防止把未执行的计划或历史草稿当成最新成品 |

最低身份键建议为 `(资源相对路径, assets_file.name, path_id, 类型, 字段路径/原生记录号)`。目录 basename、对象名、日文内容都只能辅助定位。映射写成机器可读 JSON；保留人可读摘要说明未解析项。

### 外层和字段树核对

1. 用当前目录和加载索引确认有效资源。Addressables 的路径、依赖包、语言和正式注册范围分别列出；不要认为 catalog 中所有资源都是本版可游玩内容。
2. 解包失败先保留错误。`UnityPy.load()` 零对象可能是错误区间、缺依赖、被破坏的文件头、剥除字段树或不支持的序列化，不自动等于加密/无文本。
3. `DesperaDrops` 更新资源曾仅前 0x20 字节损坏；当时比较同名本体、验证其后大小/块结构并全量解块后才采用有据修复。这个数值只属于那份资源，不能见乱码就复制其他游戏的 UnityFS 头。
4. TextAsset 优先保存 `m_Script` 原始字节；按确证编码解码。`.kaiso`、LTE 曾为 UTF-16LE，不能拿 UnityPy 的 UTF-8 字符串接口直接写回。
5. 缺 typetree：用匹配版本/程序集生成，再验证完整消费。Crown 的 `m_Enabled` 对齐与 string-array/vector 修正只是已证字段树补丁；对新游戏不能全局修改 UnityPy。

原生解包与平台证据参见[Switch 来源](../extraction/platforms/switch-nca.md)、[BKTR](../extraction/platforms/switch-bktr.md)和[Vita PFS](../extraction/platforms/psv-pfs.md)。加密材料留在用户输入，不进入技能脚本或报告。

| 当前疑点 | 按需阅读 |
|---|---|
| 设置页仍缺字、正文已正常 | [专题](unity/details/unity-settings-font-binding.md) |
| 内嵌 FontData 与保存后原字节不符 | [专题](unity/details/unity-embedded-font-readback.md) |
| 兄弟作品的字体和资源版本差异 | [专题](unity/details/unity-sibling-font-revisions-and-eden.md) |
| Vita Alpha8、动态描边与生命周期 | [专题](unity/details/unity-alpha8-runtime-effects.md) |
| Switch 图集、stream extent 与局部标签消失 | [专题](unity/details/unity-switch-localization.md) |
| 魔界三作的具体版本、配对与受限实现 | [专题](unity/cases/makai-three-ns-20261207.md) |
| 对话显示文本与声音资源键分离 | [专题](unity/details/dialogue-voice-key-separation.md) |
| IL2CPP字面量重定向与启动失败 | [专题](unity/details/il2cpp-native-literal-initialization.md) |
| Unity 的场景层、文本边界与可编辑合同 | [专题](unity/details/scenario-contracts.md) |
| Unity 工具与游戏适配器怎么选 | [专题](unity/details/tools.md) |
| Unity 故障册：症状 → 可验证的分流 | [专题](unity/details/troubleshooting.md) |
| Unity后期补译、字体闭合与发布冻结 | [专题](unity/details/unity-late-text-and-release-freeze.md) |
| Unity旧位图字体、物理剧情行与既有字面量ID | [专题](unity/details/unity-legacy-fonts-and-literal-pools.md) |
| Unity Mono：显示文字、保存身份与静态修复 | [专题](unity/details/unity-mono-display-and-state.md) |
| Unity PSV：Mono AOT配对字符串、原生逐行读取与位图颜色 | [专题](unity/details/unity-psv-mono-aot-and-bitmap-fonts.md) |
| Unity TMP/SDF标点度量与软换行修订 | [专题](unity/details/unity-tmp-sdf-metrics.md) |
| Utage/Unity/TMP：按实证制作补丁 | [专题](unity/details/utage-unity-tmp-workflow.md) |
