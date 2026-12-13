# StarrySky_WinterStories

结构卡 `54b4f1aedbd26e` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索： PSV.
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 交付 | 成品 0 行（文本载体已定位并证实为真，但容器记录结构未破 | 0 行 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 6 |
| 校验 | bg.cpk 偏移 0x23c38800 / 0x319f3000 等高位条目头部一致（10 00 00 00 e0 ce 0a 00） | 来源未说明 | 0x23c38800, 0x319f3000 | 历史静态声明；当前输入未复验 | 33 |
| 与本项目 Summer（PCSG00916）"第二签名块 Crypto Engine failed"不同 | Winter 这份不存在该问题 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 34 |
| %N | 引擎换行标记 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 60 |
| 编码 | Shift-JIS（不是 UTF-8 | UTF-8 | 尚未独立确定 | ordering/interpretation constraint reported | 64 |
| ELF | 是 UTF-8） | UTF-8 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 64 |
| 头部 | 70 68 7F 00 7F 90 33 00 00 B0 F2 03 …（2.6 MB 全域高熵，zlib 压缩率 0.95–0.97，无 CRILAYLA/JPEG/CPK 类魔数） | 00 B | 尚未独立确定 | 历史静态声明；当前输入未复验 | 65 |
| 文本与二进制逐段交错 | 文本连续段最长约 12 字节（≈6 字），段间夹 1–9 字节非文本 | 12 字节, 6 字, 9 字节 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 66 |
| ID | 不是纯文本池，而是"场景数据（含 ID 表/参数）＋ 内嵌 SJIS 台词"的复合体 | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 69 |
| 记录/控制码语法未定 | 0x3F、0xFF 等插入字节的语义（长度前缀？属性？命令？）无法确定 | 来源未说明 | 0x3F, 0xFF | field meaning unresolved | 73 |
| 1. 静态定位解压/解析例程 | eboot.elf 里 sn.bin 字样位于 0x810a0134（文件偏移 0xa0214） | 来源未说明 | 0x810a0134, 0xa0214 | 历史静态声明；当前输入未复验 | 95 |
| sys | 是否为压缩后的场景数据 | 来源未说明 | 尚未独立确定 | field meaning unresolved | 100 |

## 已记录的结构观察

资源标识：

- `work.bin` — display; 来源行 26.
- `psvpfsparser_skip.exe` — 来源提及，尚未分类; 来源行 27, 110, 137.
- `bg.cpk` — structure, verification; 来源行 32, 33, 42, 88.
- `bgm.cpk` — 来源提及，尚未分类; 来源行 32, 43.
- `bgs.cpk` — 来源提及，尚未分类; 来源行 32, 44.
- `se.cpk` — 来源提及，尚未分类; 来源行 32, 45.
- `sys.cpk` — coverage; 来源行 32, 50, 88, 100.
- `sn.bin` — input, structure; 来源行 32, 48, 52, 93, 95, 98.
- `vo.cpk` — 来源提及，尚未分类; 来源行 32, 46.
- `eboot.elf` — coverage, input, structure; 来源行 59, 95.

报告中记载的工具文件名：

- `psvskip_patch.py` — failure, input; 来源行 30, 136.
- `self2elf.py` — 来源提及，尚未分类; 来源行 36, 118.
- `cpk.py` — 来源提及，尚未分类; 来源行 123.
- `probe.py` — 来源提及，尚未分类; 来源行 124.

格式与编码词元：

- `CPK` — coverage, structure, verification; 来源行 32, 33, 42, 43, 44, 45, 46, 50, 65, 88, 100.
- `UTF-8` — coverage; 来源行 42, 59, 64.
- `CRILAYLA` — structure; 来源行 42, 65.
- `ELF` — coverage, input, structure; 来源行 59, 64, 95, 116.
- `Shift-JIS` — coverage; 来源行 64.
- `zlib` — structure; 来源行 65, 82.
- `MSB` — failure, structure; 来源行 81, 83.
- `LSB` — failure, structure; 来源行 81, 83.
- `DEFLATE` — structure; 来源行 82.
- `LZSS` — failure, structure; 来源行 83.

语法控制线索：

- `@UTF` — 来源提及，尚未分类; 来源行 42.

自动归一的关系候选：

- text-encoding: `UTF-8`；来源行 59, 64; 须与当前源资源及处理函数核对。
- text-encoding: `Shift-JIS`；来源行 64; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=3, display=5, failure=7, fonts=2, input=15, structure=24, verification=2.

历史能力标签： failure-or-partial, static-or-synthetic-only. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

只有格式或其他层声明；运行时未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 容器 | Artemis PF / PFS | 报告声明 | `section-1` / 5 |
| 容器 | CRI CPK | 报告声明 | `section-23` / 33 |
| 容器 | Artemis PF / PFS | 否定/排除 | `section-23` / 35 |
| 容器 | CRI CPK | 报告声明 | `section-52` / 65 |
| 压缩/变换 | CRILAYLA | 报告声明 | `section-52` / 65 |
| 平台封装 | Vita PFS / PKG / SELF | 结构段提及 | `section-102` / 118 |
| 容器 | CRI CPK | 结构段提及 | `section-102` / 123 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `0xFF` | 角色关系 | marker 的 4 种 12bit offset/4bit len 变体 | 84 |
| `0xFF` | 字段关系 | 1 字节待丢弃／0xFF+k 字节 token（k=1..4） | 85 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-437095d5d0ebfb61-39489e37` | `cpk.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-a50c71892c0b7b3d-dff35500` | `psvskip_patch.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-30212a263b09dd77` | `sources/adapters/cpk.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[artemis.md](../../formats/artemis.md)、[cri-archives.md](../../formats/cri-archives.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

