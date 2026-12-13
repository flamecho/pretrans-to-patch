# クロノスタシア（PSP）

保留本作真实 MES 命令解析、地址表验证、RES 和缓存索引算法。只读取用户提供的已解包资源，
不修改 ISO/EBOOT。输出源摘要、原始命令十六进制、文本操作数和地址/ID，便于继续建立补丁记录。
能解析文本操作数不代表已经判定正文、名字或菜单的显示角色。

从此目录运行（Python 3.11+，标准库）：

```text
python tool.py RES.MES --kind mes-archive --output mes-index.json --extract-dir mes-members
python tool.py mes-members/00000.bin --kind script --output script-records.json
python tool.py RES.BIN --kind res-archive --output res-index.json
python tool.py cached-index.bin --kind cached-index --output cache-index.json
```

参数中的文件名只是示例；`--kind` 必须依据实际资源结构选择。导出成员用数字文件名，原名保留在 JSON，
不信任资源内路径。目录和 JSON 必须不存在。缓存表记录不能拿来代替包内索引，重建时需同时验证二者。
当前公开整理只做合成 CPU 验证，未重新运行游戏。
