# 第007集《孙坚征荆州》重制版 V2

公版毛本第七回改编，沿用已经确定的固定人物形象及095新漫画分镜规范，41张独立原画（封面1、正文40），12页全彩 A4。69个真实角色对白、6段必要时空旁白。赵云救援、刘赵惜别、跨江征荆州、孙坚遇害及孙策悲痛等场面以独立动作、反应与表情构成可视因果。全部原画、中文排字及对白均可独立重建。

- [剧情与分镜](剧情与分镜.md)
- [原画提示词](提示词.md)
- [日漫分镜验收](日漫分镜验收.md)
- [阅读版](../output/01-乱世初起/007-孙坚征荆州-v2.md)

```sh
python3 -m pip install -r scripts/requirements.txt
sh scripts/render.sh --work-dir . --dpi 300 --font /usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc --font-index 2
```

整卷验收后同名替换原 sanguo-vol-01 Release/Tag，提供整卷及单集300 DPI A4打印PDF。未完成卷不会提前删除旧Tag。
