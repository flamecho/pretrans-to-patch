# 大正メビウスライン 大全 NS 1.0.1

Python 3.10+ 标准库即可。以本目录为基准，`python -B -X utf8 check.py --self-test` 进行纯内存合成测试，`--help` 查看参数。`--directory DIR` 只分析调用方提供的两个有效 MRG，`--config config.json` 指定包名及排除模板。输出按脚本统计，包含回想，不用于替代最终阅读稿。`python -B -X utf8 source/verify_refs.py DIR --details` 可检查成员、名札和分支，若提供 script_text 还会检查表结构。

使用已经核对的两个有效 MRG。此版不读取原始平台包，不包含游戏数据。详见[MRG 识别与版本边界](../../../references/formats/ogre-mrg.md)。

[阅读稿与回想映射](source/render.py) 接收项目目录，两个 MRG 放在 `input/` 内。默认只打印统计，传 `--publish` 后在项目内生成 `results/` 和 `evidence/`。两次检查共用 MZX0 解码器，原始包、版本合并与独立解码仍需另行核实。
