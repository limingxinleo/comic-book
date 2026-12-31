# 第002集《鞭督邮与宫廷之争》重制版 V2

公版毛本第二回改编，沿用已批准第一版固定人物形象及095新漫画分镜规范，全部36张独立原画（封面1张、正文35格），12页全彩 A4。62个有尾真实角色对白、6段必要时空旁白。不同景别、人物表情与因果镜头构成叙事，保留必要无字动作格。所有原图、中文排版脚本与中文对白均可独立重建。

- [剧情与分镜](剧情与分镜.md)
- [原画提示词](提示词.md)
- [日漫分镜验收](日漫分镜验收.md)
- [阅读版](../output/01-乱世初起/002-鞭督邮与宫廷之争-v2.md)

```sh
python3 -m pip install -r scripts/requirements.txt
sh scripts/render.sh --work-dir . --dpi 300 --font /usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc --font-index 2
```

整卷验收后同名替换原 sanguo-vol-01 Release/Tag，提供整卷和单集300 DPI A4打印PDF。未完成前不会提前删除旧Tag。
