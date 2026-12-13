# 工具来源与适用范围

本目录保留从项目工具中审查、整理的自维护读取和检查实现，以及结构交接与严格读取工具。通用工具使用明确的调用方参数；[游戏专用工具](../materials/index.md)另行保留适用游戏、默认显示策略、操作码、布局及版本检查条件。公开版移除了本机路径、原游戏资源和外部工具缓存；没有附带原始解析报告。格式签名、记录布局和命令条件只在对应格式成立时适用。

已有工具经过实现和导入依赖检查；这个审查不意味着能够追溯每一行旧代码的完整创作历史。明确声明移植自第三方的实现、带有来源疑点的实现，以及需要附带游戏资源、密钥或完整专属字表的旧脚本均未直接收录。部分自制脚本已拆分为显式输入的公开工具，详见各游戏说明。旧文件不会因为曾经公开就自动被重新认定为原创。

## 另行获取的工具

| 格式或用途 | 获取渠道 |
|---|---|
| 通用归档 | [7-Zip](https://www.7-zip.org/)、[QuickBMS](https://aluigi.altervista.org/quickbms.htm)；格式脚本遵循原作者授权 |
| CPK / CRI、L7CA / PSARC 等资源调查 | [Kuriimu2](https://github.com/FanTranslatorsInternational/Kuriimu2)、[GARbro](https://github.com/morkt/GARbro)；选择适用工具并核对原许可证，不复制其实现进本目录 |
| LiveMaker | [pylivemaker](https://github.com/pmrowla/pylivemaker) |
| RealLive | [rlvm](https://github.com/eglaysher/rlvm) |
| Himauri / SH System | [Fushigi-Tools](https://github.com/CoffeeFlux/Fushigi-Tools) |
| Utage 资源格式参考 | [unity-utage-book](https://github.com/storycraft/unity-utage-book) |
| Unity 资源读取 | [UnityPy](https://github.com/K0lb3/UnityPy)；按具体引擎与程序集版本使用 |
| rubymarshal Python 包 | [PyPI](https://pypi.org/project/rubymarshal/) |
| zstandard Python 包 | [PyPI](https://pypi.org/project/zstandard/) |

按当前任务安装所需软件，记录实际版本并遵守其许可证。仓库不提供第三方代码、二进制、游戏文件、译库、字体、平台固件或密钥。读取器成功解析资源不等于已经具备安全写回工具；制作补丁需要另证写回后的引用、容量和原生加载约束。

## 维护变化

新结构交接工具保留原生字节跨度及 SHA256、来源成员、内部身份、有序宏/控制码和分支/页界；阅读文本作为单独投影导出。ISO、PFS0、NSAC、raw-CD 与 HLZS 入口增加明确的支持条件与拒绝路径。局部二进制探针修正了整数窗口参数顺序，不再根据熵值断言“已加密”。SCR3 检查剩余尾字节，CSR 宽度表改为调用方显式配置。

检查用例只覆盖其声明的合成结构。旧的窄格式检查器仍可能依赖调用方完成版本识别和完整消费检查，具体限制见各文件头与[工具索引](index.md)。
