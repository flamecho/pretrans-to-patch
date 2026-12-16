# 魔界王子と魅惑のナイトメア：三款验收Switch补丁

用户2026-12-07在三款安装后验收。代理做静态/资源/文件验证，没有游戏/模拟器运行，`runtime_tested:false`；旧r3验收保留为历史不覆盖。通用方法见[分册字体/CFF/Eden](../details/unity-sibling-font-revisions-and-eden.md)，本例源码证据仅绑定本作。

## 当前身份

正式目录 `INPUT_PATH`。

| 篇章 | 源显示版本 | Title ID | 当前补丁后缀 | 运行文件 |
|---|---|---|---|---:|
| 甘美 / Adoration | 1.0.0 | `0100050025CF6000` | `v1.1.1_简体中文补丁_思源宋黑体_A_20261207.zip` | 955 |
| 魔性 / Captivation | 1.0.0 | `0100E92025CF4000` | `v1.1.1_简体中文补丁_思源宋黑体_A_20261207.zip` | 1,052 |
| 誘惑 / Temptation | 1.0.3 | `0100E68022BA8000` | `v1.1.0_简体中文补丁_思源宋黑体_A_20261207_r2.zip` | 907 |

文件名前缀均 `[NS-JP]魔界王子と魅惑のナイトメア ～<edition>の口づけ～_`。

| 篇章 | 字节 | SHA-256 |
|---|---:|---|
| 甘美 | 180,380,523 | `d53da6f63eac349bb29f80849a8f01000aec6cb2cc7d93a34092aeac27eb6fc5` |
| 魔性 | 181,167,644 | `9786ade3a1d98f9fbc317b5d4d11f56f10563450cc996acd7606bcfcf568b209` |
| 誘惑 | 111,555,707 | `3fa013ca4b62ed75538f2445b9a9db4c2c0336ca2620b740a6e4830a015dff99` |

BuildID见保留安装凭证，2,914安装文件摘要全比正式ZIP。安装根：

```text
%APPDATA%\eden\load\0100050025CF6000\Makai_Adoration_简体中文_v1.1.1_宋体A
%APPDATA%\eden\load\0100E92025CF4000\Makai_Captivation_简体中文_v1.1.1_宋体A
%APPDATA%\eden\load\0100E68022BA8000\Makai_Temptation_简体中文_v1.1.0_A_r2
```

两旧r3 mod在 `%APPDATA%\eden\_backups\Makai_Serif_v1_1_1_20261207_195430`，各955/1,052文件，位于活跃扫描树外。

## 原生资源与译文

本组三作用原始逗号切字段，读取器依次把`;`还成`,`、`/,/`还成`;`。`/n/`为软行，不新增点击页；不能套普通带引号CSV规则。保持/first_name/、/last_name/、/pet_name/次数/顺序及分支/选择身份。

译库自述未审机器翻译，rengong不证明人工。先精确/上下文空白归一匹配再直接补译；冻结字段甘美64,631、魔性68,481、誘惑58,611，动态标记修复11/13/11。原生可见回退常量只改各源实际初始化metadata索引，地址/索引逐作重找。

誘惑名含v0，但Control NCA及IVFC证明显示版本1.0.3。无rights的Control暴露接手助手选错key area；本地source_version.py在本例读头320h:330h，不作为通用换键政策。技能不附授权材料或完整NCA。

## 真实字体与批准样式

