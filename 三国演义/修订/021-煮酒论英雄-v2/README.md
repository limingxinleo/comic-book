# 021 煮酒论英雄 V2 · 第三卷

基于毛本《三国演义》第二十一回公版原作，重制为12页A4竖幅彩色日漫。旧021源与既有发布版未改变。45张独立新原画（含封面），正文11页65话5叙，六种正文布局。采用原批准角色造型，原画无文字，后置有尾人物气泡。后园种菜、青梅煮酒、闻雷失箸、关张赶来、玄德离许、袁术败亡名场面真实具身演出。

- [剧情及底本](剧情与分镜.md)
- [分镜源稿](分镜.txt)
- [逐格提示词](提示词.md)
- [逐页制作验收](日漫分镜验收.md)
- [机械及逐页哈希验收JSON](日漫分镜验收.json)
- [阅读版](../output/03-官渡风云/021-煮酒论英雄-v2.md)

## 构建

依赖 Python、Pillow、PyMuPDF 及 Noto Sans CJK 字体。参见 scripts/requirements.txt。

```sh
python scripts/check_story_manga.py 分镜.txt
sh scripts/render.sh --work-dir . --dpi 300 --font /usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc --font-index 2
```

输出位于 tmp/build/pdf、tmp/build/reading 与 tmp/预览，临时打印母版不纳入主仓源目录。两次独立300 DPI构建逐页匹配内嵌JPEG SHA-256和阅读源JPEG字节；阅读PDF为180 DPI，阅读源JPEG归档质量88、4:4:4，PDF质量78、4:2:0。实际PDF逐页目视通过制作检查，主审应再次逐页复核后最终验收。
