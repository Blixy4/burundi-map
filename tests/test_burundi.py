"""Tests for burundi.py. Run from the repository root:

    python -m unittest discover tests
"""
import contextlib
import io
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import burundi  # noqa: E402


def run(*argv, stdin_tty=False):
    """Run the CLI. Returns (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        with mock.patch.object(sys.stdin, "isatty", return_value=stdin_tty), \
                mock.patch.object(sys.stdout, "isatty", return_value=stdin_tty, create=True):
            try:
                code = burundi.main(list(argv))
            except SystemExit as e:
                code = e.code if isinstance(e.code, int) else 1
    return code, out.getvalue(), err.getvalue()


class Model(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = burundi.load()

    def test_counts(self):
        c = self.b.counts()
        self.assertEqual((c["communes"], c["zones"]), (42, 451))
        self.assertEqual(c["collines"] + c["quartiers"], 3044)
        self.assertEqual(c["quartiers"], 236)

    def test_every_centre_locates_to_itself(self):
        for level, node, _ in self.b.items:
            chain = self.b.locate(node["center"]["latitude"], node["center"]["longitude"])
            self.assertIn(node["id"], [n["id"] for n in chain])

    def test_outside(self):
        self.assertEqual(self.b.locate(0, 0), [])

    def test_name_matching(self):
        self.assertEqual(burundi.norm("Mukaza!"), burundi.norm("mukaza"))
        found = self.b.search("Mukaza", kinds=("quartier",), exact=True)
        self.assertEqual([m[1]["name"] for m in found], ["Quartier Mukaza"])

    def test_distance_and_compass(self):
        self.assertAlmostEqual(burundi.distance_km(0, 0, 0, 1), 111.195, places=2)
        self.assertEqual(burundi.compass(0, 0, 1, 0), "N")
        self.assertEqual(burundi.compass(0, 0, 0, 1), "E")


class Commands(unittest.TestCase):
    def test_version(self):
        with self.assertRaises(SystemExit):
            with contextlib.redirect_stdout(io.StringIO()):
                burundi.main(["--version"])

    def test_provinces(self):
        code, out, _ = run("provinces")
        self.assertEqual(code, 0)
        self.assertIn("Butanyerera", out)

    def test_provinces_count_and_sort(self):
        self.assertEqual(run("provinces", "--count")[1].strip(), "5")
        code, out, _ = run("list", "provinces", "--sort", "population", "--format", "csv")
        self.assertEqual(out.splitlines()[1].split(",")[0], "BJ")

    def test_locate_point(self):
        code, out, _ = run("locate", "-3.3822", "29.3644")
        self.assertEqual(code, 0)
        self.assertIn("Quartier Mukaza", out)

    def test_locate_outside(self):
        self.assertEqual(run("locate", "0", "0")[0], 1)

    def test_locate_kind_flags(self):
        code, out, _ = run("locate", "-c", "Nyanza")
        self.assertEqual(code, 0)
        self.assertIn("BR-C05", out)
        self.assertEqual(run("locate", "-cl", "Mwimbiro", "--format", "json")[0], 0)

    def test_locate_wrong_kind_hint(self):
        code, _, err = run("locate", "-c", "Mwimbiro")
        self.assertEqual(code, 1)
        self.assertIn("colline", err)

    def test_ambiguous_without_keyboard(self):
        code, out, err = run("locate", "Nyanza")
        self.assertEqual(code, 2)
        self.assertIn("BR-C05", err)
        self.assertEqual(out, "")

    def test_all_and_pick(self):
        self.assertEqual(run("locate", "Nyanza", "--all")[0], 0)
        code, out, _ = run("locate", "Nyanza", "--pick", "2")
        self.assertEqual(code, 0)
        self.assertEqual(run("locate", "Nyanza", "--pick", "99")[0], 2)

    def test_former_flag(self):
        code, out, _ = run("locate", "-c", "Nyanza", "-f")
        self.assertIn("Nyanza-Lac", out)
        self.assertNotIn("formerly", run("locate", "-c", "Nyanza")[1])

    def test_list_and_tree(self):
        self.assertIn("Gishiha", run("locate", "-c", "Nyanza", "-l")[1])
        code, out, _ = run("locate", "-c", "Nyanza", "-t", "--depth", "1", "--ascii")
        self.assertIn("+-- Gishiha", out)
        self.assertNotIn("Mwimbiro", out)

    def test_in_flag(self):
        code, out, _ = run("list", "communes", "--in", "GT", "--count")
        self.assertEqual(out.strip(), "9")
        self.assertEqual(run("communes", "GT", "--count")[1].strip(), "9")

    def test_search(self):
        code, out, _ = run("search", "Bisinde", "--limit", "1")
        self.assertEqual(code, 0)
        self.assertEqual(run("search", "zzzzzz")[0], 1)

    def test_near(self):
        code, out, _ = run("near", "-3.3822", "29.3644", "-n", "2", "--format", "json")
        data = json.loads(out)
        self.assertEqual(len(data), 2)
        self.assertLessEqual(data[0]["distance_km"], data[1]["distance_km"])
        self.assertEqual(run("near", "-3.3822", "29.3644", "--radius", "0.01")[0], 1)

    def test_near_place_name(self):
        code, out, _ = run("near", "BJ-C09", "-q", "-n", "2", "--format", "json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(len(data), 2)
        self.assertNotIn("BJ-C09", [d["id"] for d in data])

    def test_unrecognized_gives_a_tip(self):
        code, _, err = run("provinces", "Bujumbura", "-z", "-l")
        self.assertEqual(code, 2)
        self.assertIn("locate PLACE -l", err)

    def test_former_command(self):
        self.assertIn("BR-C05", run("former", "Nyanza-Lac")[1])
        self.assertEqual(run("former", "Nowhere")[0], 1)
        self.assertEqual(run("former", "--format", "geojson")[0], 2)

    def test_commune_population(self):
        code, out, _ = run("locate", "BJ-C10", "--format", "json")
        self.assertEqual(json.loads(out)["population"], 927907)
        code, out, _ = run("list", "communes", "--sort", "population", "--limit", "1", "--format", "json")
        self.assertEqual(json.loads(out)[0]["id"], "BJ-C10")
        self.assertEqual(run("list", "zones", "--sort", "population")[0], 2)
        code, out, _ = run("stats", "BJ-C10")
        self.assertIn("27.7% of Bujumbura", out)

    def test_commune_populations_add_up(self):
        b = burundi.load()
        for p in b.data["provinces"]:
            self.assertEqual(sum(c["stats"]["population"]["value"] for c in p["communes"]),
                             p["stats"]["population"]["value"])

    def test_stats(self):
        code, out, _ = run("stats", "--format", "json")
        self.assertEqual(json.loads(out)["total"]["population"], 12332788)
        self.assertIn("18.5%", run("stats", "Gitega", "-p")[1])

    def test_formats(self):
        code, out, _ = run("locate", "-3.3822", "29.3644", "--format", "geojson")
        self.assertEqual(json.loads(out)["type"], "FeatureCollection")
        self.assertTrue(run("locate", "-c", "Nyanza", "--format", "csv")[1].startswith("id,level"))
        self.assertEqual(run("--json", "provinces")[0], 0)
        self.assertEqual(run("provinces", "--json")[0], 0)

    def test_locate_is_the_default_command(self):
        self.assertEqual(run("-c", "Nyanza")[1], run("locate", "-c", "Nyanza")[1])
        self.assertEqual(run("--json", "-3.3822", "29.3644")[0], 0)
        self.assertEqual(run("-3.3822", "29.3644")[1], run("locate", "-3.3822", "29.3644")[1])
        self.assertEqual(run("--format", "csv", "provinces")[0], 0)

    def test_bad_file(self):
        self.assertEqual(run("--file", "/no/such.json", "provinces")[0], 3)


class Interactive(unittest.TestCase):
    def test_menu_choose_kind_then_item(self):
        with mock.patch("builtins.input", side_effect=["2"]):
            code, out, _ = run("locate", "Nyanza", stdin_tty=True)
        self.assertEqual(code, 0)
        self.assertIn("Nyanza", out)

    def test_cancel(self):
        with mock.patch("builtins.input", side_effect=[""]):
            code, _, _ = run("locate", "Nyanza", stdin_tty=True)
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
