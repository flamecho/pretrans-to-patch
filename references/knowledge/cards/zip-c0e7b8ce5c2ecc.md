# Blackish_House

结构卡 `zip-c0e7b8ce5c2ecc` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索（尚未区分游戏、补丁和工具）： v1.0.2.

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 状态 | 字库候选已构建，独立静态验收 PASS | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 3 |
| style | 为 Light／Regular／Medium | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 5 |
| globalgamemanagers | 包含 font70／material4／texture30，唯一 TMP_FontAsset 为 resources.assets PID70 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 9 |
| glyph | 不是位置参数 env.save(path) | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 12 |
| Medium | 为稀疏静态主面，通过 70/69 的 Medium/Regular 回退覆盖，避免改变原有回退行度量 | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 13 |
| FontStyle | 报告中的初始化/默认值： 0 | nul, 88..99 字 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 15 |
| UGUI | 指向 Unity 内置默认字体或 null | nul | 尚未独立确定 | 历史静态声明；当前输入未复验 | 15 |
| component_fonts | 指向各文件外部 resources.assets 61 Regular | 88..99 字 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 15 |
| 所有这类控件原 FontStyle | 0，字号 14/20/44 和原布局保留 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 15 |
| UGUI | 为优先读取 bytes(o.data)（非 None 时），再 patch 当前候选字节 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 16 |
| TMP | 由 resources.assets PID77 TMP_Settings 偏移100默认字体 PPtr(0,75)覆盖 | nul | 尚未独立确定 | 历史静态声明；当前输入未复验 | 17 |

## 提炼的方法经验

本节提炼可迁移的方法约束，与具体字段/指令合同分开，来源行号用于追证。

- Match the active font and texture consumer before changing layout; preserve its geometry and verify glyph coverage against the current resource set. Evidence line(s): 5.

## 已记录的结构观察

资源标识：

- `derived_name_acceptance.json` — fonts, structure, verification; 来源行 5.
- `source_fonts.json` — fonts, structure, verification; 来源行 5.
- `font_build_report.json` — fonts, structure, verification; 来源行 5, 11.
- `resources.assets` — coverage, display, fonts, input, structure, verification; 来源行 7, 9, 11, 15, 17, 29.
- `font_acceptance.json` — coverage, fonts, structure, verification; 来源行 7, 11.
- `resource_identity_acceptance.json` — fonts, verification; 来源行 9.
- `advances_30.json` — fonts, verification; 来源行 14.
- `component_font_evidence.json` — coverage, fonts, structure; 来源行 15.
- `native_layout_calls.json` — coverage, structure; 来源行 21.
- `native_method_map.json` — coverage, structure; 来源行 21.
- `textcore_accessor_evidence.json` — failure, fonts; 来源行 22.

报告中记载的工具文件名：

- `build_fonts.py` — failure, fonts, structure, verification; 来源行 12.
- `component_fonts.py` — coverage, fonts, structure; 来源行 15.
- `layout_native.py` — coverage, structure; 来源行 21.
- `verify_fonts.py` — display, input; 来源行 29.

格式与编码词元：

- `Unity` — coverage, fonts, structure; 来源行 15.

## 证据边界

各类事实行计数： coverage=4, display=2, failure=4, fonts=14, input=2, names=2, structure=8, verification=11.

历史能力标签： runtime-explicitly-unverified, static-or-synthetic-only. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

当前无足够肯定声明，保持未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 未判定 | 当前报告没有足够肯定分类依据 | 不推断 | 文档 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-project-tools-38a0710f53e45491` | `font_layout/component_fonts.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-445391198cd3e8c9` | `font_layout/verify_fonts.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-5a92e00528618289` | `build_fonts.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-5a99e615061e2fea` | `font_layout/build_fonts.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-726887e070e9fe90` | `font_layout/verify_fonts.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-948f28f91d78eea1` | `font_layout/component_fonts.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-96816bd654cdb789` | `build_fonts.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-d9f352a470dc3c4c` | `sources/build_fonts.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-db9ea45239da2346` | `font_layout/layout_native.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-de9f4883e5897e51` | `[NS-JP]猛獣使いと王子様_补译字体排版_20261205/本作工具快照/build_fonts.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-f0c1197ec1eaaf62` | `font_layout/build_fonts.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

