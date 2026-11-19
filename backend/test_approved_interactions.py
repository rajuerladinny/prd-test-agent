import unittest
from pydantic import ValidationError
from backend.orchestration.approved_playwright import ApprovalInput


class InteractionContractTests(unittest.TestCase):
    base = dict(revision="1"*40, preview_file="demo/index.html", test_id="status", expected_text="Pending")

    def test_empty_or_omitted_steps_preserve_existing_snapshot(self):
        for extra in ({}, {"interactions": []}):
            saved = ApprovalInput(**self.base, **extra).model_dump(exclude_defaults=True)
            self.assertEqual(saved, self.base)

    def test_reject_invalid_or_oversized_sequences(self):
        for steps in ([{"action":"script"}], [{"action":"click"}], [{"action":"reload","test_id":"x"}],
                      [{"action":"text","test_id":"x","expected_text":" "}], [{"action":"reload"}]*17):
            with self.subTest(steps=steps), self.assertRaises(ValidationError):
                ApprovalInput(**self.base, interactions=steps)
