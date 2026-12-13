# ゴシックマーダー -運命を変えるアドベンチャー-

结构卡 `028f5eebb2cbf5` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索： NS.
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 检查了其余 ADV 表 | 角色表注释是立绘状态说明，物件与地图表主要是资源引用 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 20 |
| orange_adv_extract | 由 orange_adv_extract.py --moji-entries 20 --include-ascii 提取 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 21 |
| 0x10 | 为 0x10 + u8 长度 + 载荷 | u8 | 0x10 | 历史静态声明；当前输入未复验 | 21 |
| ASCII | 必须来自本作 moji.tbl | 来源未说明 | 尚未独立确定 | title/build-specific observed value; ordering/interpretation constraint reported | 21 |
| allow | 为脚本/参数而豁免 | 12 条 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 29 |

## 已记录的结构观察

资源标识：

- `moji.tbl` — input, structure; 来源行 14, 21.
- `01-01.bin` — input, verification; 来源行 15.
- `05-07.bin` — input, verification; 来源行 15.
- `diagram_info_ch*.json` — 来源提及，尚未分类; 来源行 19.
- `bp_info_goth.json` — coverage, structure, verification; 来源行 20.
- `pass01.bin` — coverage, structure, verification; 来源行 20.

报告中记载的工具文件名：

- `nsp_nca_romfs.py` — input, structure; 来源行 21.
- `orange_adv_extract.py` — input, structure; 来源行 21.
- `check_text.py` — failure, structure; 来源行 29.

格式与编码词元：

- `IL2CPP` — 来源提及，尚未分类; 来源行 4.
- `Unity` — 来源提及，尚未分类; 来源行 4.
- `NSP` — input, structure; 来源行 13, 21.
- `RomFS` — input, structure, verification; 来源行 14, 15, 21.
- `NCA` — input, structure; 来源行 21.
- `UTF-8` — verification; 来源行 28.

自动归一的关系候选：

- text-encoding: `UTF-8`；来源行 28; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=2, display=2, failure=2, input=4, structure=7, verification=3.

历史能力标签： reading-export-reported. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

存在作用域受限的运行时声明。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | Unity | 报告声明 | `document` / 4 |
| 剧情子系统 | Orange ADV / AdvGame 剧情层 | 报告声明 | `document` / 4 |
| 平台封装 | Switch NCA / RomFS / BKTR | 报告声明 | `section-11` / 14 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `pass01.bin` | 角色关系 | 53 字节 | 20 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-0ed93495cf2d549a-4fe68dd7` | `orange_adv_extract.py` | 参数：romfs, output, --audit-dir, --moji-entries, --merge-adjacent-text, --include-ascii, --expected-scripts |
| `source-extraction-history-f86653d41e84cf5b-ae813a8b` | `nsp_nca_romfs.py` | 参数：nsp, --list, --out, --filter |
| `source-project-tools-1238380f5b94a10c` | `sources/imports/nsp_nca_romfs.py` | 参数：nsp, --list, --out, --filter |
| `source-project-tools-91b26ade228f0bc8` | `sources/imports/nsp_nca_romfs.py` | 参数：nsp, --list, --out, --filter |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[orange-adv.md](../../formats/orange-adv.md)、[unity.md](../../formats/unity.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

