"""Structural transfer routing tests; no game resources or parsers are opened."""
from __future__ import annotations
import unittest
import relate


class StructuralRoutingTests(unittest.TestCase):
    def setUp(self):
        self.profiles = [dict(id="typed", title="Synthetic typed stream", guide="guide.md",
            signals=dict(signature=["SYNTHVM"], container=["SYNTHARC"], encoding=["UTF-8"]),
            must_verify=["verify field widths"]),
            dict(id="carrier", title="Other synthetic stream", guide="other.md",
                 signals=dict(container=["SYNTHARC"], encoding=["UTF-8"]), must_verify=["identify script"])]
        self.entries = [dict(id="knowledge-example", kind="knowledge", title="A previously seen game",
            status="historical-report-derived", documentation="card.md", engines=["synthetic"],
            search_terms=["SYNTHVM", "SYNTHARC", "UTF-8", "argc-u32"])]

    def test_unlisted_game_uses_structure_without_title_match(self):
        result = relate.route(dict(unit="unlisted-title/script", observations=[dict(kind="signature", value="SYNTHVM")]), self.profiles, self.entries)
        self.assertEqual(result["family_candidates"][0]["id"], "typed")
        self.assertEqual(result["reference_candidates"][0]["id"], "knowledge-example")
        self.assertEqual(result["family_candidates"][0]["compatibility"], "not-assessed")
        self.assertFalse(result["historical_code_executed"])

    def test_strong_header_outweighs_repeated_carrier_and_encoding(self):
        facts = relate.observations(dict(observations=[dict(kind="signature", value="SYNTHVM")]+
            [dict(kind="container", value="SYNTHARC") for _ in range(20)]+
            [dict(kind="encoding", value="UTF-8")]))
        ranked = relate.rank_profiles(self.profiles, facts)
        self.assertEqual(ranked[0]["rank_points"], 11)
        self.assertEqual(len(facts), 3)

    def test_outer_carrier_is_explicitly_weak(self):
        result = relate.route(dict(observations=[dict(kind="container", value="SYNTHARC")]), self.profiles, self.entries)
        self.assertTrue(all(r["evidence_band"] == "context-only" for r in result["family_candidates"]))
        self.assertTrue(all(r["writer_support"] == "not-inferred" for r in result["family_candidates"]))

    def test_hypothesis_does_not_inflate_rank(self):
        facts = relate.observations(dict(observations=[dict(kind="container", value="SYNTHARC"),
            dict(kind="signature", value="SYNTHVM", state="hypothesis")]))
        ranked = relate.rank_profiles(self.profiles, facts)
        self.assertEqual(ranked[0]["rank_points"], 1)
        self.assertEqual(ranked[0]["evidence_band"], "context-only")

    def test_absence_is_a_visible_conflict_and_requires_evidence(self):
        rows = [dict(kind="container", value="SYNTHARC"),
                dict(kind="signature", value="SYNTHVM", state="absent", evidence="verified script header span")]
        ranked = relate.rank_profiles(self.profiles, relate.observations(dict(observations=rows)))
        typed = next(r for r in ranked if r["id"] == "typed")
        self.assertEqual(typed["rank_points"], -8)
        self.assertEqual(len(typed["conflicts"]), 1)
        rows[1]["evidence"] = ""
        with self.assertRaises(ValueError):
            relate.observations(dict(observations=rows))

    def test_same_suffix_is_a_candidate_not_schema_compatibility(self):
        self.assertTrue(relate.matches("folder/test.ssb", "*.ssb", "resource"))
        self.assertFalse(relate.matches("other.bin", "*.ssb", "resource"))

    def test_observed_requires_a_concrete_source_span(self):
        with self.assertRaises(ValueError):
            relate.observations(dict(observations=[dict(kind="signature", value="SYNTHVM", state="observed")]))

    def test_empty_and_hypothesis_only_inputs_fail(self):
        for data in [dict(observations=[]), dict(observations=[dict(kind="signature", value="SYNTHVM", state="hypothesis")])]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                relate.route(data, self.profiles, self.entries)

    def test_different_report_scopes_do_not_combine(self):
        row = dict(self.entries[0], classification_claims=[
            dict(entity="SYNTHVM", layer="format", state="report-assertion", scope="game-a"),
            dict(entity="SYNTHARC", layer="container", state="report-assertion", scope="game-b")])
        facts = relate.observations(dict(observations=[dict(kind="signature", value="SYNTHVM"),
                                                       dict(kind="container", value="SYNTHARC")]))
        result = relate.rank_references([row], facts, 2)[0]
        self.assertEqual(result["rank_points"], 9)
        self.assertEqual(result["report_scope"], "game-a")

    def test_excluded_and_tentative_claims_do_not_score_as_structure(self):
        row = dict(self.entries[0], classification_claims=[
            dict(entity="SYNTHVM", layer="runtime", state="negated-or-excluded", scope="one"),
            dict(entity="SYNTHARC", layer="container", state="tentative", scope="one")])
        facts = relate.observations(dict(observations=[dict(kind="signature", value="SYNTHVM")]))
        result = relate.rank_references([row], facts, 2)[0]
        self.assertEqual(result["evidence_band"], "discovery-only")
        self.assertLessEqual(result["rank_points"], 0.5)

    def test_cross_edition_columns_do_not_combine_in_one_table_row(self):
        row = dict(self.entries[0], classification_claims=[
            dict(entity="SYNTHVM", layer="format", state="report-assertion", scope="table-row-1", scope_role="cross-edition-comparison"),
            dict(entity="SYNTHARC", layer="container", state="report-assertion", scope="table-row-1", scope_role="cross-edition-comparison")])
        facts = relate.observations(dict(observations=[dict(kind="signature", value="SYNTHVM"),
                                                       dict(kind="container", value="SYNTHARC")]))
        result = relate.rank_references([row], facts, 2)[0]
        self.assertEqual(result["rank_points"], 9)
        self.assertEqual(len(result["shared"]), 1)


if __name__ == "__main__":
    unittest.main()
