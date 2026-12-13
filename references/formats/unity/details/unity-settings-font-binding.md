# Unity界面字体绑定诊断

用于正文正常，但菜单、设置/帮助、辞典、起名、回看或预览仍方框、缺笔或明显落另一字体的情况。

## 处理流程

1. 明确故障表面：屏幕、标签、一个缺码位及邻近能显示字。截图说明需追什么，不能自行确定序列化对象。
2. 定位活动场景、prefab或动态组件，记录GameObject、成员、object/path ID、源文件、原文字、字体/材质、字号/weight/style、自动尺寸、换行/溢出和行距；相关语言/预览状态分别查。
3. PPtr按所属序列化文件external表解析m_FileID，再在确切目标文件解m_PathID；ID只在文件内有效，场景名相似、第一同名资产或FontInfoData不够。
4. 比直接字体引用、运行时FontInfoData/映射、控制器数组、材质覆盖、fallback及动态bundle，确定真实组件走哪条。除代码证明改PPtr，语言映射不覆盖场景/prefab直指。
5. 检查码位→字符项→glyph索引/记录→atlas页/矩形→解码像素。查全部必需UI字符，不只十字；TMP图、流式Font.m_FontData、系统/GDI、sprite标签和位图字体是独立路径。
6. 已有适合且批准的字体在最终包中时，只改故障组件引用，尺寸/字重/边距/对齐/换行/溢出/行距不动。只有实际消费fallback/共享设置且受影响面全查时才改共享链。
7. 独立重开场景/prefab/归档，断言精确目标PPtr及预期字库，尽量证明仅目标序列化对象变更。文字/控制/布局/外部路径/无关资源字节保持，校验和与真实加载路径另查。
8. PPtr正确和字表完整只证静态链，不证最终GPU结果。获准目标模拟器/设备测试才给运行结论，否则runtime_tested:false并说明剩余限制。

## 常见误判

- 字表全过不证明每屏用它，设置行可直接指另一个小字库/日文字库。
- FontInfoData.CN不是全局覆盖，正文动态应用语言映射而场景仍直指其他共享资产。
- 只解m_PathID而不解m_FileID，会把不同assets/bundle/level同号对象混淆。
- 只翻字符串不能给日文字库新增中文字形。
- 为单组件改全局映射可能影响全局，却没改直指组件。
- 缩小/改样式遮方框不修查询，还会裁切或视觉不一。
- 绑定正确不证level活动、locale分支正确或atlas在目标渲染正常。
- 辅助盘点可能因typetree缺失、元数据裁剪、Addressables、嵌套包或动态对象漏项；看警告/失败并沿真实loader补查。

## 只读辅助工具

scripts/trace_unity_level_font_refs.py为Data/level*线索生成器，从可读StreamingAssets bundle收MonoBehaviour结构，报告字体PPtr本地/外部目标、GameObject、文字及常见TMP布局，可输出JSON；未给--overwrite时拒绝覆盖已有报告。

```powershell
python <SKILL_DIR>/scripts/trace_unity_level_font_refs.py <Unity-Data-directory> --output <new-report.json>
```

用本项目UnityPy环境，复核decode_errors与script_schema_conflicts；非零表示不完整。它不判断活动level/locale，不发现全部动态prefab，不查像素覆盖、不改资源或证明运行。

[Le Mirage Mystique设置修复](../cases/le-mirage-mystique-ns-settings-font-20261204.md)保留具体level/path ID/external索引/字体/数量，均不作其他项目默认。
