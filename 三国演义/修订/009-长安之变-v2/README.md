# 009 长安之变 V2

据公版毛本第九回重制，A4竖幅12页全彩日漫，43格独立原画（含封面），70个有尾角色气泡、8段必要时空旁白，全11页正文均有对白。固定原批准角色；以表情与动态动作推进故事，尤其第6页吕布举诏及董卓惊退、第9页骑马追逐、第11页王允拒走均有独立动作与反应画面。双300 DPI独立构建逐页哈希一致；实际成品12页全册审阅通过。保留旧版，待整卷验收后同名替换原Tag。

- [底本与剧情](剧情与分镜.md)
- [分镜](分镜.txt)
- [逐格提示词](提示词.md)
- [逐页验收](日漫分镜验收.md)
- [验收JSON](日漫分镜验收.json)
- [阅读版](../output/01-乱世初起/009-长安之变-v2.md)

```sh
python scripts/check_story_manga.py 分镜.txt
sh scripts/render.sh --font /usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc --font-index 2
```
