# SMILE GAME BUILDER：SGBDAT、YUKAR与显示分页

资料层级：运行时引擎及资源/记录格式。

## 包层、记录版本和消费者一起核对

SGBDAT包装、YUKAR记录与同版Yukar.Common/Engine读取链共同判型。媒体包内较老资源目录可为v7/v8，不代表旧事件解析兼容；事件同为v9也可能有不同尾布局。

## 两层置换与记录

sgbpack先按16字节置换/位置减法还原ZIP，SGR/字体成员再用另一组置换。不能把外层变换重复用在成员上；标准ZIP目录与CRC独立验证。YUKAR记录有i32载荷长、i16类型；脚本GUID、BinaryReader UTF-8七位长度串、触发器、命令数及尾部逐字段消费。

二位打包参数类型跨字延续时按原插入顺序拼接，不是普通向后append；GUID用.NET混合端序。事件页长度与脚本GUID引用连接事件，而非按空名字或文字内容判断用途。

## 同为v9的已证差异

Memorial的Event.load在模板GUID/字符串后结束；较新构建还读i32 defaultDirection。必须由同版读取器选event_direction，不能跳过尾字节假通过。Memorial历史核对同版common.dll，669脚本、12841命令和289事件字段逐项一致，说明这是该输入的独立读取证据，不是所有SGB版本运行保证。

## 显示来源和三行分页

MESSAGE29、DIALOGUE43、CHOICES30等从实际分派取文；TELOP/SPTEXT可为叙事，也可为界面。名字来自英雄初始化和当前SPTEXT精灵槽，多个槽覆盖/隐藏分开跟踪。

早版SplitStringInnerWidth和较新版wordWrap→splitByLines(3)不同；连续空行占页容量，末字符宽度特例和禁则也需按原函数重现。Memorial历史曾用用户已启动游戏验证五显示行分3+2替换页，不能把原消息串整体输出为一点击。

## 验证和写回

分别对包CRC、记录游标、参数、事件页引用、所有文字命令用途、显示分页与字体几何验收。译文写回还需保持GUID、类型位和载荷长度；只读提取器不证明游戏资源重编译。

## 格式定位

适用于已核对的 `SGBDAT 00 01` 包装、`YUKAR` v9 剧本与事件记录，以及 `Yukar.Common` / `Yukar.Engine` / `SharpKmyBase` 读取链。附带素材包可混有 v7/v8 的资源目录，须确认其记录类型；不将目录版本支持推广到旧版事件。相同工具名称不保证其他构建的包层或显示规则一致。作品摘要、范围及例外留在解析报告。

## 包层

`data.sgbpack` 是位置减法混淆的 ZIP，前八字节被版本签名替换。`ScrambledFileStream.generateCodes` 先初始化 `codes[i]=i`，依次交换 `i` 与 `(7*i+1)%16`。偏移八之后：`plain[pos]=(stored[pos]-codes[pos%16]*(pos%16))&255`。前八字节恢复为 `50 4B 03 04 14 00 00 00`，再使用标准 ZIP 目录及 CRC 读取成员。

本变体的 SGR 与字体成员另经 `StdResourceServer.CheckData(false)` 解码：交换索引改为 `(13*i+1)%16`，减法按成员内偏移从零开始。读取器中 `CheckData(true)` 是另一置换，不能混用。媒体不为判型全面导出；工具默认只取 SGR，可按需加字体。

## 记录与参数

SGR 开头为五字节 `YUKAR`，后接重复的 `i32 payloadLength + i16 type + payload`。首记录 type=1 的载荷提供 `i16 version` 及系统数据。v9 的常见正文链为事件 `0x0700` 与脚本 `0x0710`；地图 `0x0300` 和英雄 `0x0200` 提供配置与姓名线索。

脚本载荷：`GUID(16) + BinaryReader UTF-8 string + i32 trigger + i32 commandCount + commands + bool ignoreHeight + bool expandArea`。字符串采用 .NET BinaryReader 的七位变长字节长度，不是 UTF-16 字符计数。

