import unittest

from iserv_mcp.pages import parse_module_page


class ModulePageTests(unittest.TestCase):
    def test_reads_main_text_and_drops_scripts(self) -> None:
        page = parse_module_page(
            """
            <html><head><title>Stundenplan - IServ - schule.example</title></head>
            <body><nav>Menü</nav><main><p>Montag Deutsch</p>
            <script>secret()</script></main></body></html>
            """
        )

        self.assertEqual(page["title"], "Stundenplan")
        self.assertIn("Montag Deutsch", str(page["text"]))
        self.assertNotIn("secret", str(page["text"]))
        self.assertNotIn("Menü", str(page["text"]))
        self.assertFalse(page["empty"])
