# 001 桃园结义 V2

基于毛本《三国演义》第一回公版原作，重制为12页A4竖幅彩色分镜漫画。旧001源文件未改变。固定刘关张、曹操、董卓等为旧版验收定稿造型；正文11页共37张独立新原画（含封面），38话、6叙，六种正文布局。完整排版及文字后置，不在原画生成文字。

- [剧情与分镜](剧情与分镜.md)
- [分镜源稿](分镜.txt)
- [逐格提示词及参考角色](提示词.md)
- [逐页制作验收](日漫分镜验收.md)
- [机械及逐页哈希验收JSON](日漫分镜验收.json)
- [阅读版](../output/01-乱世初起/001-桃园结义-v2.md)

## 构建

依赖 Python、Pillow、PyMuPDF 及 Noto Sans CJK 字体。参见 scripts/requirements.txt。

```sh
python scripts/check_story_manga.py 分镜.txt
sh scripts/render.sh --work-dir . --dpi 300 --font /usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc --font-index 2
```

输出位于 tmp/build/pdf、tmp/build/reading 与 tmp/预览，临时打印母版不纳入主仓源目录。两次独立构建已逐页匹配全部内嵌JPEG SHA-256、阅读源JPEG字节。实际PDF逐页目视通过制作检查；主审应再次逐页复核后方为最终验收。
