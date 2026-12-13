# Blackish_House

结构卡 `zip-650f007c8daee2` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索（尚未区分游戏、补丁和工具）： 0.1.5, 6000.3.1, v0.1.5, v1.0.2.

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 大小 | 89,874,238 字节（85.71 MiB） | 89,874,238 字节 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 8 |
| 换行 | semantic_review/evidence.json、semantic_review/overrides.jsonl | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 25 |
| 字体 | TMP 字体、七图集、五个内嵌 Font 和 19 个旧 UGUI 字体引用 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 27 |
| SideZ | 是内部字体名改为 SideZ WenKai 阶段的历史证明 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 29 |
| build_candidate | 必须改为未使用版本，拒绝覆盖旧目录 | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 34 |
| Japanese | 为空，缓存原字节保留，不能当作可丢尾部 | 来源未说明 | 尚未独立确定 | title/build-specific observed value; ordering/interpretation constraint reported | 42 |
| StringGrid | 为含表头所有单元格的 UTF-16 code unit 总数 | UTF-16 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 43 |
| obj.dat | 必须优先使用当前 obj.data，否则第二次字体指针修改会覆盖先前译文 | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 44 |
| NameText | 报告中的初始化/默认值： 雛 | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 45 |
| param | 报告中的初始化/默认值： Name | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 45 |
| HIN 的 NameText | 雛 是 Localize.csv 中通往 <param=Name> 的内部键，必须保留 | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 45 |
| PID4169 | 为 152 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 48 |

## 已记录的结构观察

资源标识：

- `release_acceptance.json` — 来源提及，尚未分类; 来源行 11.
- `source_inventory.json` — input; 来源行 17.
- `story_ledger_status.json` — 来源提及，尚未分类; 来源行 20.
- `story_final_status.json` — display, verification; 来源行 24.
- `evidence.json` — display, names; 来源行 25.
- `status.json` — coverage; 来源行 26.
- `native_evidence.json` — coverage; 来源行 26.
- `key_coverage.json` — coverage; 来源行 26.
- `font_build_report.json` — coverage, fonts, structure, verification; 来源行 27.
- `font_acceptance.json` — coverage, fonts, input, structure, verification; 来源行 27, 29, 36.
- `resources.assets` — 来源提及，尚未分类; 来源行 28.
- `derived_name_acceptance.json` — fonts; 来源行 29.
- `Localize.csv` — names; 来源行 45.
- `Video.csv` — failure, verification; 来源行 47.

报告中记载的工具文件名：

- `build_candidate.py` — coverage, failure, fonts, input, verification; 来源行 34.
- `verify_candidate.py` — coverage, input, structure; 来源行 35.
- `publish_release.py` — coverage, input, verification; 来源行 37.
- `component_fonts.py` — fonts, structure, verification; 来源行 44.

格式与编码词元：

- `IL2CPP` — input; 来源行 17.
- `Unity` — coverage, input, structure; 来源行 17, 35.
- `RomFS` — input; 来源行 17.
- `Utage` — input; 来源行 17.
- `UTF-8` — 来源提及，尚未分类; 来源行 50.

## 证据边界

各类事实行计数： coverage=6, display=2, failure=3, fonts=4, input=10, names=3, structure=11, verification=14.

历史能力标签： runtime-explicitly-unverified, static-or-synthetic-only, failure-or-partial. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

当前无足够肯定声明，保持未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 未判定 | 当前报告没有足够肯定分类依据 | 不推断 | 文档 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `StringGrid.text_length` | 角色关系 | 含表头所有单元格的 UTF-16 code unit 总数 | 43 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-project-tools-273cc699fe945cde` | `verify_candidate.py` | 保留停止屏障；须在副本适配，参数：stage |
| `source-project-tools-625e100763701e01` | `verify_candidate.py` | 保留停止屏障；须在副本适配，参数：stage |
| `source-project-tools-38a0710f53e45491` | `font_layout/component_fonts.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-4e51b197bd054c0f` | `build_candidate.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-64defc5e4f1c14c9` | `build_candidate.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-948f28f91d78eea1` | `font_layout/component_fonts.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

