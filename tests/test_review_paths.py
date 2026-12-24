import unittest
from scripts.review_paths import alerts


class ReviewPathsTest(unittest.TestCase):
    def test_changes_in_both_directions(self):
        regular = b"100644 blob a"
        paths = {"docs/.Cursor/rules/a": regular, ".github/workflows/a": regular,
                 "nested/AGENTS.md": regular, "link": b"120000 blob b",
                 "submodule": b"160000 commit c", "run": b"100755 blob d",
                 "requirements.txt": regular, "scripts/review_paths.py": regular}
        self.assertEqual(list(alerts({}, paths)), sorted(paths))
        self.assertEqual(list(alerts(paths, {})), sorted(paths))
        self.assertEqual(list(alerts(paths, paths)), [])

    def test_modified(self):
        self.assertEqual(list(alerts({"app.py": b"100644 blob a"},
                                     {"app.py": b"100644 blob b",
                                      "docs/page.md": b"100644 blob c"})), ["app.py"])