- 甘美/魔性各54 Font：50原空回退、4真正嵌NewRodin；v1.1.1各只改TsukuMin组10个Font数据字段，其他44载荷、脚本/metadata/IPS/组件设置与r3同。
- 誘惑有31真正嵌入：7 TsukuMin-D和各6 NewRodin L/M/B/EB，另做原/候选十字预览。用户选A后要求其他两作同宋体；不能把前两作空payload称嵌明朝体。
- 明朝主组思源宋体SC SemiBold600重命名Makai Serif SC；NewRodin L/M/B/EB用批准思源黑体350/400/800/900。是本作视觉选择，不作日文字重到中文字重通用映射。
- 全固定文所需字：3,878/3,003/2,866。Serif600子集5,410,720字节、8,480 CMap，SHA-256 `df339b71f8775476a43798f508387e56bb041a0e44837bc230c10533cd25725a`。除CMap还检查轮廓/墨迹；誘惑给旧黑体补卻/裡，正文保留。
- 比样本/全字库用分解轮廓、hmtx及多字号 `FT_LOAD_RENDER | FT_LOAD_NO_HINTING | FT_LOAD_NO_AUTOHINT`；name与CFF记录同时改名，不为默认自动hint像素相同归一全局bounds。

复用已核共享源而非重下：

```text
INPUT_PATH
SHA256 faf16caeaf207e1926e01af8d9f1a8e71b0e9d8f51bf3b5d9a78f9f30e7e3e31
官方固定tree 7889f11bf31170b5d092a083b357c8c8130f89e0
Git blob 2a934cc2723e326d39d19502caf2b3e18eb23a1f
许可 LICENSE.txt, SIL OFL 1.1
```

黑体来源/固定摘要在证据中，字体、许可和批准子集保留不回收。

## 排版和继承限制

正文32px/850×150，旁白Sans32/850×620，共享Log宽800，选择Serif30内宽820−160=660。对比真实轮廓与FreeType取整步进，软行不改平铺正文与姓名/控制/页序。>15只评估，不定长切。誘惑末轮有239短语页、140停顿、41视觉细修，数量只描述此次审阅。

**甘美继承限制**：r3用5/5/10姓名压力，追加9/9/10时旧/新字体均有331条既有溢出，新修订新增0。v1.1.1保验收排版，不承诺任意九字名可放。魔性/誘惑分别测真实原生9/9/10，不跨作外推容量。

## 工具与依赖归档

- sources/makai_*_ns_20261207：接手、匹配、补译、原生、语义软行、字体、构建、封包检查和Eden安装快照。
- sources/makai_siblings_serif_ns_20261207：基线冻结、仅字体构建、前后溢出、成品验证、分阶段安装。
- sources/extraction-adapters：六个标题限定提取快照，依原共享NSP/NCA/IL2CPP助手，不是通用提取器。
- dependencies/*.json：本地/共享Python位置/版本。旧脚本依旧布局和私有输入，是源码快照，不是可直接运行命令；新隔离目录重绑定并先审常量。
- evidence/deliverables/licenses：精简证明、原/候选十字、成品静态样本、报告和许可，静态渲染不是游戏截图。
- closeout：哈希归档索引、精确计划、回收凭证与保护检查，最终报告记实际范围。

不把intake.accept_previous()或部署当审计：它们写验收/状态或安装。用独立只读报告/验证器并明确改路径。

## 长期恢复与清理范围

当前 `INPUT_PATH`保完整语义台账、原/成字段、原生轨迹、历史状态、修改开源子集、库存及报告。复制清单绑定旧路径/摘要，快照绝对路径是来源，不是活跃链接。

较早审计在解析报告下Makai_Adoration_NS_20261207_v1_1_0_r3、Makai_Captivation_NS_20261207_v1_1_0_r3、Makai_Temptation_NS_20261207_v1_1_0_A、Makai_Serif_NS_20261207_v1_1_1。

只回收四个Makai临时树及冗余ZIP/被取代候选。三NSP在 `INPUT_PATH<edition directory>`与源摘要相同；魔性旧RAR不在旧路径，但完成目录NSP匹配，临时source_container只是冗余派生，不恢复/移动原件。原游戏/译档、正式及旧验收成品、共享字源、Eden安装/备份、其他游戏和提取结果全保护，不还日文、不重建/覆盖成品。

首清理包装在读计划前停止，因PowerShell5.1把无BOM中文路径当ANSI；13目标仍在且无Shell凭证。存BOM、重新封存后再执行。这是包装编码问题，不是补丁/资源故障。
