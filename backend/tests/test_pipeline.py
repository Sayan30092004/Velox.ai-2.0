import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import PipelineError, _chunk_text, _validate_youtube_url


class PipelineUtilityTests(unittest.TestCase):
    def test_chunk_text_preserves_content(self):
        source = ("A useful paragraph. " * 400).strip()
        chunks = _chunk_text(source, 2000)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(chunks))
        self.assertLessEqual(max(map(len, chunks)), 2000)

    def test_youtube_url_accepts_supported_domains(self):
        self.assertEqual(
            _validate_youtube_url("https://www.youtube.com/watch?v=abc123"),
            "https://www.youtube.com/watch?v=abc123",
        )

    def test_youtube_url_rejects_unrelated_domains(self):
        with self.assertRaises(PipelineError):
            _validate_youtube_url("https://example.com/video")


if __name__ == "__main__":
    unittest.main()