命令：`i32 opcode + i32 indent + packedTypes + typedPayloads`。类型以二位打包，1=整数、2=GUID、3=UTF-8 字符串；0 为读取器忽略的填充。第十五位的高位延续标志要求再读类型字，新字按原处理的插入顺序接到前部，不能当简单后追加数组。GUID 采用 .NET 的混合端序。逐命令、逐脚本核对游标，必要时用同版 `common.dll` 的 `Script.load/Command.load` 独立比较操作码与参数。

事件载荷中的事件页由 `i32 length + sheetPayload` 自定界；页包含条件、可见页名、图像与行为字段、脚本 GUID 及运动限制。通过该引用关联事件与脚本，不按空脚本名或文字外观分类。

事件页后为模板 GUID 与模板字符串。已核对构建有两种尾布局：早版到此结束，较新版另读 `i32 defaultDirection`。两者都可标 v9，须依据本版 `Event.load` 选择 `parse_archive(event_direction=...)`，不凭版本号或自动忽略尾字节。

## 文本与显示

已核对分派 `MESSAGE=29`、`CHOICES=30`、`DIALOGUE=43`、`TELOP=44`、`SPTEXT=26`。消息与 DIALOGUE 需追踪真正提交的参数；选择依据首个组计数；TELOP、SPTEXT 按用途区分叙事、提示及系统界面，不按 opcode 一律收排。

`GameMain.replaceForFormat` 先处理姓名、变量和其他动态宏；`MessageEntry.separateByCommands` 再处理样式、等待和换行。姓名宏如 `\h[000]` 须根据英雄表默认名或既有策略求值。可见姓名也可能已经是消息首行，合并时保留，不重复添加名札。

独立 SPTEXT 可用于可见名札，也可用于鉴赏页码；按参数位置、事件用途与显示调用分类。同一名札位置可能交替使用多个精灵槽，须逐槽追踪 SPTEXT 覆盖、SPPICTURE 替换和 SPHIDE，不能固定读取一个槽或因其他槽隐藏而清掉名字。条件与选项分支影响显示状态时，沿分支合流核对说话人。`\z[...]` 为字号比例；名字右侧以较小字号直接显示的读音仍是可见文字，不套用注音基底策略删除。

已核对的较新版通过 `MessageWindow.PushMessage → prepareEntry → wordWrap → splitByLines(3)` 将折行后的消息按三行分为替换页；早版通过 `PushMessage → SplitStringInnerWidth` 折行后，每三行直接装入消息队列。两类宽度均为 `720-2*(window.left+8)`，边距取生效消息窗资源，字号取实际 GraphicsCore 初始化及样式比例；不能只用源 CRLF 或估算字数分组。

早版 `SplitStringInnerWidth` 在 `remaining.Length <= cursor` 时直接加入剩余整行，先于最后字符宽度检查，因此只有末字超宽的行可能原样接纳；其行首避让只检查 `、。`。先按本版函数核对溢出候选，不套用较新版禁则或通用逐字贪心折行。已确认自动折行不会改变页文本时，可复用源显示行拼接。

源中连续空行可以占用三行页容量。纯空白页不生成输出行；同页排版换行合并。消息内 `\!` 等等待控制会影响点击段，需另按实际处理确认。单作没有等待控制且容量已核实时，不必构造双版。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `sgb.py`：在技能目录运行 `python -B scripts/materials/find.py sgb.py --kind source`。

- `lovelydoll_memorial_extract.py`：在技能目录运行 `python -B scripts/materials/find.py lovelydoll_memorial_extract.py --kind source`。

- [Lovelydoll Wildmachine -Memorial-：材料检索](../../scripts/materials/index.md)。

- [Lovelydoll Wildmachine ver1.6：材料检索](../../scripts/materials/index.md)。

- [Bubblydoll Wildmachine：材料检索](../../scripts/materials/index.md)。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。
