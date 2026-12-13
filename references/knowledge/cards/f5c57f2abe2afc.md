# 双产出审计 —— 哪些作需要「点击版 ＋ 一框一行版」

结构卡 `f5c57f2abe2afc` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 依据 | skill references/04-lines-dual.md §1 的判定（A 类＝清框 / B 类＝点击但不清框、文字续加） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 3 |
| 反例（不算，只需一版） | 软换行（@n/^/\n/ | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 12 |
| 0xd2 | 是显示折行、不等待输入 | 来源未说明 | 0xd2 | 报告给出显示/等待用途；须匹配当前处理函数 | 12 |
| 备注 | 3〜5 的点击版若出现单侧引号（引号跨框），属正常 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 29 |

## 提炼的方法经验

本节提炼可迁移的方法约束，与具体字段/指令合同分开，来源行号用于追证。

- Keep display blocks, added text segments and wait/clear events separate; derive reading merges from the matched handlers and preserve native boundaries. Evidence line(s): 36, 37.

## 已记录的结构观察

报告中记载的工具文件名：

- `oga_tob_extract.py` — display, verification; 来源行 37.
- `tokimemo_gs1_extract.py` — display; 来源行 47.

格式与编码词元：

- `STCM2L` — display, input, verification; 来源行 37, 60.
- `Unity` — display; 来源行 47.
- `CDAR` — display; 来源行 48.

语法控制线索：

- `@n` — display, input, verification; 来源行 12, 26, 27, 36, 60, 61, 62, 71.
- `\n` — display, input; 来源行 12, 60.

## 证据边界

各类事实行计数： coverage=4, display=29, input=4, names=1, structure=5, verification=8.

历史能力标签： failure-or-partial. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 显式作品名表中的线索

来源显式列出这些作品名，供检索定位；尚未合并为独立游戏身份，也不增加运行支持。

- ビタミンR — no formal carrier identifier recorded in this row; evidence line 23.
- 時函 -Time Capsule- — no formal carrier identifier recorded in this row; evidence line 24.
- ときたま！～時函玉手箱～ — no formal carrier identifier recorded in this row; evidence line 25.
- カレイドイヴ — HuneX, Ogre; evidence line 26.
- マジきゅんっ！ルネッサンス — HuneX, Ogre; evidence line 27.
- OZMAFIA!! -vivace- — HuneX, Ogre; evidence line 36.
- O＊G＊A 鬼ごっこロワイアル — STCM2L; evidence line 37.
- 恋戦隊LOVE＆PEACE THE PSP — no formal carrier identifier recorded in this row; evidence line 45.
- ヴァルプルガの詩 — ScrVita; evidence line 46.
- ときメモGS 1〜4 — Unity; evidence line 47.
- 遥か2／コルダ系（Koei CDAR 13 部） — no formal carrier identifier recorded in this row; evidence line 48.
- アンジェリーク エトワール — no formal carrier identifier recorded in this row; evidence line 49.
- CRAZY CHA!N -エルピスの鎖- — no formal carrier identifier recorded in this row; evidence line 50.
- asgard-tat 系 — no formal carrier identifier recorded in this row; evidence line 51.

## 分层分类依据

存在作用域受限的运行时声明。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | NScripter / ONScripter | 报告声明 | `table-row-25` / 25 |
| 厂商 | HuneX | 报告声明 | `table-row-26` / 26 |
| 厂商 | HuneX | 报告声明 | `table-row-27` / 27 |
| 厂商 | HuneX | 报告声明 | `table-row-36` / 36 |
| 脚本/字库/数据格式 | STCM2L | 报告声明 | `table-row-37` / 37 |
| 运行引擎/宿主 | 3Daisy（报告运行时名） | 对照参考 | `table-row-46` / 46 |
| 脚本/字库/数据格式 | SCRVITA | 对照参考 | `table-row-46` / 46 |
| 运行引擎/宿主 | Unity | 对照参考 | `table-row-47` / 47 |
| 容器 | CDAR | 对照参考 | `table-row-48` / 48 |
| 厂商 | Koei | 对照参考 | `table-row-48` / 48 |
| 容器 | PACK（Koei 报告中的具体布局） | 对照参考 | `table-row-49` / 49 |
| 厂商 | Koei | 对照参考 | `table-row-49` / 49 |
| 厂商 | ASGARD | 对照参考 | `table-row-51` / 51 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `0x07` | 角色关系 | 否＝清框（是 ⇒ B=0x50） | 45 |
| `\f` | 角色关系 | 点击还是自动翻页 | 46 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-e2cfeaea8e3105a0-b659b889` | `tokimemo_gs1_extract.py` | 参数：romfs, -o/--out, --no-skinship, --no-net, --keep-markers |
| `source-extraction-history-f338deee47145993-6f9ada61` | `oga_tob_extract.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[3daisy-scrvita.md](../../formats/3daisy-scrvita.md)、[cdar.md](../../formats/cdar.md)、[nscripter.md](../../formats/nscripter.md)、[pack-h2.md](../../formats/pack-h2.md)、[stcm2l.md](../../formats/stcm2l.md)、[unity.md](../../formats/unity.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

