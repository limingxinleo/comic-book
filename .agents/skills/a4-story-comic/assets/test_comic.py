"""Integration tests for the actual CLI with generated, non-story fixture images."""
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile
import unittest

import fitz
from PIL import Image, ImageDraw

ASSETS=Path(__file__).resolve().parent


class ComicBuildTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work=Path(self.temp.name)
        art=self.work/"原画"
        art.mkdir()
        for i,col in enumerate(("red","green","blue"),1):
            im=Image.new("RGB",(640,800),col)
            ImageDraw.Draw(im).rectangle((80,80,400,500),fill="yellow")
            im.save(art/f"{i:02}.jpg")

    def run_build(self,story,dpi=None):
        (self.work/"分镜.txt").write_text(story,encoding="utf-8")
        # Use the same portable entrypoint as the skill, from a clean work directory.
        cmd=["sh",str(ASSETS/"render.sh")]
        if dpi is not None:
            cmd += ["--dpi",str(dpi)]
        return subprocess.run(cmd,cwd=self.work,capture_output=True,text=True,
                              env={**os.environ,"PYTHON":sys.executable})

    def test_sample(self):
        result=self.run_build((ASSETS/"分镜.txt").read_text(),100)
        self.assertEqual(result.returncode,0,result.stderr)
        with fitz.open(self.work/"tmp/build/pdf/火烧连营.pdf") as doc:
            self.assertEqual(len(doc),2)
            self.assertTrue(all(abs(p.rect.width-595.276)<.02 and abs(p.rect.height-841.89)<.02 for p in doc))

    def test_full_book_all_commands(self):
        story="封面 云端测试 测试系列 01 0.5 0.5\n"
        for i in range(1,12):
            story+=f"""页 场景{i}
格 02 .5 .5 1 28,46 567,46 567,440 28,410
格 03 .25 .75 1.15 28,410 567,440 567,797 28,797
叙 42 60 中文测试/第二行
话 400 240 350 280 角色 你好！/再见！
声 200 390 -12 30 咔嚓
"""
        result=self.run_build(story)
        self.assertEqual(result.returncode,0,result.stderr)
        tmp=self.work/"tmp"
        with fitz.open(tmp/"build/pdf/云端测试.pdf") as doc:
            self.assertEqual(len(doc),12)
            self.assertTrue(all(abs(p.rect.width-595.276)<.02 and abs(p.rect.height-841.89)<.02 for p in doc))
            self.assertTrue(all(len(p.get_images())==1 for p in doc))
        previews=sorted((tmp/"预览").glob("*.png"))
        self.assertEqual([p.name for p in previews],[f"{i:02}.png" for i in range(1,13)])
        with Image.open(previews[1]) as im:
            self.assertEqual(im.size,(900,1273))
            self.assertGreater(len(im.getcolors(1_000_000)),100)
        md=tmp/"build/reading/云端测试/云端测试.md"
        self.assertLess(md.stat().st_size,10_000_000)
        links=re.findall(r"\]\(([^)]+)\)",md.read_text())
        self.assertEqual(links,[f"pages/{i:02}.jpg" for i in range(1,13)])
        self.assertTrue(all((md.parent/link).is_file() for link in links))
        # A shorter valid rebuild must not retain stale page previews/reading images.
        short="封面 云端测试 测试系列 01 .5 .5\n页 场景\n"
        result=self.run_build(short,100)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(len(list((tmp/"预览").glob("*.png"))),2)
        self.assertEqual(len(list((md.parent/"pages").glob("*.jpg"))),2)
        before=(tmp/"build/pdf/云端测试.pdf").read_bytes()
        result=self.run_build(short+"格 99 .5 .5 1 28,46 567,46 567,797\n",100)
        self.assertNotEqual(result.returncode,0)
        self.assertIn("分镜.txt:3",result.stderr)
        self.assertEqual((tmp/"build/pdf/云端测试.pdf").read_bytes(),before)

    def test_invalid_storyboard(self):
        for story,line in [
            ("页 测试\n",1),
            ("封面 测试 系列 01 0.5 0.5\n页 场景\n话 20 20 100 100 人 对白\n",3),
            ("封面 测试 系列 01 0.5 0.5\n页 场景\n格 01 2 .5 1 20,20 200,20 200,200\n",3),
            ("封面 测试 系列 01 0.5 0.5\n页 场景\n声 200 200 nan 30 咔\n",3),
        ]:
            with self.subTest(story=story):
                result=self.run_build(story,100)
                self.assertNotEqual(result.returncode,0)
                self.assertIn(f"分镜.txt:{line}",result.stderr)


if __name__=="__main__":
    unittest.main()
