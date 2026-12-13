# 沉默的法则 CODE TYCOON

结构卡 `2bab6fccfb250e` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 与 OmegaVampire 案同一结论 | 纯静态不可行（该案已实证 Camellia 20 键 / 500+ zlib 偏移 / LZMA / bzip2 / 单字节 XOR 全败） | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 60 |

## 已记录的结构观察

资源标识：

- `omertaCT.exe` — coverage, failure, input; 来源行 4, 7, 15, 44, 52, 76, 77.
- `AlphaROMdiE.exe` — coverage, failure, input; 来源行 4, 76.
- `exec.dat` — coverage, failure, input, verification; 来源行 4, 6, 14, 22, 24, 36, 48, 56, 70, 77.
- `TYCOON.exe` — 来源提及，尚未分类; 来源行 14.
- `game.dat` — coverage; 来源行 14, 17, 66, 84.
- `voice.dat` — 来源提及，尚未分类; 来源行 15, 18, 46, 48, 68, 84.
- `cg.dat` — 来源提及，尚未分类; 来源行 15, 47, 67, 84.
- `maliesetup.dll` — failure, input, verification; 来源行 21, 56.
- `*.dat` — 来源提及，尚未分类; 来源行 21.
- `scene.csv` — coverage; 来源行 45.
- `cg.csv` — 来源提及，尚未分类; 来源行 47.
- `KarinCfg.exe` — failure, input, verification; 来源行 56.
- `sound.dat` — 来源提及，尚未分类; 来源行 68.
- `movie.dat` — 来源提及，尚未分类; 来源行 68.

报告中记载的工具文件名：

- `malie_extract.py` — 来源提及，尚未分类; 来源行 16, 17, 18, 22.
- `vn_memdump.py` — coverage, failure; 来源行 76.

格式与编码词元：

- `LIBP` — 来源提及，尚未分类; 来源行 17, 18, 21.
- `zlib` — failure, input, verification; 来源行 56, 59.

## 证据边界

各类事实行计数： coverage=5, failure=4, input=11, names=3, structure=1, verification=3.

历史能力标签： static-or-synthetic-only. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

当前无足够肯定声明，保持未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 容器 | LIBP / LIBU | 结构段提及 | `section-10` / 17 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-854b7b4aa59edc9b-d334ac4a` | `malie_extract.py` | 参数：input, --list, --extract, --text, --name |
| `source-project-tools-4ec852e1179a77ba` | `_archive/omega/malie_extract.py` | 参数：input, --list, --extract, --text, --name |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[malie.md](../../formats/malie.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

