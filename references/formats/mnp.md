# MNP：ARC!/MMA 资源与行式剧情

MNP是《KoiGIG ～DEVIL×ANGEL～》报告记载的运行时家族；ARC!/MMA是容器，内部 `sn_*` 是CP932文本命令。归档算法、文件名表和剧情显示规则分别验证，不能从单一 `.mma` 后缀推定兼容。

## 索引与名字表

已证36字节头包含 `ARC!`、index_offset、entry_size、version和count。当前例 index_offset为24h、entry_size为14h，每条五个u32：offset、原长、存储长、HeaderSize和Flags。

该目录本身没有名字。entry[0]解码后是CP932逐行名字清单，先验证它的条数、索引对应和非媒体用途，再赋给各条目；不要用自动编号覆盖原身份。

安装清单可以排除与运行无关的打包残留，但应保存证据。某个源旁边的data11.dat不在当前setup.lst中，不代表所有同名文件都可忽略。

## 标志分流与解压

匹配Flags低位决定载荷路径：

- `(Flags & 6)==4`：跳过HeaderSize后，按来源输入执行循环XOR与ROR8(byte,3)。
- `(Flags & 6)==6`：先循环XOR，再读带标记的LZSS。控制位MSB优先；1为大端16位回指，`len=(token&1F)+3`、`dist=(token>>5)+1`，0为经ROL8(byte,5)恢复的字面量。

输入参数由对应加载器/方案取得，不随手册附带。HeaderSize与变换范围不可从另一个Flags分支复制。回指允许重叠，逐字节复制并检查距离、原长和流末尾。

## 文本命令与动态值

脚本按CRLF物理行存储，但正文由命令语法界定。`label:put "…"`中的label是跳转身份；`put`显示内容，`site`可显示场景标题，`item`加目标配合select构成选择，`nameinput`显示姓名输入提示。

字符串中的 `\v(…)`、`\c(…)`、`\np(N)` 分别关联声音、人物和名札索引；保留参数，不混为正文。`\var(nameN)`需从SystemInfo及当前控制流取值，可能有姓、名、艺名或组合形式，不固定只有两个槽。

`\n`是已证排版，`\nowait/\w`的等待/演出语义与消息提交分开。旧报告以put作为一击一行；迁移时仍应确认当前打印器的等待和替换行为。

## 场景与界面范围

EntryPoint、CharConfig和 `go *file.*label` 联合提供起点、路线及跨脚本目标。BAD END是独立脚本但不因文件名排除；互斥分支不拼成同一页。

SystemInfo的instruction部分是汇编器说明，不等于玩家可见文字；同一资源内的Message、Nameplate及输入提示又可能上屏。图像式CG/音乐标题与文字字段分开，不从归档名猜用途。

## 工具与验证

在[材料检索](../../scripts/materials/index.md)找 `koigig_extract.py`、`ARC!`或材料 `4992ec9ad980a7`。历史接口接受已安装资源目录和输出TXT；独立副本保留输入配置与同源依赖。第三方容器实现按[依赖说明](../dependencies.md)取得，不附带它们的源代码或方案数据。

验证全部目录、名字表、Flags分支、解压/原样成员、静态命令消费、跳转存在和所有显示字段。没有MMA重新编码、脚本往返及运行加载证据时，不把导出能力描述成补丁写回。
