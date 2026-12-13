# 可复用工具

按显式输入契约选择工具；工具不会自动判定游戏格式，也不证明运行行为。先用 [材料检索与源码准备](../scripts/materials/index.md) 找到公开自制源码和适用边界，再查[分层格式索引](formats/index.md)。游戏资源、字体、译库、原始报告及第三方实现不随工具分发。

## 先定位现有工具

[materials/find.py](../scripts/materials/find.py)按日文/英文游戏别名、精确脚本名、
资源名和任务关键词检索统一材料索引；运行引擎、剧情子系统、格式、容器与压缩可分别筛选。
它只读材料元数据，可用材料 ID 精确定位并核对已索引路径，不导入或执行历史程序。
[materials/prepare.py](../scripts/materials/prepare.py)按 `--id` 选择源码材料，或按
`--namespace` 选择一个原始来源的完整源码树；每次只准备一个来源命名空间。
默认显示计划，显式 `--write` 才复制到尚不存在的新目录。它保留原相对模块路径，
仅复制已索引的同源依赖及明确关联的配置/说明配套文件，先核对哈希和路径冲突，
并列出未解决依赖；不自动用另一来源的同名模块补齐。复制不会导入、修复、运行或部署
历史工具，也不证明副本已适配当前游戏。完整使用方法见[独立源码副本](../scripts/materials/index.md)。

| 工具 | 适用范围 |
|---|---|
| [audit_annotation_removal.py](../scripts/audit_annotation_removal.py) | 按明确注释移除规则只读比较已解析记录。 |
| [audit_font_cmap.py](../scripts/audit_font_cmap.py) | 对给定必需字文本只读检查cmap覆盖/来源。 |
| [audit_frozen_soft_breaks.py](../scripts/audit_frozen_soft_breaks.py) | 只读JSONL审计冻结正文与明确软行边界。 |
| [audit_indexed_uf_metrics.py](../scripts/audit_indexed_uf_metrics.py) | 只读核对受限UTF-8键索引UF的度量与差异。 |
| [audit_native_extents.py](../scripts/audit_native_extents.py) | 只读检查调用方已证明的原生extent与对齐。 |
| [audit_outline_font.py](../scripts/audit_outline_font.py) | 只读TTF/CFF映射、轮廓、栅格及可选批准样本。 |
| [check_font_source_coverage.py](../scripts/check_font_source_coverage.py) | 检查源字体Unicode映射，不等于原生游戏字库验证。 |
| [preview_switch_bntx.py](../scripts/preview_switch_bntx.py) | 只读预览单层block-linear Switch BNTX子集。 |
| [read_vita_fself.py](../scripts/read_vita_fself.py) | 读取已证C0明文/压缩ELF32-ARM FSELF子集。 |
| [semantic_wrap.py](../scripts/semantic_wrap.py) | 规划固定可视行数，不编辑正文。 |
| [switch_alpha8.py](../scripts/switch_alpha8.py) | 编码已对齐单mip的Unity Switch Alpha8块布局。 |
| [switch_alpha8_readback.py](../scripts/switch_alpha8_readback.py) | 读取已证对齐、单mip的Unity Switch Alpha8布局。 |
| [tmp_sdf_repack.py](../scripts/tmp_sdf_repack.py) | 将带padding的TMP SDF格排入单个原生尺寸alpha平面。 |
| [trace_unity_level_font_refs.py](../scripts/trace_unity_level_font_refs.py) | 只读列Unity level字体PPtr。 |
| [verify_choice_contract.py](../scripts/verify_choice_contract.py) | 只读检查作品选择导出不变量，不假定引擎。 |
| [verify_fixed_layout.py](../scripts/verify_fixed_layout.py) | 按批准编辑范围流式验证定长二进制。 |
| [verify_font_samples.py](../scripts/verify_font_samples.py) | 只读核ZIP/目录内批准字形字节区间。 |
| [verify_patch_zip.py](../scripts/verify_patch_zip.py) | 只读ZIP、载荷manifest和SHA-256检查。 |
| [verify_pyinstaller_payloads.py](../scripts/verify_pyinstaller_payloads.py) | 静态检查可信本机PyInstaller EXE，不执行应用代码。 |
| [verify_release_bundle_zip.py](../scripts/verify_release_bundle_zip.py) | 将平铺交付ZIP与源目录逐项核对。 |
| [verify_soft_wrap.py](../scripts/verify_soft_wrap.py) | 用标准库审计已解析软行前/后记录。 |
| [verify_sparse_raster_patch.py](../scripts/verify_sparse_raster_patch.py) | 检查解码栅格修改仅在声明像素矩形。 |
| [verify_switch_patch_zip.py](../scripts/verify_switch_patch_zip.py) | 不落盘提取地检查Switch ZIP与SHA256SUMS.txt。 |
| [verify_tmp_sparse_append.py](../scripts/verify_tmp_sparse_append.py) | 检查TMP表仅追加、单Alpha8图集解码像素。 |
| [verify_unity_embedded_fonts.py](../scripts/verify_unity_embedded_fonts.py) | 只读检查指定Bundle内批准Font.m_FontData。 |
| [verify_utf16_line_endings.py](../scripts/verify_utf16_line_endings.py) | 只读UTF-16LE/BOM换行，不自动确定原生读者。 |
| [verify_vita_fself_dump_view.py](../scripts/verify_vita_fself_dump_view.py) | 只读检查已证Vita3K loader的镜像ELF导出视图。 |

