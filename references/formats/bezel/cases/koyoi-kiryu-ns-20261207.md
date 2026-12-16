# 今宵綺龍・千影・雪之丞NS：stream/姓名白名单/横画三个独立修订

本体010068300E08E000、更新1.2.1、三个DLC，32运行资源。与[雅・京牙・沙門分册](koyoi-miyabi-ns-20261208.md)原生/字体合同可做同源对照，但剧本路由、title IDs、DLC和Chinese扩展map分别构建，不能直接复制载荷。

## 启动与目录顺序

早期BEA append-only rewrite虽每offset可随机访问，实际native stream要求按目录序。修订原始encoded payload顺序、嵌套BNTX在BEA中绝对对齐及FLYT txt1 reserved/text capacity，不能只有readback unpack成功。v0.1.5继续保持已证启动修复，字体变化不应使它回退。

## 姓名v0.1.3失败与v0.1.4真实回归

原ARM64 converter使用6592项日文UTF-16白名单，不含ASCII A-Z/a-z/0-9；Alice和abc12变全角问号。v0.1.3只给新增汉字绕过转换，模型替身没覆盖ASCII排除，不能再作为正常输入结论。

v0.1.4 actual Lua5.2执行正式ZIP bytes接原ARM64 converter/predicate及表：124项姓/名英数字、28混合名、1175汉字通过。只日语/汉化槽按native cmap可显示集合放行，保留control/#/纯空白/不支持字符检查、5字限制、取消/空名/角色重名/存档入口；英语槽原政策保持。仅nameentry.lua更改，其他32 Lua成员compressed/decoded bytes和31 runtime资源保持。

## 横画B档v0.1.5

source思源宋体Bold700、50px/common baseline47，8×sample；纵向每侧扩5sample像素即每侧0.625px、横画约增厚1.25px，fill/stroke分别处理，1.5px灰阶128浅边。7531汉字更新，757英数字/标点保留，8288映射/全部bearing/width/advance/line-height和非texture bytes保持。51批准sample decoded pixels/metrics等于成品。具体值只属于该批准方案。

262脚本57010display、60093 voice相关command、141282 non-display operands、1395UI位置冻结；五字姓名压力、最多3行/1270units属本作geometry。所有32最终资源hash和BEA stream/native font/layout格式回读，`runtime_tested:false`，字体外观确认不算全游戏实测。

## 源码

- [native BEA stream](../../../../scripts/materials/objects/e0/e06c58a33405ac9e3e981c21d73d810bf34e038dacdc27e999cc8532f39353b3.py)
- [实际converter](../../../../scripts/materials/objects/b8/b81355e8346701e6977353d77e0e37e4046802a5213d0b9767978a2c88b153ff.py)
- [字体覆盖驱动的输入策略](../../../../scripts/materials/objects/61/61270b064893f64db4917b8807fa8453555599a65b8b15683a43c2cef6c38ee8.py)
- [B字库方向性加粗](../../../../scripts/materials/objects/e0/e07f46ed98f897057528da93d10c0c363bcecaaded851eaeeabac2f5af638a23.py)

v0.1.4真因与输入边界

v0.1.5外观及全量保持证据
