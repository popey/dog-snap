"""Regression tests for the updater's null-version and downgrade failure modes."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tools/update-version.py"
spec = importlib.util.spec_from_file_location("update_version", SCRIPT)
updater = importlib.util.module_from_spec(spec)
spec.loader.exec_module(updater)


class UpdateVersionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.recipe = Path(self.directory.name) / "snapcraft.yaml"
        self.original = (
            "name: dog\nversion: '0.9.8'\nparts:\n  dog:\n"
            "    source: https://github.com/l1a/dog/archive/refs/tags/v$CRAFT_PROJECT_VERSION.tar.gz\n"
        )
        self.recipe.write_text(self.original)

    def test_newer_version_changes_only_version_line(self):
        outputs = updater.update(self.recipe, "v0.10.0", apply=True)
        self.assertEqual(outputs["needs_update"], "true")
        self.assertEqual(outputs["tag"], "v0.10.0")
        self.assertEqual(self.recipe.read_text(), self.original.replace("'0.9.8'", "'0.10.0'"))

    def test_dry_run_does_not_write(self):
        self.assertEqual(updater.update(self.recipe, "v1.0.0")["needs_update"], "true")
        self.assertEqual(self.recipe.read_text(), self.original)

    def test_same_or_older_release_cannot_downgrade(self):
        for tag in ("v0.9.8", "v0.1.0", "v0.9.7"):
            with self.subTest(tag=tag):
                self.assertEqual(updater.update(self.recipe, tag, apply=True)["needs_update"], "false")
                self.assertEqual(self.recipe.read_text(), self.original)

    def test_invalid_tags_do_not_touch_recipe(self):
        for tag in ("", "null", "0.9.9", "vnull", "v0.9.9-rc.1", "v0.9.9+build",
                    "v00.9.9", "v0.9.9\nneeds_update=true", "v0.9.9;echo bad"):
            with self.subTest(tag=tag):
                with self.assertRaises(ValueError):
                    updater.update(self.recipe, tag, apply=True)
                self.assertEqual(self.recipe.read_text(), self.original)

    def test_invalid_or_missing_current_version_is_rejected(self):
        for text in ("name: dog\n", "version: null\n", "version: 0.9.8\nversion: 0.9.9\n"):
            with self.subTest(text=text):
                self.recipe.write_text(text)
                with self.assertRaises(ValueError):
                    updater.update(self.recipe, "v1.0.0", apply=True)
                self.assertEqual(self.recipe.read_text(), text)

    def test_quoted_and_unquoted_recipe_versions(self):
        for value in ("0.9.8", "'0.9.8'", '"0.9.8"'):
            with self.subTest(value=value):
                self.recipe.write_text(f"version: {value}\n")
                self.assertEqual(updater.update(self.recipe, "v0.9.9")["current_version"], "0.9.8")


if __name__ == "__main__":
    unittest.main()
