# 可选依赖与外部工具

公开技能不附第三方工具/包源码、编译库、字体、固件或密钥。只准备当前阶段需要的依赖，环境匹配Python版本、架构和平台；实际版本写项目私有报告。下面是上游获取渠道，不是各引擎统一固定版本。

## Python

从[python.org](https://www.python.org/downloads/)取得Python3.11或更新版本。核心文本、二进制合同和ZIP清单助手使用标准库。

| 可选包 | 用途 | 获取 |
|---|---|---|
| Pillow | 栅格mask、PNG检查和图集排布 | [PyPI](https://pypi.org/project/Pillow/) |
| NumPy | 像素缓冲与索引字体测试 | [PyPI](https://pypi.org/project/numpy/) |
| fontTools | TTF/OTF字符映射、轮廓和子集检查 | [PyPI](https://pypi.org/project/fonttools/) |
| freetype-py | 使用明确FreeType参数对比轮廓/栅格 | [PyPI](https://pypi.org/project/freetype-py/) |
| SciPy | 可选圆形形态学滤波 | [PyPI](https://pypi.org/project/scipy/) |
| UnityPy | Unity序列化文件/Bundle检查 | [PyPI](https://pypi.org/project/UnityPy/), [upstream](https://github.com/K0lb3/UnityPy) |
| texture2ddecoder | 只读BC/ASTC纹理预览 | [PyPI](https://pypi.org/project/texture2ddecoder/) |
| PyInstaller | 可选Windows补丁EXE构建/回读 | [PyPI](https://pypi.org/project/pyinstaller/) |
| pycdlib | 独立合成ISO样例/回读 | [PyPI](https://pypi.org/project/pycdlib/) |
| rubymarshal | 可选静态读取Scripts.rxdata，不执行脚本 | [PyPI](https://pypi.org/project/rubymarshal/) |
| zstandard | 可选SCNE压缩资源读取 | [PyPI](https://pypi.org/project/zstandard/) |
| lz4 | 所选格式确需的压缩资源 | [PyPI](https://pypi.org/project/lz4/) |
| pyelftools | 静态ELF结构检查 | [upstream](https://github.com/eliben/pyelftools) |
| Capstone | 静态原生指令分析 | [upstream](https://www.capstone-engine.org/) |
| PyCryptodome | 仅处理用户明确提供且适用的格式参数 | [upstream](https://www.pycryptodome.org/) |
| PyYAML | 可选技能元数据检查 | [PyPI](https://pypi.org/project/PyYAML/) |

可选字体/纹理与合成测试在自行选择的独立环境安装：

```text
python -m venv .venv
python -m pip install Pillow numpy fonttools freetype-py scipy UnityPy texture2ddecoder
```

先激活环境或显式调用其中解释器。ISO补丁构建/测试另装PyInstaller、pycdlib；Windows界面的Python须带Tcl/Tk，构建前在隔离环境验证导入。PyYAML仅用于可选外部技能元数据校验。安装依赖不放仓库内。

从PyPI或上游文档发布渠道取得，核实际包许可和wheel兼容。仓库MIT不改变外部包/字体或EXE内运行时的许可。

## 原生分析与资源工具

| 需求 | 上游获取 | 适用边界 |
|---|---|---|
| 静态原生代码分析 | [Ghidra](https://github.com/NationalSecurityAgency/ghidra/releases) | 单独安装；检查代码不启动目标 |
| 托管程序集检查 | [ILSpy](https://github.com/icsharpcode/ILSpy/releases), [dnSpyEx](https://github.com/dnSpyEx/dnSpy/releases) | 不为检查执行游戏程序集 |
| 托管IL改写 | [Mono.Cecil](https://github.com/jbevain/cecil) 及其文档指定NuGet包 | 构建独立受限工具，验证保存IL/元数据 |
| PSB/MPSB资源 | [FreeMote](https://github.com/UlyssesWu/FreeMote/releases) | 使用匹配PsbDecompile/PsBuild并核版本/格式 |
| 归档分析 | [QuickBMS](https://aluigi.altervista.org/quickbms.htm), [7-Zip](https://www.7-zip.org/) | 格式脚本从原作者取得，检查许可与合同 |
| Switch覆盖格式 | [Atmosphère](https://github.com/Atmosphere-NX/Atmosphere) | 按目标loader/版本使用，不附固件/密钥 |
| Vita覆盖/工具链 | [rePatch](https://github.com/dots-tb/rePatch-reDux0), [VitaSDK toolchain](https://github.com/vitasdk/vita-toolchain) | 核目标版本/原生容器，工具不提供游戏资源 |
| 可选敏感信息扫描 | [Gitleaks](https://github.com/gitleaks/gitleaks/releases) | 单独下载，发布前审查候选树与Git历史 |

CPK重包、可执行文件加密/签名和专有引擎适配不作为通用工具附带。按已证格式取得适当许可实现，或在独立私有项目做受限适配。旧工具缓存、SDK、密钥集或固件不直接迁入技能；提取/解密凭据不写日志、报告、commit或发布包。

## 补充提取参考

[提取工具](../scripts/extraction/index.md)除入口说明的可选导入外使用标准库。只装所选读者确需的包，上述分析库不是每次提取前置。[来源说明](../scripts/extraction/provenance.md)区别随附实现和必须另取的外部实现。

| 需求 | 上游获取 | 适用边界 |
|---|---|---|
| 视觉小说归档参考 | [GARbro](https://github.com/morkt/GARbro) | 核具体格式支持与实现许可，不附其数据库/源码 |
| CHD转换/检查 | [MAME/chdman](https://www.mamedev.org/) | 只读用户原输入，确认轨道与输出格式 |
| 另一静态原生分析工具 | [rizin](https://github.com/rizinorg/rizin/releases) | 单独安装，无需运行游戏 |
| 可选JavaScript分词环境 | [Node.js](https://nodejs.org/) | 分词包另从原作者/npm获取 |

随附子集不足时，CPK、完整AdvHD、LiveMaker、RealLive、WOLF等需另取有合适许可的实现。按来源页获取，不复制旧私人工具缓存。专有容器、加密参数或作品地址不是通用解码规则。

## 字体

轮廓和许可从[思源黑体](https://github.com/adobe-fonts/source-han-sans)、[思源宋体](https://github.com/adobe-fonts/source-han-serif)、[霞鹜文楷](https://github.com/lxgw/LxgwWenKai)等上游取得。这些只是渠道示例，不是默认字体。匹配实际原风格和必需字集，遵循用户字族/字重与预览确认；非商用许可需符合发布范围。按要求附许可声明，源字体文件不进入仓库。

## 提取环境的配置边界

只安装当前格式需要的包，记录实际版本。标准库读取器无需全部分析包。
使用独立虚拟环境或明确选择的外部依赖目录，技能目录内不安装包。
平台封装另见[Switch NCA](extraction/platforms/switch-nca.md)、[BKTR](extraction/platforms/switch-bktr.md)和[Vita PFS](extraction/platforms/psv-pfs.md)。
第三方工具的可用输入、许可及算法接口仍按上方对应上游和[来源合同](../scripts/extraction/provenance.md)核对。

## 历史源码的额外依赖清单


在独立虚拟环境中，仅安装所选源码实际需要的依赖。下表之外的导入名可能是原项目模块，并非可安装包名；尝试安装前先核对其源码编号和出处。本集合不附第三方实现。

| 导入名 | 另行取得的软件包/渠道 |
|---|---|
| `PIL` | PyPI `Pillow`; `python -m pip install Pillow` |
| `numpy` | PyPI `numpy`; `python -m pip install numpy` |
| `fontTools` | PyPI `fonttools`; `python -m pip install fonttools` |
| `freetype` | PyPI `freetype-py`; `python -m pip install freetype-py` |
| `scipy` | PyPI `scipy`; `python -m pip install scipy` |
| `UnityPy` | PyPI `UnityPy`; `python -m pip install UnityPy` |
| `texture2ddecoder` | PyPI `texture2ddecoder`; `python -m pip install texture2ddecoder` |
| `capstone` | PyPI `capstone`; `python -m pip install capstone` |
| `keystone` | PyPI `keystone-engine`; `python -m pip install keystone-engine` |
| `Crypto` | PyPI `pycryptodome`; `python -m pip install pycryptodome` |
| `lz4` | PyPI `lz4`; `python -m pip install lz4` |
| `zstandard` | PyPI `zstandard`; `python -m pip install zstandard` |
| `elftools` | PyPI `pyelftools`; `python -m pip install pyelftools` |
| `pycdlib` | PyPI `pycdlib`; `python -m pip install pycdlib` |
| `pefile` | PyPI `pefile`; `python -m pip install pefile` |

原生/外部组件：GARbro 从 morkt/GARbro 上游获取，并核对各文件许可证；Mono.Cecil 从 NuGet Mono.Cecil/jbevain/cecil 获取；CPK/QuickBMS 核对格式作者与许可；CHD 使用 MAME chdman；字体取自所选字体项目并核对许可证。通过本技能 references/dependencies.md 的获取链接另行取得工具，不使用旧项目缓存。

未解决或不常见的外部导入名清单（用于清点，不是安装指令）：

`_lib`, `kedamono_ns_build`, `enbu_extract`, `senjou_static`, `nso_x`, `shini_extract`, `sorayume_extract`, `yamiiro_extract`, `USER_SUPPLIED_GITHUB_TOKEN`, `livemaker`, `cpk_stream_repack`, `cpk`, `unicorn`, `digit_ui_zh`, `nsp_nca_romfs`, `mouju_full_text`, `install_shini_eden`, `mouju_table_text`, `rapidfuzz`, `shinobi_ns_extract`, `souten_extract`, `sweetclown_extract`, `inspect_eden_memory`, `deploy_eden_ready_repairs`, `opencc`, `build_kure`, `clep_lzss`, `mouju_memo_text`, `mouju_snow_text`, `bktr_romfs`, `nca_stream_romfs`, `pshx_tools_mzx_comp_mzx0`, `pshx_tools_mzx_decomp_mzx0`, `bwolves_extract`, `ghp_extract`, `nsp_plainromfs`, `zbic`, `install_requested_page_layouts`, `vinculum_csr`, `edema_extract`, `jieba`, `semantic_wrap`, `numba`, `chou_decrypt`, `chou_fix`, `xp3`, `switch_nca`, `xci_romfs`, `msgpack`, `neon_nca`, `sympathy_extract`, `ozmafia_extract`, `corda2f_unpack`, `dyc_extract`, `gensou_decode`, `himehibi_lsdarc`, `lzo1x`, `urakata_extract`, `pandora_extract`, `sidez_nca`, `cdar`, `stcm2l_extract`, `vtk`, `haruka_extract`, `ps2_vm`, `heiligenstadt_extract`, `nsac`, `verite_extract`, `pcube_extract`, `ss_psv_extract`, `air_abc`, `dx4_read`, `dncil`, `dnfile`, `extract_ns`, `malie_extract`, `iso9660`, `cpk_v1`, `steelwood_extract`, `goes_patch`, `closeout_common`, `font_preview`, `inspect_native`, `supplements`, `recap_supplements`, `charset`, `patch_build`, `prepare_text`, `makai_adoration_extract`, `makai_adoration_unpack`, `verify_unity_embedded_fonts`, `verify_patch_zip`, `makai_captivation_extract`, `makai_temptation_extract`, `archive_closeout`, `closeout_support`, `verify_compat`, `audit_font_cmap`, `read_vita_fself`, `srxrev_extract`, `cri_cpk_reader`, `uf_font`, `title_psarc`, `scetypes`, `sceutils`, `keyflate`, `project`, `verify_vita_fself_dump_view`, `audit_sorayume`, `inspect_original_fonts`, `make_font_approval_preview_v4`, `night_ns_resources`, `nameentry_unicode_fix`, `native_bea_stream_guard`, `patch_codecs`, `project_io`, `lupa`, `finalize_bootfix_v011`, `release_bootfix_v011`, `build_ui_plan`, `make_font_preview`, `native_font`, `native_layout_guard`, `preview_intake`, `wrap_text`, `build_full_font`, `nameentry_font_policy_v014`, `adapters`, `bws_ffu_font`, `inspect_fonts_and_donor`, `stcm_layout`, `inventory_text`, `mouju_memo`, `stcm_typed_rewrite`, `native_supplements`, `audit_current`, `mouju_display_translations`, `verify_mouju_display`, `verify_mouju_prompt_center`, `verify_mouju_memo_native`, `verify_switch_patch_zip`, `gui_harness`, `verify_gui`, `iso_verify`, `layout_and_write`, `stcm2l_jewelic`, `text_inventory`, `verify_page_paths`, `crilayla_write`, `iso_reader`, `jewelic_uf`, `verify_pgd`, `btf_pgd`, `PyInstaller`, `indexed_uf_raster`, `a64_refs`, `pypinyin`, `verify_refresh`, `verify_beasts_wrap`, `build_bws_patch`, `audit_beasts`, `beasts_variants`, `ghp_stcm_rewrite`, `gstl_native`, `build_beasts_wrap`, `build_ghp_native_wrap`, `supplement_translations`, `audit_indexed_uf_metrics`, `audit_consumers`, `build_release_fonts`, `inspect_baseline`, `prepare_font_preview`, `plan_supplements`, `prepare_release_text`, `reflow_release`, `analyze_text_and_fonts`, `native_cp932_codec`, `layout_translations`, `ui_supplement`, `iso_files`, `manual_supplementary`, `supplementary_translations`, `textasset_translations`, `crownbearer_text`, `TypeTreeGeneratorAPI`, `cv2`, `translation_data`, `install_bootfix_v011`, `font_codec`, `horizontal_weight_contract`, `sqparse`, `btf_mdf`, `btf_unpack`, `miyako_aw_psp_extract`, `build_install_candidate`, `miyako_iso_patcher`, `relocate_install_iso`, `title_metadata`, `rectpack`, `switch_alpha8`, `switch_alpha8_readback`, `audit_addressables_crc_v2`, `pfs0`, `prepare_bws_translation`, `story_intake`, `font_layout`, `native_ui`, `source_inventory`, `inventory`, `names_zh`, `ui_zh`, `decisions`, `trace_literals`, `closeout`, `garnet_extract`, `probe_reselect_v7`, `build_iso_delta`, `review_phrase_breaks`, `full_font`, `ghp_native_renderer`, `prepare_revision`, `semantic_layout`, `package_revision`, `prepare_ghp_translation`, `ghp_font_repair`, `bws_gbnl`, `ghp_menu_labels`, `repair_ffu_headers`, `mysteria_pc_text`, `grimmdc_pc_extract`, `project_common`, `spookyhash`, `inspect_voice_methods_20261205`, `probe_and_fix_literal_initialization_20261205`, `audit_voice_route_revision_20261205`, `probe_voice_routing_20261205`, `sins_kaleido_assets`, `kaleido_native_tables`, `verify_compatibility`, `audit_yamiiro`, `ruby_supplements`, `yamiiro_repack_proof`, `yamiiro_address_audit`, `yamiiro_cz_font`, `candidate_metrics`, `build_yamiiro_native_ui`, `inventory_yamiiro_native_ui`, `audit_shini_translation`, `prepare_shini`, `verify_release`, `supplement_text`, `kamigami_scr_extract`, `build_kamigami_patch`, `pnm_pc_extract`, `swf_definetext_text`, `ml2_tkl`, `advhd`, `handsome_nca`, `rl_decomp`, `rl_parse`, `tlicolity_extract`, `kare_dx_extract`, `tennis_unpack`, `wolfrpg`, `build_native_ui`, `build_font_preview`, `build_full_fonts`, `pgf_native`, `pgf_verify_independent`, `build_ui_resources`, `extract_and_match`, `rebuild_cpk`, `openpyxl`, `bws_glossary`, `bws_repair_stcm`, `build_revision`, `bws_stcm_rewrite`, `digit_scd`, `build_revision_scripts`, `bws_display_translations`, `distortedcode_font`, `distortedcode_layout`, `distortedcode_ui`, `prepare_distortedcode`, `shini_font_layout`, `bffnt_editor`, `core`, `native_cpu`, `senjou_names`, `translation_donor`, `intake_source`, `font_format`, `verify_release_current`, `job`, `plan_revision`, `audit_layout_current`, `native_core`, `plan_layout`, `verify_fixed_layout`, `native_scalar_water`, `stcm2`, `extract_aux`, `extract_sully`, `build_sullyland_v103`, `plan_sullyland_wrap`, `translations`, `hoshioji_romfs`, `vinculum_unpack`, `build_original_layout_strings`, `inspect_actual_aot`, `psarc_extract`, `preview_a_wraparound`, `build_empty`, `dual_common`, `empty_common`, `correct_effect_preview`, `local_oracle`, `gxp_info`, `preview_a_contour_shadow_1px`, `preview_continuous_outline`, `vc_system_zh`, `extract_project`, `crazychain_xci`, `build_release`

## 显式外部缓存

轮廓字体审计可使用当前虚拟环境，或传入 `audit_outline_font.py --dependency-root 外部Python缓存`。也可为该进程设置 `PRETRANS_PYTHON_DEPS`。缓存需匹配 Python ABI 和平台，不放技能目录；不自动修改持久环境变量或下载依赖。

## 2.2 新增工具的可选依赖

在独立 Python 环境中按需要从 PyPI 安装。PSP AFS 镜像用 `python -m pip install pycdlib`。Unity Bundle 与消息表用 `python -m pip install UnityPy msgpack lz4`。Godot 的压缩脚本检查用 `python -m pip install zstandard`。LiveMaker 案例按卡片版本安装 `pylivemaker==1.2.1` 和 `loguru`。无需将依赖复制进技能目录。

Director 案例可从 [ProjectorRays 发布页](https://github.com/ProjectorRays/ProjectorRays/releases) 取得匹配版本。归档工具从 [7-Zip 官网](https://www.7-zip.org/) 获取，使用 `7z` 命令或在适用的工具中指定 `SEVEN_ZIP`。Tyrano 的分词辅助程序使用 [Node.js](https://nodejs.org/) 和使用者提供的对应版本解析器。

## 2.2 新增工具的可选依赖

在独立 Python 环境中按需要从 PyPI 安装。PSP AFS 镜像用 `python -m pip install pycdlib`。Unity Bundle 与消息表用 `python -m pip install UnityPy msgpack lz4`。Godot 的压缩脚本检查用 `python -m pip install zstandard`。LiveMaker 案例按卡片版本安装 `pylivemaker==1.2.1` 和 `loguru`。无需将依赖复制进技能目录。

Director 案例可从 [ProjectorRays 发布页](https://github.com/ProjectorRays/ProjectorRays/releases) 取得匹配版本。归档工具从 [7-Zip 官网](https://www.7-zip.org/) 获取，使用 `7z` 命令或在适用的工具中指定 `SEVEN_ZIP`。Tyrano 的分词辅助程序使用 [Node.js](https://nodejs.org/) 和使用者提供的对应版本解析器。
