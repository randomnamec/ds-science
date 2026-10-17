"""Optional studio images must not show broken or obsolete archive previews."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

STUDIO = Path(__file__).resolve().parents[2] / 'packages/dsh-science-workbench/skills/science-figure-style/plottie'
sys.path.insert(0, str(STUDIO))
import studio_hub
from ui_theme import reference_preview


class StudioPreviewTest(unittest.TestCase):
    def test_reference_image_and_missing_image_have_explicit_responses(self):
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / 'figure.webp'
            image.write_bytes(b'owned-reference-fixture')
            self.assertEqual(reference_preview(image), (b'owned-reference-fixture', 'image/webp'))
            data, mime = reference_preview(Path(directory) / 'missing.webp')
            self.assertTrue(mime.startswith('image/svg+xml'))
            self.assertIn('此安装包未附此预览', data.decode())
            self.assertNotIn('plottie', data.decode().lower())

    def test_hub_resolves_current_previews_without_loading_legacy_archive_captions(self):
        with tempfile.TemporaryDirectory() as current, tempfile.TemporaryDirectory() as legacy:
            def preview(root):
                path = Path(root) / 'plot-volcano/previews/volcano_37292_compare.png'
                path.parent.mkdir(parents=True)
                path.write_bytes(b'owned-comparison-fixture')
                return path
            preview(legacy)
            with patch.object(studio_hub, 'SKILLS_ROOT', Path(current)), patch.object(studio_hub, 'DEV_ARCHIVE_SKILLS', Path(legacy)):
                self.assertIsNone(studio_hub._resolve_preview_path('plot-volcano', 'volcano', 'volcano_37292'))
                path = preview(current)
                self.assertEqual(studio_hub._resolve_preview_path('plot-volcano', 'volcano', 'volcano_37292'), path)


if __name__ == '__main__':
    unittest.main()
