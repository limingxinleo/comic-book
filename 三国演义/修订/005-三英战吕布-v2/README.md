# 第005集《三英战吕布》重制版 V2

公版毛本第五回改编，沿用已批准人物形象及095新漫画分镜规范，41张独立原画（封面1张、正文40格），12页全彩 A4。61个真实角色对白、5段必要时空旁白。真实非血腥文学动作与人物反应构成三英战吕布名场面，不用旁白代替高潮。全部原画、中文排版与对白均可独立重建。

- [剧情与分镜](剧情与分镜.md)
- [原画提示词](提示词.md)
- [日漫分镜验收](日漫分镜验收.md)
- [阅读版](../output/01-乱世初起/005-三英战吕布-v2.md)

```sh
python3 -m pip install -r scripts/requirements.txt
sh scripts/render.sh --work-dir . --dpi 300 --font /usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc --font-index 2
```

整卷验收后同名替换原 sanguo-vol-01 Release/Tag，提供整卷及单集300 DPI A4打印PDF。未完成前不会提前删除旧Tag。
