# Re;quartz零度◆後日談ノベルゲーム

结构卡 `e0fd687b5d1bee` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 1. Rar5 SFX（Offset 298,496 / Solid / Recovery） | 内含 RJ315655 Re | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 23 |
| raid_afternovel.exe | 是 NW.js 应用，游戏数据以 zip 形式内嵌在 exe 尾部（EOCD 定位：zip 起点 = EOCD_abs − cd_size − cd_off = 46,351,872） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 25 |
| TyranoScript | 是 TyranoScript，但用自定义宏把文本包进文本框 | 来源未说明 | 尚未独立确定 | title/build-specific observed value; retain macro arguments; default expansion is a derived view | 41 |
| X 行 | 名札（名字印在文本框内，与正文同点击单元） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 48 |
| [p] | 页界（点击等待＋清屏） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 49 |
| [l] | 段界（点击等待，不清屏） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 50 |
| [r] | 框内换行（不点击） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 51 |
| 标准 TyranoScript kag.tag.js 语义佐证 | l/p 为点击等待、r 为框内换行（与 PSYCHIC ECLIPSE 复核过的引擎一致） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 55 |
| 多 layer 行 = 0 | 主线文本块内 grep layer="message1/chara" 全 0 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 60 |
| 一框多次点击 = 74 框 | 623 文本框中 74 个框内 [p]+[l] ≥ 2（max=3），即一框需多次点击读完 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 61 |
| 引擎路由 | ENGINES.mdNW.js ＋ TyranoScript（自定义宏包裹 tb_start_text）新行（与 PSYCHIC ECLIPSE 的 asar 变体并列，但本作是 NW.js 内嵌 zip ＋ 宏包裹，断框入口不同） | 来源未说明 | 尚未独立确定 | title/build-specific observed value; retain macro arguments; default expansion is a derived view | 125 |
| 13. 变更 | 去掉名札（2026-11-07 用户指令） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 146 |
| 用户追加指令去掉名札 | 所有 # 名札行（无论独立名窗还是内联名札 #（――極東か））一律剔除，仅保留正文文本 | 来源未说明 | 尚未独立确定 | 历史阅读预设分类；完整补丁范围须另行清点 | 148 |
| 影响 | 行数不变（791 行，名札原已内联不增行）／字节 67,939 | 791 行 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 150 |
| 复检 | 极東か 全源仅 1 处且为正文文本行 （――極東か）[p][r]（sceneALlo_00_01.ks:15），非名札，故保留 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 151 |
| check_text | 为软告警、不影响 PASS | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 151 |

## 已记录的结构观察

资源标识：

- `raid_afternovel.exe` — 来源提及，尚未分类; 来源行 24, 25, 34.
- `*.ks` — 来源提及，尚未分类; 来源行 25, 35, 84.
- `builder.ks` — 来源提及，尚未分类; 来源行 43.
- `config.ks` — coverage, display; 来源行 60, 82.
- `first.ks` — coverage; 来源行 82.
- `make.ks` — coverage; 来源行 82.
- `title_screen.ks` — coverage; 来源行 82.
- `_preview.ks` — coverage; 来源行 82.
- `7.ks` — coverage; 来源行 83.
- `2.ks` — coverage; 来源行 83.
- `scene1.ks` — 来源提及，尚未分类; 来源行 86.
- `7z.exe` — 来源提及，尚未分类; 来源行 108, 111.
- `package.json` — display; 来源行 114.
- `sceneALlo_00_01.ks` — names, verification; 来源行 151.

报告中记载的工具文件名：

- `NW.js` — coverage, display, failure, input; 来源行 10, 24, 25, 34, 113, 125, 143.
- `kag.tag.js` — display; 来源行 55.
- `check_text.py` — names; 来源行 90, 118.
- `requartz_kojitsudan_extract.py` — names; 来源行 116, 127, 149.
- `wrapup.py` — 来源提及，尚未分类; 来源行 131, 134.
- `archive_work.py` — coverage, display, failure, input; 来源行 143.
- `extract_kojitsudan.py` — names; 来源行 149.

格式与编码词元：

- `NUL` — structure; 来源行 13.
- `XP3` — 来源提及，尚未分类; 来源行 141.
- `LSB` — 来源提及，尚未分类; 来源行 141.
- `Unity` — 来源提及，尚未分类; 来源行 141.

## 证据边界

各类事实行计数： coverage=13, display=17, failure=1, input=7, names=10, structure=5, verification=10.

历史能力标签： 未自动识别到。 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

存在作用域受限的运行时声明。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | NW.js 宿主 | 报告声明 | `table-row-10` / 10 |
| 剧情子系统 | TyranoScript / TyranoBuilder | 报告声明 | `table-row-10` / 10 |
| 运行引擎/宿主 | NW.js 宿主 | 结构段提及 | `section-29` / 34 |
| 剧情子系统 | TyranoScript / TyranoBuilder | 结构段提及 | `section-29` / 36 |
| 剧情子系统 | TyranoScript / TyranoBuilder | 报告声明 | `section-39` / 41 |
| 剧情子系统 | TyranoScript / TyranoBuilder | 报告声明 | `table-row-84` / 84 |
| 运行引擎/宿主 | NW.js 宿主 | 结构段提及 | `section-104` / 113 |
| 剧情子系统 | TyranoScript / TyranoBuilder | 结构段提及 | `section-104` / 114 |
| 运行引擎/宿主 | NW.js 宿主 | 否定/排除 | `section-131` / 143 |
| 剧情子系统 | TyranoScript / TyranoBuilder | 否定/排除 | `section-131` / 143 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `l/p` | 角色关系 | 点击等待、r 为框内换行（与 PSYCHIC ECLIPSE 复核过的引擎一致） | 55 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-a08e9dadcd2513c2-500e8045` | `requartz_kojitsudan_extract.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[tyrano.md](../../formats/tyrano.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

