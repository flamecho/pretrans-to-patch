# 滄海天記

结构卡 `fa1bf3c2bccc5c` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| NCA 头部 XTS | key=header_key，sector tweak 用大端 AES_enc(k2, sector.to_bytes(16,'big'))，sectorSize=0x200 | 大端 | 0x200 | 历史静态声明；当前输入未复验 | 29 |
| NCA3 | 为 Fixed-Key/NPDM 签名） | 来源未说明 | 0x200, 0x000 | 历史静态声明；当前输入未复验 | 30 |
| 计数器 | reverse(段头 8B CTR) ‖ BE64(绝对偏移>>4)，逐 16B 递增 | 8B, 16B | 尚未独立确定 | 历史静态声明；当前输入未复验 | 33 |
| Header | schema: (11B): "pf8"(3) + u32 index_size + u32 file_count; tuple: Header(11B): "pf8"(3) + u32 index_size + u32 file_count | 11B, u32 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 43 |
| Entries | schema: Entries : 每条 { u32 namelen, name, u32 sep(=0), u32 offset, u32 size } | u32 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 44 |
| size_count | schema: 之后 : u32 size_count(N+1) + N*8 偏移表 + 8B pad + u32 index_end | u32, 8B | 尚未独立确定 | 历史静态声明；当前输入未复验 | 45 |
| 加密 | key = SHA1(file[0x07 : 0x07+index_size])（20B） | 20B | 0x07 | 历史静态声明；当前输入未复验 | 47 |
| 一次点击 | 一个含 text 的 block = 一行 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 75 |
| rt2 | 框内换行(合并)、ruby/exfont/name=标记(剔) | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 75 |
| 说明 | 章标题（savetitle，18 条）为存档槽位元数据、非点击出现文本 | 18 条 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 90 |

## 已记录的结构观察

资源标识：

- `list_switch.tbl` — 来源提及，尚未分类; 来源行 5, 95.
- `scene*.ast` — coverage; 来源行 79.
- `game_dic.ast` — coverage; 来源行 80.
- `pack.ast` — coverage; 来源行 80.
- `brandlogo.ast` — coverage; 来源行 80.
- `gamestart.ast` — coverage; 来源行 80.
- `list_switch_ja.tbl` — coverage; 来源行 87.

报告中记载的工具文件名：

- `artemis_pfs_extract.py` — input; 来源行 121, 124.

格式与编码词元：

- `NSP` — 来源提及，尚未分类; 来源行 13.
- `PFS0` — 来源提及，尚未分类; 来源行 13, 17, 19.
- `NCA` — structure; 来源行 15, 16, 20, 21, 29, 30.
- `ExeFS` — 来源提及，尚未分类; 来源行 17.
- `RomFS` — input; 来源行 18, 24, 124.
- `UTF-8` — verification; 来源行 84.

自动归一的关系候选：

- record-alignment-bytes: `16`；来源行 33; 须与当前源资源及处理函数核对。
- text-encoding: `UTF-8`；来源行 84; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=7, display=3, input=7, names=5, structure=9, verification=4.

历史能力标签： reading-export-reported. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

存在作用域受限的运行时声明。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | Artemis | 报告声明 | `section-1` / 5 |
| 平台封装 | Switch NCA / RomFS / BKTR | 结构段提及 | `section-10` / 15 |
| 平台封装 | Switch NCA / RomFS / BKTR | 报告声明 | `section-28` / 29 |
| 容器 | Artemis PF / PFS | 结构段提及 | `section-39` / 43 |
| 容器 | Artemis PF / PFS | 报告声明 | `section-119` / 121 |
| 平台封装 | Switch NCA / RomFS / BKTR | 报告声明 | `section-119` / 121 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `XTS` | 字段关系 | key=header_key | 29 |
| `Entries` | 字段关系 | 每条 { u32 namelen, name, u32 sep(=0), u32 offset, u32 size } | 44 |
| `rt2` | 字段关系 | 框内换行(合并)、ruby/exfont/name=标记(剔) | 75 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-996e7aa64f21e18b-65bcbeec` | `artemis_pfs_extract.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[artemis.md](../../formats/artemis.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

