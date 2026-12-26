"""folder-tidy의 완성 기준.

사용자가 쓰는 명령(python3 -m folder_tidy)만 실행하고 내부 구현은 들여다보지 않는다.
모든 파일은 테스트마다 새로 만드는 임시 폴더 안에만 만든다.
"""

import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MARCH = datetime(2024, 3, 15, 12).timestamp()
JULY = datetime(2025, 7, 15, 12).timestamp()


class FolderTidyTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "내 폴더"
        self.root.mkdir()

    def add(self, name, content="내용", when=MARCH):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        os.utime(path, (when, when))
        return path

    def run_tool(self, *args, folder=None):
        return subprocess.run(
            [sys.executable, "-m", "folder_tidy", str(folder or self.root), *args],
            cwd=REPO,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            capture_output=True,
            encoding="utf-8",
            timeout=30,
        )

    def run_ok(self, *args):
        result = self.run_tool(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def files(self):
        """숨김 항목을 뺀 {상대 경로: 내용}. 도구의 기록 파일은 숨김이어야 한다."""
        found = {}
        for path in self.root.rglob("*"):
            relative = path.relative_to(self.root)
            if path.is_file() and not any(part.startswith(".") for part in relative.parts):
                found[relative.as_posix()] = path.read_text(encoding="utf-8")
        return found

    def test_기본은_미리보기라서_아무것도_바꾸지_않는다(self):
        self.add("사진.jpg")
        before = sorted(self.root.rglob("*"))

        result = self.run_ok()

        self.assertEqual(sorted(self.root.rglob("*")), before)
        self.assertIn("사진.jpg", result.stdout)
        self.assertIn("이미지/2024-03", result.stdout)

    def test_apply는_종류와_수정한_달로_옮긴다(self):
        self.add("사진.jpg", "a")
        self.add("그림.PNG", "b", JULY)
        self.add("보고서.pdf", "c")
        self.add("영상.mp4", "d")
        self.add("노래.mp3", "e")
        self.add("묶음.zip", "f")
        self.add("모르는것.xyz", "g")
        self.add("확장자없음", "h")

        self.run_ok("--apply")

        self.assertEqual(
            self.files(),
            {
                "이미지/2024-03/사진.jpg": "a",
                "이미지/2025-07/그림.PNG": "b",
                "문서/2024-03/보고서.pdf": "c",
                "영상/2024-03/영상.mp4": "d",
                "음악/2024-03/노래.mp3": "e",
                "압축/2024-03/묶음.zip": "f",
                "기타/2024-03/모르는것.xyz": "g",
                "기타/2024-03/확장자없음": "h",
            },
        )

    def test_옮겨도_수정_시각은_그대로다(self):
        self.add("사진.jpg")

        self.run_ok("--apply")

        moved = self.root / "이미지/2024-03/사진.jpg"
        self.assertEqual(moved.stat().st_mtime, MARCH)

    def test_같은_이름이_있으면_덮어쓰지_않고_번호를_붙인다(self):
        self.add("이미지/2024-03/사진.jpg", "원래 있던 것")
        self.add("이미지/2024-03/사진 (1).jpg", "이것도 있던 것")
        self.add("사진.jpg", "새로 온 것")

        self.run_ok("--apply")

        self.assertEqual(
            self.files(),
            {
                "이미지/2024-03/사진.jpg": "원래 있던 것",
                "이미지/2024-03/사진 (1).jpg": "이것도 있던 것",
                "이미지/2024-03/사진 (2).jpg": "새로 온 것",
            },
        )

    def test_하위_폴더와_숨김_파일과_링크는_건드리지_않는다(self):
        self.add("프로젝트/코드.txt")
        self.add(".설정")
        outside = self.root.parent / "바깥.jpg"
        outside.write_text("바깥", encoding="utf-8")
        link = self.root / "링크.jpg"
        link.symlink_to(outside)
        self.add("메모.txt")

        self.run_ok("--apply")

        self.assertTrue((self.root / "프로젝트/코드.txt").is_file())
        self.assertTrue((self.root / ".설정").is_file())
        self.assertTrue(link.is_symlink())
        self.assertEqual(outside.read_text(encoding="utf-8"), "바깥")
        self.assertTrue((self.root / "문서/2024-03/메모.txt").is_file())

    def test_두_번_실행해도_결과가_같다(self):
        self.add("사진.jpg")
        self.run_ok("--apply")
        after_first = self.files()

        self.run_ok("--apply")

        self.assertEqual(self.files(), after_first)
        self.assertEqual(list(after_first), ["이미지/2024-03/사진.jpg"])

    def test_undo는_마지막_정리를_되돌린다(self):
        self.add("이미지/2024-03/사진.jpg", "원래 있던 것")
        self.add("사진.jpg", "a")
        self.add("보고서.pdf", "b")
        before = self.files()
        self.run_ok("--apply")
        self.assertNotEqual(self.files(), before)

        self.run_ok("--undo")

        self.assertEqual(self.files(), before)

    def test_옮길_것이_없던_실행_뒤에도_되돌릴_수_있다(self):
        self.add("사진.jpg")
        before = self.files()
        self.run_ok("--apply")
        self.run_ok("--apply")

        self.run_ok("--undo")

        self.assertEqual(self.files(), before)

    def test_undo도_그사이_생긴_파일을_덮어쓰지_않는다(self):
        self.add("사진.jpg", "옛것")
        self.run_ok("--apply")
        self.add("사진.jpg", "새것")

        result = self.run_tool("--undo")

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("사진.jpg", result.stdout + result.stderr)
        self.assertEqual(
            self.files(), {"사진.jpg": "새것", "이미지/2024-03/사진.jpg": "옛것"}
        )

    def test_되돌릴_것이_없으면_알려주고_아무것도_바꾸지_않는다(self):
        self.add("사진.jpg")

        result = self.run_tool("--undo")

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("되돌릴", result.stdout + result.stderr)
        self.assertEqual(self.files(), {"사진.jpg": "내용"})

    def test_없는_폴더는_오류로_알려준다(self):
        result = self.run_tool("--apply", folder=self.root / "없는 폴더")

        self.assertEqual(result.returncode, 2)
        self.assertIn("없는 폴더", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
