# BLACK WOLVES SAGA v0.2.0 修复记录

结构卡 `23eb1c42dbecff` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索（尚未区分游戏、补丁和工具）： v0.1.0, v0.2.0.

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| UTF | 为 UTF-8，现增加 UTF-8 映射、将头部 +12 编码设为 1，同时保留旧键别名 | UTF-8 | +12 | 历史静态声明；当前输入未复验 | 9 |
| msgfont | 按原 1,032 字节调色板量化，原调色板及 footer 原样保留 | 1,032 字节 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 11 |
| 0xDCDC0 | default-name initialization field | 5 字 | 0xDCDC0 | 历史静态声明；当前输入未复验 | 17 |
| 0xDCDC0 | 为 56 | 来源未说明 | 0xDCDC0 | 历史静态声明；当前输入未复验 | 17 |
| msgfont | 为 (glyph_width + 5) × 56 / 37 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 17 |
| FFU | 按实际交付 FFU 字形宽度、默认姓名及控制码计算 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 17 |
| 0x4B2 | 承载整段及原生 #n，多余旧行命令改为 0x4B2 | 来源未说明 | 0x4B2 | 历史静态声明；当前输入未复验 | 19 |
| 49,338 段人工正文重排为 | 41,461 段一行、7,868 段两行、9 段三行 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 20 |
| 0x121220 | default-name initialization field | 52 条 | 0x121220 | 历史静态声明；当前输入未复验 | 21 |
| 0x121220 | 包含长句、标点和默认姓名的成品行，隔离执行真实 0x121220 排字函数 | 52 条 | 0x121220 | 历史静态声明；当前输入未复验 | 21 |
| FD | 为人工译库中的中文默认名 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 26 |
| DATABASE | 为本作显示文本改写 | 来源未说明 | 尚未独立确定 | title/build-specific observed value | 30 |
| 大小 | 18,753,632 字节 | 18,753,632 字节 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 39 |

## 提炼的方法经验

本节提炼可迁移的方法约束，与具体字段/指令合同分开，来源行号用于追证。

- Match the active font and texture consumer before changing layout; preserve its geometry and verify glyph coverage against the current resource set. Evidence line(s): 8.

## 已记录的结构观察

资源标识：

- `1100.DAT` — 来源提及，尚未分类; 来源行 29.
- `DATA.cpk` — input, structure, verification; 来源行 37.
- `SYSTEM.cpk` — input, structure, verification; 来源行 37.

报告中记载的工具文件名：

- `build_bws_repair.py` — verification; 来源行 42.
- `verify_bws_repair.py` — verification; 来源行 42.
- `install_bws_repair_eden.py` — verification; 来源行 42.

格式与编码词元：

- `UTF-8` — coverage, fonts, structure; 来源行 9.
- `CP932` — coverage, fonts, structure; 来源行 9.
- `CPK` — input, structure, verification; 来源行 37.

自动归一的关系候选：

- text-encoding: `CP932`；来源行 9; 须与当前源资源及处理函数核对。
- text-encoding: `UTF-8`；来源行 9; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=5, display=5, failure=5, fonts=10, input=7, names=8, structure=11, verification=13.

历史能力标签： runtime-explicitly-unverified, failure-or-partial, static-or-synthetic-only. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

只有格式或其他层声明；运行时未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 脚本/字库/数据格式 | UF / FU / FFU 字库（分别匹配布局） | 报告声明 | `section-5` / 7 |
| 脚本/字库/数据格式 | UF / FU / FFU 字库（分别匹配布局） | 报告声明 | `section-14` / 17 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-project-tools-a7dc9a8f52149ef3` | `build_bws_repair.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-e760b546c4b343b9` | `verify_bws_repair.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[stcm2l.md](../../formats/stcm2l.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

