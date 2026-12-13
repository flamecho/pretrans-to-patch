# Godot / Dialogic：PCK、翻译表与时间轴

资料层级：运行时与剧情子系统。

## 当前语言与显示字段

Godot是运行时，PCK是容器，Dialogic是剧情子系统；自定义Widget可能另有文字。先确认项目locale、Godot版本和扩展实现。《盲盒男友》实际日语值来自OptimizedTranslation，时间轴字面量不是最终显示值。

## 容器与静态恢复

PE内嵌PCK与独立PCK都用GDPC头、版本、长度及尾部闭合确定起点。PCK v2目录按flags解释file_base，逐成员验证offset/size/MD5，不能总加PE或PCK起点。GDRE Tools静态恢复到新目录，核对日志和失败项，不执行恢复项目。

OptimizedTranslation按hash_table/bucket_table/strings恢复键值，匹配版本的Smaz解压；空值、缺键、非空未消费分别统计，不按NUL池顺序输出。

## 时间轴、点击和额外载体

Text/ID/text、Choice/ID/text、Character/ID/name按唯一ID关联；选择条件不混入文案。检查DialogicTextEvent的[n]/[n+]、additional、替换/追加及advance等待，不把物理行视为点击。《盲盒男友》各Text仅一段且additional=false，不能虚构累计页。

名札取人物翻译字段；prefix/suffix、匿名与默认变量分别跟踪。BBCode字号不改文字，没有handler的星号保留字面。字幕show_caption按语言分支取值；聊天副本按同次显示与正文ID关联，不按同文删除独立剧情。

## 覆盖与边界

本作3325条Text+73条Choice+3条独有字幕与3401行闭合，并核对所有非空翻译项用途。菜单表在完整汉化需另收；人物资料页可能是图片。GDRE Tools外部取得，提取器不自动具备PCK/翻译资源写回或运行证据。

## PCK 目录字段与恢复命令

Godot 导出可带独立 PCK，也可在 PE 尾部嵌入包。结合 `GDPC` 头、包版本、声明长度与尾部标记确定真实起点，不只扫描魔数。
PCK v2 目录含路径、偏移、大小、MD5 及标志；按包头 flags 判断偏移是否相对 `file_base`，不能始终以 PE 起点或 PCK 起点相加。核对目录消费、名称唯一、成员范围与所取成员 MD5。
加密目录或成员应按对应构建处理，不把解密失败当无文字。

GDRE Tools 可用 `--headless --recover=<导出程序或包> --output=<全新临时目录>` 静态恢复 GDScript 和二进制资源；这不需要启动游戏或运行恢复后的项目。
按正文依赖选择 `--include`，检查恢复日志、失败项及源资源覆盖，不能仅看退出码。翻译资源可用 `--bin-to-txt=<文件>` 转为可读资源后解析。
恢复代码用于核对 Text、Choice、变量、姓名和自定义组件的实际显示处理，不执行剧情命令。

## 日语翻译资源

先确认项目的实际 locale、原始语言和翻译启用状态。源时间轴字面量与运行时翻译值可能不同；以当前语言查表后的显示字段为准。
`OptimizedTranslation` 的 `hash_table`、`bucket_table` 与 `strings` 组成哈希查找表，字符串可用 Smaz 压缩；不能对字符串池直接按 NUL 拆分后当成有序翻译。
按当前 Godot 版本实现复现哈希、碰撞桶与解压，核对长度、键命中和非空未消费项。找不到键与键值为空是不同情况。

Dialogic 常见字段为 `Text/<ID>/text`、`Choice/<ID>/text`、`Character/<ID>/name`；仍以游戏实际扩展实现为准。
按时间轴唯一 ID 关联正文与选项，条件表达式不混入选项文字；标签、跳转 ID 不当正文。核对人物显示名、prefix/suffix、匿名值与默认变量，不从角色文件名、语音或立绘猜名。

## 点击与附加显示

时间轴物理行和 Text 事件不天然等于一次点击。检查当前 DialogicTextEvent 对 `[n]`、`[n+]` 的分段、additional 参数、文本替换／追加与 advance 等待；有同页追加时依照点击段与整页规则处理。
BBCode、变量、富文本及字号按实际处理解释，去样式保留基字；没有对应 handler 的星号等字面符号按原文保留。

自定义组件可在普通 Text／Choice 之外显示正文，例如 `WidgetPlayer.show_caption` 和聊天气泡。
字幕按实际语言分支取独有叙事，按图层及等待确定屏幕顺序；聊天逐条对照正式正文，区分独有消息、同次显示副本与加引述的正文。
联系人栏、时间、既读状态及图库菜单不因有文字就自动属于剧情。图片资料或音频评论按任务媒体范围处理，不推定为可解析文本。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `ikekan_dialogic_extract.py`：在技能目录运行 `python -B scripts/materials/find.py ikekan_dialogic_extract.py --kind source`。

- `godot_translation.py`：在技能目录运行 `python -B scripts/materials/find.py godot_translation.py --kind source`。

- [盲盒男友：凭感觉选男友，盲猜他会不会变帅：材料检索](../../scripts/materials/index.md)。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。
