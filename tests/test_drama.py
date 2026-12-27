import copy, json, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import drama

EX = ROOT / "examples" / "wrong-number" / "ep01.json"


class DramaTest(unittest.TestCase):
    def setUp(self):
        s, e, self.base = drama.load(EX)
        self.s, self.e = copy.deepcopy(s), copy.deepcopy(e)

    def errors(self):
        return "\n".join(drama.check(self.s, self.e)[0])

    def test_example_is_ready(self):
        err, warn, info = drama.check(self.s, self.e)
        self.assertEqual((err, warn), ([], []))
        self.assertEqual(info["seconds"], 58)

    def test_too_many_words(self):
        self.e["clips"][0]["shots"][0]["lines"][0]["text"] = "word " * 20
        self.assertIn("20 words starting at 0s need", self.errors())

    def test_minor_is_refused(self):
        self.s["cast"]["june"]["age"] = 17
        self.assertIn("adult age", self.errors())

    def test_missing_outfit_unknown_place_and_length(self):
        self.e["clips"][0]["wear"].pop("cole")
        self.e["clips"][1]["place"] = "moon"
        self.e["clips"][2]["shots"][0]["sec"] = 60
        for part in ("which outfit cole", "`moon`", "outside what happywan"):
            self.assertIn(part, self.errors())

    def test_speaker_not_in_shot(self):
        self.e["clips"][0]["shots"][1]["cast"] = ["cole"]
        self.assertIn("june speaks on camera", self.errors())

    def test_state_is_carried_and_cleared(self):
        c = drama.carried(self.e)
        self.assertEqual(c["A"], {})
        self.assertEqual(c["D"]["cole"], {drama.WEARS: "stained"})
        self.e["clips"][0]["shots"][0]["change"] = {"june": {"ring": "a thin ring on her left hand"}}
        self.e["clips"][2]["clear"] = ["june"]
        c = drama.carried(self.e)
        self.assertIn("ring", c["B"]["june"])
        self.assertNotIn("june", c["C"])
        prompt = drama.build(self.s, self.e, self.base, "clips")[1]["prompt"]
        self.assertIn("ALREADY TRUE WHEN THE CLIP STARTS: June: a thin ring", prompt)
        self.assertNotIn("Cole: stained", prompt)

    def test_one_state_can_end_and_carry_over(self):
        self.e["clips"][0]["shots"][0]["change"] = {"cole": {"phone": "a cracked phone"}}
        self.e["clips"][1]["shots"][1]["change"] = {"cole": {"phone": None}}
        self.e["clips"][0]["shots"][0].pop("becomes")
        self.e["carry"] = {"june": {"ring": "a thin ring on her left hand"}}
        c = drama.carried(self.e)
        self.assertNotIn("cole", c["C"])
        self.assertIn("ring", c["A"]["june"])

    def test_missing_fields_are_named(self):
        del self.e["title"], self.e["clips"][0]["shots"][0]["sec"], self.s["look"]["light"]
        self.assertEqual(drama.shape(self.s, self.e), ["series look: `light`", "episode: `title`", "clip A, shot 1: `sec`"])

    def test_late_line_long_recording_wrong_name_and_resolution(self):
        self.e["clips"][0]["shots"][3]["lines"][0]["at"] = 4.5
        self.e["clips"][2]["shots"][1]["lines"][0]["for"] = 9
        self.e["clips"][0]["shots"][0]["change"] = {"colle": {"shirt": "x"}}
        for part in ("starting at 4.5s", "runs past the end", "`colle`"):
            self.assertIn(part, self.errors())

    def test_versions_stills_and_corners(self):
        self.s["use"] = {"cast/june-face": "cast/june-face-v2"}
        self.s["cast"]["june"]["stills"] = ["out/a.png"]
        self.s["places"]["floor"]["part_of"] = "elevator"
        self.assertIn("cast/june-face-v2", [n["key"] for n in drama.build(self.s, self.e, self.base, "sheets")])
        refs = drama.build(self.s, self.e, self.base, "clips")[0]["refs"]
        self.assertIn("june_face=node:cast/june-face-v2", refs)
        self.assertTrue(any(r.startswith("june_side1=file:") for r in refs))
        self.test_every_alias_has_a_reference()

    def test_every_alias_has_a_reference(self):
        import re
        for stage in ("sheets", "turn", "test", "clips"):
            for n in drama.build(self.s, self.e, self.base, stage):
                self.assertEqual(set(re.findall(r"\{\{(\w+)\}\}", n["prompt"])), {r.split("=")[0] for r in n.get("refs", [])}, n["key"])

    def test_dub_words_stay_out_of_the_prompt(self):
        prompt = drama.build(self.s, self.e, self.base, "clips")[2]["prompt"]
        self.assertNotIn("Day two hundred", prompt)
        self.assertIn("mouth is hidden for the whole shot", prompt)

    def warnings(self):
        return "\n".join(drama.check(self.s, self.e)[1])

    def test_clips_are_720p_and_models_never_share_a_card(self):
        a = drama.build(self.s, self.e, self.base, "clips")
        b = drama.build(self.s, self.e, self.base, "clips", model="Seedance_2.6", only=["B"], take=2)
        self.assertEqual({n["params"]["resolution"] for n in a + b}, {"720p"})
        self.assertEqual((a[1]["key"], [n["key"] for n in b]), ("E01-happywan/B", ["E01-seedance-2-6/B-v2"]))
        self.assertEqual((a[1]["prompt"], a[1]["refs"]), (b[0]["prompt"], b[0]["refs"]))
        self.e["resolution"] = "480p"
        self.assertEqual(self.errors(), "")
        self.e["model"] = "Seedance_2.6"
        self.assertIn("set `resolution`", self.errors())

    def test_rule_1_show_it(self):
        a, b, _, d = drama.build(self.s, self.e, self.base, "clips")
        for n in (a, b, d):
            self.assertIn("cole_stained=node:cast/cole-stained", n["refs"])
        self.assertIn("cole_suit=node:cast/cole-suit", a["refs"])
        self.assertIn("From this moment on Cole's clothes look exactly as in {{cole_stained}}", a["prompt"])
        sheet = next(n for n in drama.build(self.s, self.e, self.base, "sheets") if n["key"] == "cast/cole-stained")
        self.assertEqual(sheet["refs"], ["before=node:cast/cole-suit"])
        self.e["clips"][1]["wear"]["cole"] = "suit"
        self.assertIn("changed into `stained` earlier", self.warnings())
        self.e["clips"][0]["shots"][0].pop("becomes")
        self.e["clips"][0]["shots"][0]["change"] = {"cole": {"shirt": "a stain"}}
        self.assertIn("only described in words", self.warnings())
        self.s["cast"]["cole"]["outfits"]["stained"]["base"] = "stained"
        self.assertIn("`base` must name", self.errors())

    def test_rule_2_who_looks_where(self):
        shot = self.e["clips"][1]["shots"][0]
        self.assertIn("only Derek is in this shot. EYES AND HANDS: he looks and points to the right", drama.build(self.s, self.e, self.base, "clips")[1]["prompt"])
        shot["eyes"] = "he points at Cole"
        self.assertIn("B/1: Cole is not in this shot", self.warnings())
        del shot["eyes"]
        self.assertIn("B/1: say in `eyes`", self.warnings())

    def test_rule_3_cover_the_mouth(self):
        self.e["clips"][2]["shots"][2]["action"] = "She laughs a little, then opens her mouth."
        self.assertIn("C/3: we hear june", self.warnings())

    def test_a_lit_screen_needs_to_be_blank(self):
        self.e["clips"][3]["shots"][0]["action"] = "The black phone lights up."
        self.assertIn("D/1: a lit screen", self.warnings())

    def test_batch_only_holds_cards_dreamina_accepts(self):
        sheets = drama.build(self.s, self.e, self.base, "sheets")
        first = drama.batch(self.s, self.e, sheets, {})
        self.assertNotIn("cast/cole-stained", [n["key"] for n in first["nodes"]])
        state = {n["key"]: True for n in first["nodes"]}
        second = drama.batch(self.s, self.e, sheets, state)
        self.assertEqual([n["key"] for n in second["nodes"]], ["cast/cole-stained"])
        clips = drama.build(self.s, self.e, self.base, "clips")
        self.assertEqual([n["key"] for n in drama.batch(self.s, self.e, clips, state)["nodes"]], ["E01-happywan/C"])

    def test_canvas_groups_are_complete_and_do_not_overlap(self):
        keys = [n["key"] for st in ("sheets", "turn", "test", "clips") for n in drama.build(self.s, self.e, self.base, st)]
        keys += ["E01-happywan/B-v2", "E01-seedance-2-6/A", "E02-happywan/A", "cast/june-face-v2", "somebody/else"]
        g = drama.groups(self.s, self.e, keys)
        self.assertEqual([x["name"] for x in g], ["Cast", "Places", "Episode 1, happywan", "Episode 1, seedance-2-6", "Episode 2, happywan", "Face test"])
        cards = [n for x in g for n in x["nodes"]]
        self.assertEqual(sorted(n["key"] for n in cards), sorted(set(keys) - {"somebody/else"}))
        for i, a in enumerate(cards):
            for b in cards[i + 1:]:
                self.assertTrue(abs(a["x"] - b["x"]) >= 490 or abs(a["y"] - b["y"]) >= 490, (a, b))

    def test_captions_are_in_order(self):
        rows = [b.split("\n") for b in drama.srt(self.e).strip().split("\n\n")]
        times = [r[1].split(" --> ") for r in rows]
        self.assertTrue(all(a < b for a, b in times))
        self.assertTrue(all(times[i][1] <= times[i + 1][0] for i in range(len(times) - 1)))
        self.assertLessEqual(times[-1][1], drama.stamp(58))

    def test_receipt_and_board(self):
        r = drama.receipt({"project": {"runs": 2, "deductedTotal": 90, "returnedTotal": 45, "entries": [
            {"key": "a", "modelId": "m", "deducted": 45, "returned": 0}, {"key": "b", "modelId": "m", "deducted": 45, "returned": 45}]}})
        self.assertIn("90 charged, 45 returned", r)
        self.assertNotIn("add up", r)
        self.e["title"] = "<script>x</script>"
        self.assertNotIn("<script>x", drama.board(self.s, self.e, self.base))


if __name__ == "__main__":
    unittest.main()
