# 按平台部署原生补丁

以用户明确目标平台为准。提取平台与补丁平台可以不同，但不能由源资产或工作区惯例推定移植请求。目标未定且会影响原生加载/交付时先确认。

## 共同发布合同

- 记录平台、发行版/地区、确切源文件/SHA-256、支持修订、前置、安装路径、卸载/回退和限制。
- 只交补丁：改动文件、必需loader/mod、安装元信息、来源、验证与可分发资源，不加完整游戏、密钥或无关原文件。
- 新发布目录构建，验证实际候选而非工作源码；载荷取哈希、未改文件比较。只有实际执行允许目标才写运行通过，否则runtime_tested:false。
- 构建/验证保持作品范围。同引擎/平台/系列/后缀不证明读写兼容。
- 按请求选一种安装法：安装器可自动备份/补丁/恢复；手动复制或原生overlay按说明文件操作。不往无安装器overlay混安装脚本，文档/证据与运行载荷分开。

## PC原生

- 确认实际EXE、架构、码页/Unicode路径、字体/绘制API、覆盖搜索序、归档和支持版本。
- 已证可加载时优先原生资源覆盖或游戏本地独立插件。必须改EXE时写确切原摘要、偏移/条件、可逆或备份恢复及版本拒绝。
- 不替Windows/系统目录文件；DLL/字体仅游戏本地，唯一名避免冲突，仅附合适许可资源和声明。
- 编码文字要证真实输入/绘制路径能解/画每个译字。字体本身不能让CP932表示中文；映射、fallback、测宽和换行分别验证。Unicode转换hook要同时追绘制和测量caller。
- 安装依赖用户原游戏，不打整目录；记录替换/修改文件摘要及干净卸载法。
- 用户要无安装器手动覆盖时，按游戏根相对路径交确切替换文件，不附安装/卸载脚本；先备份同名原件，给手动恢复。若含所需已审EXE，证明声明定长编辑之外原字节保持，不附无关程序或游戏目录。

## Switch

Atmosphère LayeredFS路径为atmosphere/contents/<TITLE_ID>/romfs/；程序修改用确切Build-ID的ExeFS IPS。Title ID、本体/更新/DLC、归档和Build ID从实际包验证。最终ZIP重开查CRC/manifest并重解析包内字节。

## PSV rePatch覆盖

- 确认Title ID、本体版本、安装更新及每项可见资源来自哪份PFS/PSARC；base app与patch可有不同优先级。
- 只把改资源按游戏实际读取相对路径放ux0:/rePatch/<TITLE_ID>/。更新partition映射先追，app0和patch不能视同。
- 更新PSARC覆盖可见脚本时，对支持的本体/更新分别重建。rePatch只能替整个归档时保留未改更新成员，并说明必须附其小型原更新资源集的原因。
- 依赖用户已装游戏/更新和rePatch，安装复制该目录、卸载只删该自定义目录。不以VPK、解密整树、base PFS或完整app代替overlay。
- 原变体writer要核路径hash、零块语义、顺序与未改成员字节；候选独立解析。静态回读不证明插件优先级或硬件渲染。
- 支持时保留原压缩块，重开核名称/序/路径digest/块长/offset，非目标成员逐字节相同。同脚本bin出现在base/update仍各自改池；必要完整更新PSARC可含未改立绘，不能顺带重做。

### Vita3K可安装GP包

- 用户明确要安装包时，按[Vita3K Quick Guide](https://croden1999.github.io/Vita3K-Quick-Guide/vita3k/repatch.html)组织<TITLE_ID>/，sce_sys/param.sfo的TITLE_ID匹配、CATEGORY=gp，只加改资源；与硬件ux0:/rePatch overlay区分。
- 从原param.sfo把gd改gp，不改表长或游戏身份，资源路径与实际open相同。若本作安装识别确需eboot，只附匹配已装更新的eboot并记来源/hash，不以base替新版本，不加整游戏或无关元信息。
- 用Vita3K归档安装器，核报告为目标Title ID补丁；记录通常ux0:/patch/<TITLE_ID>/，app保持，卸载只移除自定义补丁。禁止运行测试时不启动模拟器。
- 升级仅要求移除旧自定义补丁，不删base应用或存档。
- 独立回读ZIP、SFO category/ID、CRC、重复路径及载荷hash；安装/运行未实测时明确未证。

### Vita3K手动app覆盖

- app-only以所装app目录为根。已证需app和update时，按ux0根明确给app/<TITLE_ID>/与patch/<TITLE_ID>/两树，说明复制根；不能把硬件rePatch目录当app overlay。
- 此方法会替安装资源，逐目标先备份、可回退；非必需不换eboot，只附改文件，说明确切解压/合并/恢复路径。
- 硬件rePatch和Vita3K手动包各自成品、说明和hash。无明确请求不自动直接覆盖。

### SELF与Vita3K EBOOT

- 已证loader在SELF.header_length读另一ELF视图用于导出时，独立查头/表和每次copy，别只查压缩解码。保留密文可过前者却崩后者；见[条件性读者检查](formats/lua-pndr/details/vita-pvf-lua-and-self-debugging.md#一个self可能有多条读取路径)。不搬旧固定镜像offset，不关闭诊断掩盖畸形容器。
- 解密ELF是分析/编辑表示，不自动是可启动eboot。硬件SELF和Vita3K特定包有不同认证/接受条件，不能只因文件名正确就称可用EBOOT。
- 改前追行为在EXE、资源或save/profile初始化。姓名Default须与显示名表、已有存档值分开，不因改默认名就编辑存档。
- 保留目标容器/segment布局，按同源版本表、offset、压缩/加密/大小重建；装不进原槽则拒绝。重解逐字节等于预期ELF只证载荷，不证认证/启动。
- 查实际已装更新与启动选择。ux0:/app和ux0:/patch不互换，不由ZIP目录名推优先级。
- 安装测试在隔离标题树留原EBOOT。允许时启动到确切UI，逐字段按Default核值，不能以改存档代替；未能测试时runtime_tested:false，注明启动/默认未证，不称确认可用。
- 手动包列确切目标、base/update版本和SHA，备份/恢复具体。失败候选不进发行区，旧版本身份留历史。

## 其它主机

按平台loader/补丁格式及确切title/content/build组织，写原包前置。模拟器包装、Android/forwarder或重打游戏不是原生补丁。遵守硬件/模拟器限制，未测运行明确列出。

## ZIP与候选

ZIP只是运输容器，不是部署格式。安装树须匹配目标，没有Atmosphère结构不能这样命名。verify_patch_zip.py只查通用CRC、安全路径、manifest和SHA；原生树/资源检查保持平台与作品范围。verify_switch_patch_zip.py只查Switch SHA256SUMS/Atmosphère约定，不称PC/PSV验证。
