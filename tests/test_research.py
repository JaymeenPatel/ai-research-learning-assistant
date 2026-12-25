"""Offline checks for the data passed to the browser studio."""

import base64
import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from langchain_core.runnables import RunnableLambda
from pypdf import PdfWriter

import research


def attachment(data, name="chapter.txt"):
    return {"name": name, "bytes": base64.b64encode(data).decode()}


class StudioTest(unittest.TestCase):
    def setUp(self):
        self.request = {
            "topic": "",
            "focus": "Explain for beginners",
            "difficulty": "Medium",
            "model": "Groq",
            "file": attachment(b"Water flows downhill."),
        }

    def test_study_workflow(self):
        def reply(prompt):
            text = prompt.to_string()
            self.assertIn("Water flows downhill.", text)
            self.assertIn("Explain for beginners", text)
            if "multiple choice" in text:
                self.assertIn("10 Medium", text)
                return '[["Flows where?", ["Downhill", "Uphill"], 0, "Gravity."]]'
            if "flashcards" in text:
                return '```json\n[["Water", "H2O"]]\n```'
            if "Question: Why?" in text:
                return "Gravity."
            return "## Summary\n\nExample"

        model = RunnableLambda(reply)
        report = research.create_report(self.request, model)
        self.assertEqual(report["topic"], "chapter")
        research.study_materials(report, ["flashcards", "quiz"], model)
        self.assertEqual(report["cards"], [["Water", "H2O"]])
        self.assertEqual(report["checks"][0][2], 0)
        self.assertIn("Downhill — Gravity.", report["quiz"])
        self.assertNotIn("projects", report)
        research.ask(report, "Why?", model)
        public = research.public_report(report)
        self.assertNotIn("context", public)
        self.assertIn("Gravity.", public["chat"][0][1])
        self.assertIn("<h2>Summary</h2>", public["html"]["summary"])

    def test_markdown_fallback_and_inert_html(self):
        result = {
            "summary": "<script>alert(1)</script>",
            "flashcards": "**Term**: definition",
            "quiz": '[["Question", ["A", "B"], 7, "Out of bounds"]]',
            "chat": [("Hello", "![remote](https://example.org/image.png)")],
        }
        research.prepare_practice(result)
        self.assertNotIn("cards", result)
        self.assertNotIn("checks", result)
        public = research.public_report(result)
        self.assertIn("<strong>Term</strong>", public["html"]["flashcards"])
        self.assertNotIn("<script", public["html"]["summary"])
        self.assertNotIn("<img", public["chat"][0][1])

    def test_uploads(self):
        text, source = research.extract_file_text(
            attachment(b"Title " * 3000, "notes.md")
        )
        self.assertEqual((len(text), source), (10000, "notes.md"))
        writer = PdfWriter()
        writer.add_blank_page(width=300, height=200)
        data = io.BytesIO()
        writer.write(data)
        for file in [
            attachment(data.getvalue(), "blank.pdf"),
            attachment(b""),
            attachment(b"notes", "notes.exe"),
        ]:
            with self.assertRaises(research.InputError):
                research.extract_file_text(file)

    def test_reference_fallback(self):
        del self.request["file"]
        self.request["topic"] = "Gravity"
        with patch(
            "research.requests.get", side_effect=research.requests.RequestException
        ):
            report = research.create_report(
                self.request, RunnableLambda(lambda _: "Answer")
            )
        self.assertEqual(report["source"], "AI knowledge")

    def test_discover_lessons(self):
        root = Path(__file__).resolve().parents[1]
        lessons = json.loads((root / "ui/lessons.json").read_text())
        self.assertEqual(len({item["id"] for item in lessons}), 8)
        for item in lessons:
            self.assertTrue((root / "ui" / "art" / (item["id"] + ".svg")).is_file())
            self.assertTrue(research.valid_question(item["check"]))
            self.assertTrue(item["cards"])
            self.assertIn("summary", research.public_report(item)["html"])


if __name__ == "__main__":
    unittest.main()
