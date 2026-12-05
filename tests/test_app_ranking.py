"""Shared native application ranking: synthetic registry only."""
import unittest
from goreecloud_index.apps import Application, rank_applications


def app(name, description="", identifier=None):
    return Application(identifier or name + ".desktop", name, description)


class AppRankingTests(unittest.TestCase):
    def test_tiers_exact_prefix_word_substring_description_and_legacy_boundary(self):
        records = [app("Aardvark", "editor"), app("Supereditor"),
                   app("Text Editor"), app("Editor Plus"), app("Editor")]
        self.assertEqual([a.name for a in rank_applications(records, "editor")],
                         ["Editor", "Editor Plus", "Text Editor", "Supereditor", "Aardvark"])
        self.assertEqual(rank_applications([app("Text", "Editor")], "text editor"),
                         [app("Text", "Editor")])

    def test_exact_match_after_first_25_wins(self):
        records = [app(f"App {n:03d}", "editor") for n in range(100)] + [app("Editor")]
        ranked = rank_applications(records, "editor")
        self.assertEqual(len(ranked), 25)
        self.assertEqual(ranked[0].name, "Editor")
        self.assertEqual(ranked, rank_applications(reversed(records), "editor"))

    def test_casefold_and_ties_keep_exact_ids(self):
        a = app("Straße", identifier="a.desktop")
        b = app("STRASSE", identifier="b.desktop")
        self.assertEqual(rank_applications([b, a], "STRASSE"), [a, b])
        self.assertEqual([x.app_id for x in rank_applications([b, a], "")],
                         ["a.desktop", "b.desktop"])

    def test_no_match_broadening_or_query_bypass(self):
        records = [app("Text Editor", "Local writing")]
        self.assertEqual(rank_applications(records, "txet"), [])
        self.assertEqual(rank_applications(records, "kind:pdf"), [])
        self.assertEqual(rank_applications(records, "x" * 257), [])
        for limit in (0, 26):
            with self.assertRaises(ValueError):
                rank_applications(records, "", limit)

    def test_existing_match_set_preserved_for_nonempty_queries(self):
        records = [app("Text Editor", "Local writing"), app("Archive Reader", "Read"),
                   app("Straße", "Unicode"), app("Editor", "Text")]
        for query in ("text", "editor", "text editor", "STRASSE", "local", "no-hit"):
            expected = {a.app_id for a in records
                        if query.casefold() in (a.name + " " + a.description).casefold()}
            actual = {a.app_id for a in rank_applications(records, query)}
            self.assertEqual(actual, expected)
