# いざ、出陣！恋戦

结构卡 `b840adecb26ac4` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索（尚未区分游戏、补丁和工具）： v1.02.

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 主角名 | 華（御柳 華 / vndb c44401，Nameable） | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 9 |
| CN 方向不适用） | 本作仅日文单语，按单列输出，不需 X_全文本_双版对照.txt | 来源未说明 | 尚未独立确定 | title/build-specific observed value | 10 |
| offset | 为 INSTALL.BIN 内绝对偏移） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 25 |
| JSON | 为 INSTALL.BIN 内绝对偏移） | 来源未说明 | 尚未独立确定 | field meaning unresolved | 25 |
| config 成员 | 裸 PSB，不套 MDF（text/helptext/init… 头部即 PSB\0\x02 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 37 |
| 一次点击 = 一行（L0 判据：引擎原生块边界） | scenes[].texts[] 每项即一次 [message] 点击（引擎为每项下发 msgwin 绘制＋vlstart/vlstop 语音区间），框内 \n（软换行）合并 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 45 |
| selectb | 按 eval 顺序 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 45 |
| 记录数 25,352 ＋ 选项 522 | 25,874 = 成品行数（差 0） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 50 |
| 选项 | 条目级 selects[].text（一行一条，按序，接在该条目正文之后） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 51 |
| 自动分支剔除 109 条 | 章間 这类整组同文（eval="f.game_route==20/21" 或单条无 eval）非玩家可见选项 | 109 条 | 尚未独立确定 | 历史阅读预设分类；完整补丁范围须另行清点 | 51 |
| 用語辞典 | 本作无 | 来源未说明 | 尚未独立确定 | title/build-specific observed value | 54 |
| 全 INSTALL.BIN.decrypt 按 UTF-8 / cp932 / UTF-16LE 三编码搜 用語/辞典/辞書/用語集 | 0 命中 | UTF-8, cp932, UTF-16LE | 尚未独立确定 | 历史静态声明；当前输入未复验 | 54 |
| 主角名 inline | $playerName | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 61 |
| 唯一宏 | $playerName | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 66 |

## 已记录的结构观察

资源标识：

- `INSTALL.BIN` — input, structure; 来源行 12, 25, 101.
- `fileinfo.psb` — structure; 来源行 16, 25, 35, 101, 110.
- `voice_body.bin` — 来源提及，尚未分类; 来源行 17, 38.
- `EBOOT.BIN` — 来源提及，尚未分类; 来源行 19, 24, 101.
- `BOOT.BIN` — 来源提及，尚未分类; 来源行 23.
- `config_body.bin` — 来源提及，尚未分类; 来源行 29.
- `config_info.psb` — 来源提及，尚未分类; 来源行 29, 35.
- `scenario_body.bin` — 来源提及，尚未分类; 来源行 30, 111, 112.
- `scenario_info.psb` — display; 来源行 30, 35, 42, 111, 112.
- `script_body.bin` — 来源提及，尚未分类; 来源行 31.
- `script_info.psb` — 来源提及，尚未分类; 来源行 31.
- `txt.scn` — 来源提及，尚未分类; 来源行 36.
- `scenelist.scn` — 来源提及，尚未分类; 来源行 36.
- `image_body.bin` — 来源提及，尚未分类; 来源行 38.
- `test.ks` — coverage, display, input, verification; 来源行 42, 48, 53, 126.
- `*.iso` — 来源提及，尚未分类; 来源行 101.
- `PsbDecompile.exe` — 来源提及，尚未分类; 来源行 110, 112.
- `*.psb` — 来源提及，尚未分类; 来源行 115.
- `*.json` — 来源提及，尚未分类; 来源行 115.

报告中记载的工具文件名：

- `iza2_unpack.py` — 来源提及，尚未分类; 来源行 6, 115.
- `btf_mdf.py` — 来源提及，尚未分类; 来源行 6, 110.
- `check_text.py` — verification; 来源行 69, 88, 119.
- `iza2e_build.py` — verification; 来源行 116.

格式与编码词元：

- `ISO9660` — 来源提及，尚未分类; 来源行 15.
- `ELF` — 来源提及，尚未分类; 来源行 19, 23, 24, 103.
- `zlib` — structure; 来源行 37.
- `UTF-8` — verification; 来源行 67.

语法控制线索：

- `\n` — coverage, display; 来源行 45, 66.
- `\r` — display; 来源行 66.

自动归一的关系候选：

- text-encoding: `UTF-8`；来源行 54, 67; 须与当前源资源及处理函数核对。
- text-encoding: `cp932`；来源行 54; 须与当前源资源及处理函数核对。
- text-encoding: `UTF-16LE`；来源行 54; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=12, display=3, failure=2, input=3, names=6, structure=8, verification=10.

历史能力标签： reading-export-reported, failure-or-partial. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

存在作用域受限的运行时声明。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | M2 ADVENGINE | 报告声明 | `section-1` / 6 |
| 剧情子系统 | M2 资源处理层（需另证剧情运行时） | 报告声明 | `section-1` / 6 |
| 脚本/字库/数据格式 | PSB / MPSB 类型化资源 | 报告声明 | `section-1` / 6 |
| 平台封装 | ISO9660 / 光盘扇区 | 结构段提及 | `section-12` / 15 |
| 脚本/字库/数据格式 | PSB / MPSB 类型化资源 | 结构段提及 | `section-12` / 16 |
| 平台封装 | Vita PFS / PKG / SELF | 结构段提及 | `section-12` / 19 |
| 脚本/字库/数据格式 | PSB / MPSB 类型化资源 | 报告声明 | `section-40` / 40 |
| 脚本/字库/数据格式 | PSB / MPSB 类型化资源 | 结构段提及 | `section-96` / 101 |
| 平台封装 | Vita PFS / PKG / SELF | 结构段提及 | `section-96` / 101 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-0cbdafc317eadc3d-2d39cb1d` | `btf_mdf.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-44a191a58cb114a8-066cf761` | `iza2_unpack.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[m2-psb.md](../../formats/m2-psb.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

