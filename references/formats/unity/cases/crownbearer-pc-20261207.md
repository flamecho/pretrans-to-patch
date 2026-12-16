# 冠を持つ神の手 Unity版：PC，2026-12-07验收

用户验收v5并授权归档/回收，user_accepted:true；代理未启动游戏或执行目标方法，runtime_tested:false，不意味着全路线/GPU覆盖。本例方法、行ID、字体、对象和UI时序仅限此构建。

## 成品和保留输入

- Windows PC，Unity6000.5.1f1、Utage4.2.8、Mono；明确PC目标优先于旧工作区Switch移植惯例。
- 成品 `INPUT_PATH Unity版_简体中文补丁_20261207_v5.zip`，49,777,520字节；SHA256 `2dfea66ffb7f293daa51d194add29e2758cc17a5fb50a3d23739955acd0c4342`，v1–v4/报告/校验保历史。
- 打补丁副本 `INPUT_PATH]冠を持つ神の手 Unity版\The_Hand_of_the_Crownbearer`原样保留，结项不还原覆盖。
- 原ZIP曾在 `INPUT_PATH]冠を持つ神の手 Unity版.zip`，摘要 `9dbbfd973d0738fedb161e4a5fe10a8839b7fe7866bca306e157250122a7f83e`；结项不在此路径、现位置未知，原在所有回收外，没恢复/重建。原source、译ZIP/SQLite、共享许可字体、本地依赖和独立原/修订备份保留。
- 译源自述未校对DeepSeek-V4.1-Flash机器翻译，本次补译/明显修正不称全面逐行审校。图片、贡献者名和原假名键盘保留/排除。
- 长期 `INPUT_PATH`有哈希索引全文/IL/源码，retention-and-recovery.json及回收凭证记真实路径；未来只恢复审计到新目录。

## 序列化和显示合同

sharedassets0.assets章对象795有44设置网格，book796有26脚本网格，797场景引用。整行和展开模板缓存可含不同但合法宏，各自保留并重算UTF-16单位总长；原Localize已有过期总长，专用检查明确记录源异常。

覆盖40,778正文+14输入问题、9,100补充准备字段、436变化序列化UI。按原生窗口证据审62 Br/Next连续页组含五字名；CPU度量不是实际Unity/GPU步进。字体、正文、排版及后续姓名标点/人称各自冻结。

NameTbl.chara、CharaTbl.name、speaker键和资源ID是内部身份，AdvCommandCharaNumConvet比较原日文。仅显示转换保键；TextGet.tbl布尔管隐藏姓名，不能一律当显示许可，以表/列白名单限范围。准确别名/守卫避免声→声音重复增长。

## 用户反馈与验收修复

1. **选择后卡加载**：日志重复不存在op_1_是，原EXSelect在target空时由文字生成op_1_はい；av空又把显示文字填工作变量。v2以稳定SelectTbl键恢复原回退含动态人物，明确target/value与未知生成行透传不改。解释真实保存IL、声明引擎替身，覆盖3,449行/3,812上下文，复现1,967坏目标上下文。原本缺label记录保留，不造路线。
2. **默认名仍日文**：资源已有雷哈特，起名界面实际读存档PlayerSystemName。v3仅OnEnable将确切旧默认レハト改雷哈特，其他自定义保，原确认流程保存选择，不直接迁移存档。
3. **命名后右菜单隐藏**：原行为非回归，Op122隐藏、Op480恢复，截图对应Op176；未发布的提前恢复草案撤回，最终方法/时序同源。
4. **姓名等号**：v4把75显示行103个U+FF1D姓间分隔改用户U+00B7，加Localize镜像/12托管别名。原中点、日文键、控制等号、分支和换行位置不改。
5. **三个自称选项**：按最终用户要求，v5分别显示我的名字是……（僕/私/俺）、设置我（僕/私/俺），正文三个展开均我，储存ME/PlayerSystemME仍僕/私/俺。审九行、六赋值路径、25自定义保护和全选择上下文。注记不当人称存储，未知自定义透传，不换条件/回放身份。

另日志有未改原生方法的关系图Boolean.Parse异常，原因未定，不称已修、不据此改存档；与v5验收分开保留。

## 字库

批准圆体正文/UI寒蝉Regular400，黑体UI思源Medium500，细宋UI思源ExtraLight250，辅助思源黑Regular400。十字来自真原/重开候选图集，FaceInfo/样式/材质/表面尺寸保；字源/许可留共享Crownbearer_PC_candidates_20261207。

最终原文注记暴露五个新TMP均缺僕U+50D5。v5用同批准轮廓/原生栅格/SDF，在已证空尾矩形每face加一格；图集尺寸、旧character/glyph/used-rect前缀、度量及新padding矩形外所有像素不变。新CMap和最终glyph覆盖分开。对象804/805/809/811及resources477、纹理ID/字号/padding限本例。

verify_tmp_sparse_append.py除无资源负控，还前测五个真实保存追加；它验证标准化树和已解Alpha8，不是通用Unity读取器/构建器。

## 工具归档与恢复

案例留历史py/cs、提取/排版/字体、真IL CPU解释和检查、精简验收/来源/预览、哈希清单与回收凭证。SOURCE-NOTES.md记依赖/恢复，不原地跑构建或活复制安装，路径/数量/修订序及被拒草案都限本作。

官方Mono.Cecil0.11.6包/来源与本地编译工具留技能外；目标DLL只读，不载入执行。独立检查原元数据、非目标规范IL、栈/分支合流及新增引用解析。

最终PC五文件覆盖无安装器/无关程序/整游戏。检查真实ZIP CRC/清单摘要、保存资源/DLL、稀疏像素及隔离备份/覆盖/恢复。完整脚本/译稿/SQLite/游戏DLL/图集/成品ZIP不附技能，清理不改已装五文件v5组合。

通用方法见[Mono显示/状态](../details/unity-mono-display-and-state.md)、[选择身份](../../../choice-identity-and-branch-validation.md)、[Utage网格/TMP](../details/utage-unity-tmp-workflow.md)、[稀疏字形保护](../../../native-font-regression-and-sparse-fill.md)。
