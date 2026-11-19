"""Regression checks for the M9 immutable approval input boundary."""
import unittest
from pydantic import ValidationError

from backend.orchestration.approved_playwright import ApprovalInput


class ApprovalInputTests(unittest.TestCase):
    def valid(self, **overrides):
        data = dict(revision="a" * 40, preview_file="demo/index.html",
                    test_id="order-status", expected_text="Approved")
        data.update(overrides)
        return ApprovalInput.model_validate(data)

    def test_valid_nested_html(self):
        self.assertEqual(self.valid().preview_file, "demo/index.html")

    def test_reject_traversal(self):
        for path in ("../index.html", "demo/../index.html", "/index.html",
                     "demo//index.html", "demo/./index.html", "demo/index.js"):
            with self.subTest(path=path), self.assertRaises(ValidationError):
                self.valid(preview_file=path)

    def test_reject_untrusted_revision(self):
        for revision in ("a" * 39, "A" * 40, "../" + "a" * 37):
            with self.subTest(revision=revision), self.assertRaises(ValidationError):
                self.valid(revision=revision)

    def test_reject_invalid_assertion(self):
        for text in ("", " ", " Approved", "Approved "):
            with self.subTest(text=text), self.assertRaises(ValidationError):
                self.valid(expected_text=text)

    def test_reject_extra_fields(self):
        with self.assertRaises(ValidationError):
            self.valid(approved_by="forged-user")

    def test_reject_wrong_field_types(self):
        with self.assertRaises(ValidationError):
            self.valid(test_id=123)


if __name__ == "__main__":
    unittest.main()