## 内置提取工具

另有已经参数化并用合成数据核验的[独立适配器](../scripts/adapters/index.md)：
CSR完整指令/标签重建与逆向恢复，以及CP932消息块读取。它们不依赖私有报告，
也不替代本版opcode、页界和显示消费者的确认。CSR支持受限writer，消息块仅为reader。

[提取工具索引](../scripts/extraction/index.md)指向自制读者、探针、原生记录和阅读输出检查。它们位于scripts/extraction及相邻独立_lib，避免与补丁编解码同名冲突。按文件路径调用，不合并两个_lib或覆盖已有同名专用适配器。

| 任务 | 入口与边界 |
|---|---|
| 容器/签名候选 | [identify.py](../scripts/extraction/identify.py), [probe.py](../scripts/extraction/probe.py); 候选仍需schema/消费者证明 |
| 稳定来源交接 | [extraction_records.py](../scripts/extraction/extraction_records.py); 源/成员/区间摘要、唯一选择器及有序原生字段 |
| 明确阅读映射 | 同检查器--reading；使用适配器给出的映射，不推定页语义或原生写回 |
| 阅读TXT/报告检查 | [check_text.py](../scripts/extraction/check_text.py), [wrapup.py](../scripts/extraction/wrapup.py); 检查显式输入，无隐式重新提取 |
| 受限格式与结构库 | [完整工具列表](../scripts/extraction/index.md); 入口说明/索引分别标确切方言 |

交接比较允许翻译和派生阅读变化；只改软行仍需对冻结正文检查去软行文字及边界。选写者前读[阶段衔接](workflow.md)，实现边界与获取见[来源](../scripts/extraction/provenance.md)和[依赖](dependencies.md)。

## 内部编解码与测试

scripts/_lib含受限STCM2L/GSTL/GBNL、Utage、IL2CPP、UF、点阵/SDF助手及有边界ZIP/IPS读取器。各入口说明头、flags、extent/编码及拒绝行为。合成测试不能替新游戏选schema；写回前证原文无修改与实际消费者兼容，不关断言强跑。

相邻test_*.py使用合成样例，部分明确要求外部字体/新隔离目录，见[测试](testing.md)。可选库与外部native工具从[依赖](dependencies.md)获取。

## 已解析软行检查

[verify_soft_wrap.py](../scripts/verify_soft_wrap.py)检查调用方已证固定行数合同；[audit_frozen_soft_breaks.py](../scripts/audit_frozen_soft_breaks.py)支持冻结正文并按配置允许改行数。两者不识别原生页界或判断语义，见[排版](layout.md)。

## ISO交付模板

[PSP交付](details/psp-delivery.md)说明assets/psp-iso-patcher-template的无游戏资源基础模板与另选增长扩展。实际资源适配、源身份和游戏差分在各用户独立项目创建，不进入公开仓库。

## 授权Windows回收

[recycle_only_native.cs](../scripts/recycle_only_native.cs)是自制Windows Shell IFileOperation包装，仅处理调用方已授权路径。QueryBin(volumeRoot)接受卷或null查全部，LinkCount(path)查文件链接，Recycle(path)拒绝永久删除回退。它不解析允许根、不查归属、不提供授权；调用前做[收尾检查](verification.md#验收归档与清理)。仅源码，需Windows/PowerShell Add-Type，不附编译DLL。
