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

## 显式外部缓存

轮廓字体审计可使用当前虚拟环境，或传入 `audit_outline_font.py --dependency-root 外部Python缓存`。也可为该进程设置 `PRETRANS_PYTHON_DEPS`。缓存需匹配 Python ABI 和平台，不放技能目录；不自动修改持久环境变量或下载依赖。
