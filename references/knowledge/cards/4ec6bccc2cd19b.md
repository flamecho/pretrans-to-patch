# Under the Moon

结构卡 `4ec6bccc2cd19b` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索： PC.
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| BGM | 为 BGM、图库/回想、标题、菜单、演出与流程辅助脚本，按系统/资源范围排除 | 来源未说明 | 尚未独立确定 | 历史阅读预设分类；完整补丁范围须另行清点 | 21 |
| Bgm.arc | 为音频或图像资源 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 21 |
| edA.dat | 按默认媒体范围排除，不做 OCR 或媒体转录 | 来源未说明 | 尚未独立确定 | 历史阅读预设分类；完整补丁范围须另行清点 | 21 |
| 构建专用宽度包含 0x01 | 6、0x18=7、0x1F=6、0x3A=7、0x40=1、0x58=6、0x97=1、0xE1=1、0xF4=6 | 来源未说明 | 0x01, 0x18, 0x1F, 0x3A, 0x40, 0x58, 0x97, 0xE1, 0xF4 | 历史静态声明；当前输入未复验 | 27 |
| 0x5F | 为无前缀 NUL 结尾资源串 | NUL | 0x5F | 历史静态声明；当前输入未复验 | 27 |
| \n | 为框内排版换行合并，共 14,072 处 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 27 |
| T07_10 | 由静态数据唯一确定 | 来源未说明 | 0xF6 | 历史静态声明；当前输入未复验 | 29 |
| check_text.py 品检 PASS | 主角名命中 7,215 行，最长 72 宽、中位 21 宽 | 7,215 行 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 35 |

## 已记录的结构观察

资源标识：

- `Rio.arc` — coverage, input, structure, verification; 来源行 21, 25.
- `Bgm.arc` — coverage, input, structure, verification; 来源行 21.
- `Voice.arc` — coverage, input, structure, verification; 来源行 21.
- `Chip*.arc` — coverage, input, structure, verification; 来源行 21.
- `edA.dat` — coverage, input, structure, verification; 来源行 21.
- `edB.dat` — coverage, input, structure, verification; 来源行 21.
- `op.dat` — coverage, input, structure, verification; 来源行 21.

报告中记载的工具文件名：

- `check_text.py` — coverage, fonts, names, structure, verification; 来源行 35.
- `utmoon_extract.py` — 来源提及，尚未分类; 来源行 43.

格式与编码词元：

- `UTF-8` — structure; 来源行 12.
- `NUL` — coverage, display, names, structure; 来源行 27.
- `CP932` — coverage, display, failure, fonts, names, structure, verification; 来源行 33, 35.

语法控制线索：

- `\n` — coverage, display, names, structure; 来源行 27.

自动归一的关系候选：

- 源姓名/宏标签线索: `アーシェ`；来源行 5; 须与当前源资源及处理函数核对。
- text-encoding: `UTF-8`；来源行 12; 须与当前源资源及处理函数核对。
- text-encoding: `CP932`；来源行 33, 35; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=4, display=2, failure=1, fonts=1, input=3, names=4, structure=8, verification=4.

历史能力标签： reading-export-reported, full-instruction-consumption-claimed, runtime-explicitly-unverified, failure-or-partial, static-or-synthetic-only. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

只有格式或其他层声明；运行时未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | AdvHD（报告声明的运行时名称） | 对照参考 | `document` / 4 |
| 脚本/字库/数据格式 | WSC 字节码 | 对照参考 | `document` / 4 |
| 压缩/变换 | 逐字节 rotl6 变换 | 报告声明 | `section-23` / 25 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `0x5F` | 角色关系 | 无前缀 NUL 结尾资源串 | 27 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-bf3df2f13c48edaa-439b4cf1` | `utmoon_extract.py` | 参数：--iso, --arc, --out |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

