import unittest
from pathlib import Path

from iserv_mcp.letters import parse_letter_detail, parse_letter_list

FIXTURE = Path(__file__).parent / "fixtures"
LETTER = "11111111-1111-4111-8111-111111111111"
CHILD = "22222222-2222-4222-8222-222222222222"


class LetterListTests(unittest.TestCase):
    def test_reads_inbox_rows(self) -> None:
        letters = parse_letter_list((FIXTURE / "inbox.html").read_text(encoding="utf-8"))

        self.assertEqual(len(letters), 2)
        first = letters[0]
        self.assertEqual(first.title, "Ausflug entfällt morgen")
        self.assertEqual(first.child, "Kim Beispiel")
        self.assertEqual(first.sender, "Alex Beispiel")
        self.assertEqual(first.recipient, "Persönlich")
        self.assertEqual(first.published_at, "2026-12-07T15:21")
        self.assertTrue(first.unread)
        self.assertEqual(first.letter_uuid, LETTER)
        self.assertEqual(first.child_uuid, CHILD)
        self.assertFalse(letters[1].unread)
        self.assertEqual(letters[1].additional_senders, "Robin Beispiel")

    def test_reads_letter_body_and_attachment(self) -> None:
        letter = parse_letter_detail(
            (FIXTURE / "letter.html").read_text(encoding="utf-8"),
            LETTER,
            CHILD,
        )

        self.assertEqual(letter.title, "Ausflug entfällt morgen")
        self.assertEqual(letter.metadata["Kind"], "Kim Beispiel")
        self.assertEqual(letter.metadata["Absender"], "Alex Beispiel")
        self.assertIn("morgen", letter.body)
        self.assertEqual(letter.attachments, [{"name": "Hinweis.pdf", "href": "/iserv/file/hinweis.pdf"}])
        self.assertEqual(letter.receipt_uuid, "33333333-3333-4333-8333-333333333333")
        self.assertTrue(letter.confirmable)
        self.assertNotIn("fixture-token", str(letter.to_dict()))


if __name__ == "__main__":
    unittest.main()
