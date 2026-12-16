# 固定 PSP ISO 补丁器工作流

用户于 2026-12-07 将本工具选为长期使用的 PSP 补丁器模板。后续 PSP ISO 汉化交付使用 [`assets/psp-iso-patcher-template/`](../assets/psp-iso-patcher-template)，不要另建不同安装器，也不要复用某作旧绝对 LBA 补丁器。用户后续明确指令优先。此要求针对 PSP ISO 补丁交付，不适用于其他平台，也不定义通用游戏资源格式。

## 模板与界面契约

- `patcher.py`：从 SRXFD v0.1.3/Solomon Wind 参考改造的已验收双按钮窗口；包含简短标题和原盘说明、源/输出路径、浏览、生成和进度。不显示版本、“内部文件版”、兼容标语或长技术免责声明。范围、来源和运行时限制留在发布文档。
- 默认输出位于源目录，文件 stem 后追加 `_简体中文.iso`。源保持只读；输出字段只读；拒绝同路径和已有输出。不静默覆盖、还原原版或删除失败输出。
- `iso_files.py`：ISO9660 主目录读取器，处理文件名大小写/`;number` 规范化及实际输入 extent 映射。接受版本 2 生成的补充描述符。支持连续布局及已测试多 extent 布局；错误端序对、不完整文件、名称歧义和不安全重叠一律拒绝。这不是 CSO/原始扇区/UDF-only 读取器。
- 版本、标题、光盘 ID 和准确载荷哈希属于项目配置。模板不附带游戏资源、翻译语料、密钥或字体二进制。

## 每个 PSP 游戏的必需顺序

1. 确立原始内部文件清单与原生资源/可执行使用方。记录光盘 ID、源来源、翻译/字体证据及排除项。原 ISO 哈希是审计证据，不是兼容门槛。
2. 完成原生文本/字体/资源工作，并取得用户要求的真实十字符字体批准。用本作已证明的格式、对齐及加密/容器规则构建替换文件。模板不会替你发现这些规则。
3. 用 `build_payload.py` 生成新项目。输入为原 ISO 和仅含改动内部文件的目录，路径相对 ISO。它对**每个**原始文件及目标文件计算哈希，再按**文件相对偏移**生成压缩 XOR 片段。不要交付替换目录或完整游戏。
4. 用 `build_windows.py` 构建 Windows 工具，采用 Tk/Tcl 与 PyInstaller 导入已通过的准确解释器。生成的 `patcher_config.json` 和 `payload.zip` 原样纳入 EXE。根据真实发布依赖保留运行时/编译器/字体/翻译声明。
5. 独立验证最终 EXE 内嵌配置/载荷、真实可见窗口及正常关闭。实际从匹配原版和替代布局生成隔离输出。独立读取器提取全部目标文件，验证目标 SHA256，比较独立计算写入范围之外每个原始字节。测试同大小字节损坏、缺失/额外文件、畸形/截断/重叠布局、同路径及已有输出拒绝。多 extent 覆盖须把边界置于修改片段**内部**，重定位第二部分，并要求拆分物理写入。
6. 仅打包工具、说明、准确原始内部文件清单、校验和、来源/许可证及要求的预览。重新打开 ZIP，检查 CRC/成员安全/重复/覆盖及全部哈希，再次检查其真实 EXE 载荷。如实记录游戏运行状态，保留原版/发布包。按验收授权另行执行回收。

## 命令与附带辅助器

在隔离项目工作区用 Python 3.11+ 运行；替换为实际作品路径与身份，绝不采用另一游戏标识：

```powershell
python <SKILL>/assets/psp-iso-patcher-template/build_payload.py --source-iso <original.iso> --replacements <changed-files-tree> --project <new-project> --title "游戏名 简体中文补丁" --disc-id <proven-disc-id> --version <release-version>
python <new-project>/build_windows.py --name <game-patcher-name>
<new-project>/dist/<game-patcher-name>.exe --self-check --result-json <new-report.json>
<new-project>/dist/<game-patcher-name>.exe --gui-self-test <new-gui-report.json>
<new-project>/dist/<game-patcher-name>.exe --verify <input.iso> --result-json <new-report.json>
<new-project>/dist/<game-patcher-name>.exe --apply <input.iso> <new-output.iso> --result-json <new-report.json>
```

`build_payload.py` 要求源/目标内部文件等长，以保留每个用户当前布局及尾部。不要绕过保护或任意补齐：资源增长时，先确立原生安全的保尺寸策略，或为本作扩展并验证模板重建/重定位路径。原作文件数、归档偏移、16px 字面和可执行 tag 都不是默认值。

`test_template.py --workdir <new-test-directory> --build-exe` 用合成非游戏文件检查同内容重排/填充、重定位多 extent ISO、未改字节及失败用例；还会构建/打开真实 Windows EXE 并应用。独立夹具读取器依赖 pycdlib，EXE 阶段依赖 PyInstaller/Tk。它保留夹具供调用方回收，不永久删除临时目录。

将生成的 `pyinstaller_check_manifest.json` 交给 [`verify_pyinstaller_payloads.py`](../scripts/verify_pyinstaller_payloads.py)。扁平最终归档使用 [`verify_release_bundle_zip.py`](../scripts/verify_release_bundle_zip.py)。通用辅助器成功，与当前游戏原生脚本/字体验证及游戏运行测试分开记录。

## 兼容性与修订陷阱

- 匹配规范化内部路径、字节长度和完整 SHA256。ISO 总大小、未用 padding、时间戳和参考 LBA 可以不同。生成后哈希仅标识该实际输出；所有等价布局不存在唯一整 ISO 输出哈希。
- 每次应用从当前镜像重新解析位置。将逻辑文件偏移转换为一个或多个物理 span；最终原始比较使用这些 span，不能用旧偏移或只看提取文件哈希。
- 即使总长/光盘 ID 相同，一个内部字节错误也必须失败。部分失败构建不授权覆盖：先检查，再用新输出名。
- 仅 GUI 修订仍需内嵌载荷身份、核心/读取器冻结证明、真实窗口检查及真实最终 EXE 应用。继承检查按原版本标注；不要把旧作四布局证据说成新测试。
- 模板合成测试覆盖可复用机制。每作仍需独立当前载荷测试；未获准不要启动游戏/模拟器。

[已验收 SRXFD PSP 案例](formats/yox-pack/cases/srxfd-psp-20261207.md)单独保留准确参数及证据。已证明增长成员/别名扩展与封包源码重建检查见[有条件增长验证](psp-growing-members-and-release-validation.md)。[Garnet 案例](formats/stcm2l/cases/garnet-cradle-psp-20261207.md)是作品专用证据，不能替代模板或大小保护。

## 有条件的文件复制/增长扩展

已验收原生目标增长，或仅兼容性修订要求支持增强/Joliet 副本时，阅读[文件相对兼容性修订](psp-file-relative-compatibility-revisions.md)。`assets/psp-iso-patcher-template/extensions/file-copy-growth/` 增加显式选择的 COPY/ZLIB 构建器、已验收且无需游戏资源的增长/别名后端及合成测试，同时复用模板完整主程序/GUI。上述基础构建器仍仅支持等长；不要关闭保护。使用 `--allow-growth` 前先确立作品专用原生重定位证据，并独立验证全部最终原生文件哈希与原始范围归属。
