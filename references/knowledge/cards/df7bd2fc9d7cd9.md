# 忍び、恋うつつ

结构卡 `df7bd2fc9d7cd9` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索： NS.
分层分类见下文；普通检索词不作为引擎归属。
版本线索（尚未区分游戏、补丁和工具）： v0.1.0, v0.1.6, v0.2.2, v0.2.3.

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 场景脚本 | 435 个数值 DAT | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 13 |
| 0x6564c | default-name initialization field in 0_init.DAT; distinguish fresh defaults from values already saved | 来源未说明 | 0x6564c, 0x656b0 | 历史静态声明；当前输入未复验 | 14 |
| 0x656b0 | default-name initialization field in 0_init.DAT; distinguish fresh defaults from values already saved | 来源未说明 | 0x6564c, 0x656b0 | 历史静态声明；当前输入未复验 | 14 |
| 原生系统标签 | 存档槽“新しいセーブデータ”原生标签保留日文 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 15 |
| 系统数据 | 更新 269 条 GSTR 显示值与 821 个 GBNL 字段 | 269 条 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 16 |
| 字体 | advfont.ffu、sysfont.ffu 与 font_Normal.ffu 均扩充 LXGW WenKai 映射 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 17 |
| 修正提取器去重导致的辞典关联剧情漏写 | 额外回写 179 个已提取句子的 #Color[23] 词条链接副本 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 21 |
| 字体方向修正 | v0.2.2 用户实机截图显示对白和辞典仍为白字黑边，与之前静态 palette 判断相反 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 22 |
| advance | 按 26 字 advance 上限贪心重排软行，并审计用户反馈的剧情文本、辞典词条与字体 | 26 字 | 尚未独立确定 | title/build-specific observed value | 25 |
| FFU | 按 26 个全角字的 FFU advance 上限贪心重排同框原生对白文本指令 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 36 |
| UI | 不能据此保证无溢出 | 3 行 | 尚未独立确定 | ordering/interpretation constraint reported | 36 |

## 已记录的结构观察

资源标识：

- `0_init.DAT` — names, structure; 来源行 14.
- `STORY_01.cpk` — structure; 来源行 29.
- `STORY_02.cpk` — structure; 来源行 29.
- `SYSTEM.cpk` — structure; 来源行 29.

报告中记载的工具文件名：

- `stcm2l_extract.py` — structure, verification; 来源行 11.

格式与编码词元：

- `ExeFS` — coverage, failure, structure, verification; 来源行 6, 15, 29, 32.
- `XCI` — 来源提及，尚未分类; 来源行 7.
- `STCM2L` — structure, verification; 来源行 11.
- `CPK` — coverage, input, structure, verification; 来源行 29, 32, 38.

语法控制线索：

- `#C` — coverage, structure; 来源行 21.

## 证据边界

各类事实行计数： coverage=12, display=3, failure=3, fonts=6, input=5, names=5, structure=17, verification=15.

历史能力标签： runtime-explicitly-unverified, static-or-synthetic-only. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

当前无足够肯定声明，保持未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 脚本/字库/数据格式 | GBNL 表 | 推测/未证 | `section-35` / 37 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-43c0f404d0c47edf-1735bdeb` | `stcm2l_extract.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-0197ba3ce376b110` | `sources/extraction_dependencies/stcm2l_extract.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[stcm2l.md](../../formats/stcm2l.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

