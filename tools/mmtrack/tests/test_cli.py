import contextlib
import io
import os
import sys
import tempfile
import json
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from mmtrack import cli, pack  # noqa: E402
import synth  # noqa: E402


def make_disc_in(d, sub, files):
    os.makedirs(os.path.join(d, sub))
    return synth.make_disc(os.path.join(d, sub), files)


class CliTest(unittest.TestCase):
    def test_check_ok(self):
        with tempfile.TemporaryDirectory() as d:
            cue = synth.make_disc(d, {"MANIACS/TRACK/A.GT": synth.make_gt(), "MANIACS/TRACK/B.GT": synth.make_gt()})
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(["check", cue])
        self.assertEqual(rc, 0)
        self.assertIn("GT ok 2/2", out.getvalue())

    def test_check_tiles_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            files = {"MANIACS/TRACK/T%02d.GT" % i: synth.make_gt(vram=b"\0" * 2048, tiles=[0x0410])
                     for i in range(41)}
            cue = synth.make_disc(d, files)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(["check", cue])
        self.assertEqual(rc, 1)
        self.assertIn("TILES MISMATCH", out.getvalue())

    def test_check_tiles_skipped_on_partial_disc(self):
        with tempfile.TemporaryDirectory() as d:
            cue = synth.make_disc(d, {"MANIACS/TRACK/A.GT": synth.make_gt()})
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(["check", cue])
        self.assertEqual(rc, 0)
        self.assertIn("tiles: nicht geprüft", out.getvalue())

    def test_check_bad_file(self):
        with tempfile.TemporaryDirectory() as d:
            cue = synth.make_disc(d, {"MANIACS/TRACK/A.GT": b"NOPE" * 600})
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(["check", cue])
        self.assertEqual(rc, 1)
        self.assertIn("A.GT", out.getvalue())

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = cli.main(list(args))
        return rc, out.getvalue() + err.getvalue()

    def test_export_build_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            gt_bytes = synth.make_gt()
            cue = make_disc_in(d, "disc", {"MANIACS/TRACK/A.GT": gt_bytes})
            folder, out = os.path.join(d, "a"), os.path.join(d, "A.GT")
            self.assertEqual(self.cli("export", cue, "A", folder)[0], 0)
            rc, text = self.cli("build", cue, folder, "--out", out)
            self.assertEqual(rc, 0, text)
            self.assertEqual(open(out, "rb").read(), gt_bytes)
            rc, text = self.cli("info", cue, "A")
            self.assertEqual(rc, 0)
            self.assertIn("Polygone", text)

    def test_export_refuses_existing_folder(self):
        with tempfile.TemporaryDirectory() as d:
            cue = make_disc_in(d, "disc", {"MANIACS/TRACK/A.GT": synth.make_gt()})
            folder = os.path.join(d, "a")
            self.cli("export", cue, "A", folder)
            rc, text = self.cli("export", cue, "A", folder)
            self.assertEqual(rc, 2)
            self.assertIn("track.json", text)

    def test_build_wrong_disc(self):
        with tempfile.TemporaryDirectory() as d:
            cue_a = make_disc_in(d, "da", {"MANIACS/TRACK/A.GT": synth.make_gt()})
            other = synth.make_gt(nodes=[(1, 2, 3, 0)])
            cue_b = make_disc_in(d, "db", {"MANIACS/TRACK/A.GT": other})
            folder = os.path.join(d, "a")
            self.cli("export", cue_a, "A", folder)
            rc, text = self.cli("build", cue_b, folder, "--out", os.path.join(d, "x.GT"))
            self.assertEqual(rc, 2)
            self.assertIn("Disc", text)
            self.assertFalse(os.path.exists(os.path.join(d, "x.GT")))

    def test_line_command(self):
        import json
        from mmtrack import trackdir
        plane = synth.plane(0, rect=(0, 0, 10000, 4000))
        geo = synth.section((3, 1, 1), {0: [synth.poly0([(1, 2, 0), (4, 5, 0), (7, 8, 0)])]}, objects=[plane])
        nodes = [(1000, 1000, 0, 1), (9000, 1000, 0, 2), (9000, 3000, 0, 3), (1000, 3000, 0, 0)]
        with tempfile.TemporaryDirectory() as d:
            cue = make_disc_in(d, "disc", {"MANIACS/TRACK/A.GT": synth.make_gt(geo=geo, nodes=nodes)})
            folder = os.path.join(d, "a")
            self.cli("export", cue, "A", folder)
            p = os.path.join(folder, "track.json")
            j = json.load(open(p))
            j["blocks"] = [{"polygon": [[4800, 800], [5200, 800], [5200, 1200], [4800, 1200]], "visible": False}]
            trackdir.write_json(p, j)
            rc, text = self.cli("build", cue, folder, "--out", os.path.join(d, "x.GT"))
            self.assertEqual(rc, 0, text)
            self.assertIn("Hinweis: Die Fahrlinie läuft durch Hindernis 1", text)
            rc, text = self.cli("line", cue, folder)
            self.assertEqual(rc, 0, text)
            self.assertIn("Umweg-Punkte eingefügt", text)
            self.assertGreater(len(json.load(open(p))["racing_line"]), 4)
            rc, text = self.cli("build", cue, folder, "--out", os.path.join(d, "x.GT"))
            self.assertEqual(rc, 0, text)
            self.assertNotIn("läuft durch Hindernis", text)
            rc, text = self.cli("line", cue, folder)
            self.assertIn("0 Umweg-Punkte eingefügt", text)

    def test_line_prints_the_hints(self):
        # places where the way round leaves the road as the line itself did (line.route)
        from unittest import mock
        from mmtrack import line
        with tempfile.TemporaryDirectory() as d:
            cue = make_disc_in(d, "disc", {"MANIACS/TRACK/A.GT": synth.make_gt()})
            folder = os.path.join(d, "a")
            self.cli("export", cue, "A", folder)
            with mock.patch.object(line, "_falling", lambda entries, obs: [line.FALLS % ("1", 20, 30)]):
                rc, text = self.cli("line", cue, folder)
            self.assertEqual(rc, 0, text)
            self.assertIn("Hinweis: Der Umweg um Hindernis 1 verlässt bei (20, 30) die Straße", text)

    def test_line_reports_lists_it_cannot_write(self):
        from mmtrack import trackdir
        with tempfile.TemporaryDirectory() as d:
            cue = make_disc_in(d, "disc", {"MANIACS/TRACK/A.GT": synth.make_gt()})
            folder = os.path.join(d, "a")
            self.cli("export", cue, "A", folder)
            p = os.path.join(folder, "track.json")
            good = trackdir.read_json(folder)
            for lists in (5, [5], [{"polys": 5, "start": 0}], [{"polys": []}], [{"polys": [], "start": "0"}]):
                with open(p, "w") as fh:
                    json.dump(dict(good, lists=lists), fh)
                rc, text = self.cli("line", cue, folder)
                self.assertEqual(rc, 2, text)
                self.assertRegex(text, "Fehler: (lists muss|Liste 1: erwartet)")
                self.assertEqual(trackdir.read_json(folder)["lists"], lists)

    def test_line_on_a_bridge(self):
        # the hint and the way round know on which floor the obstacle stands
        import test_trackdir as b
        from mmtrack import trackdir
        with tempfile.TemporaryDirectory() as d:
            cue = make_disc_in(d, "disc", {"MANIACS/TRACK/A.GT": b.crossing()})
            folder, out = os.path.join(d, "a"), os.path.join(d, "x.GT")
            self.cli("export", cue, "A", folder)
            p = os.path.join(folder, "track.json")
            j = trackdir.read_json(folder)
            faces = [b.BridgeBuildTest.face(500, 400, 1500, 1600, 0, 0, -400, -400),
                     b.BridgeBuildTest.face(1500, 400, 3000, 1600, *[-400] * 4),
                     b.BridgeBuildTest.face(3000, 400, 4000, 1600, -400, -400, 0, 0)]
            j["befahrbar"] = [{"name": "deck", "visible": False, "offen": True, "faces": faces}]
            xs = [(0, 0), (500, 0), (1500, -400), (3000, -400), (4000, 0)]
            j["racing_line"] = [dict({"x": x, "y": 1000, "z": z}, **({"id": 0} if not x else {})) for x, z in xs] + \
                j["racing_line"][2:]
            box = {"polygon": [[2100, 950], [2400, 950], [2400, 1250], [2100, 1250]], "height": 200, "visible": False}
            text = "Die Fahrlinie läuft durch Hindernis 1"
            for boden, hint in (({}, False), ({"boden": "deck"}, True)):
                j["blocks"] = [dict(box, **boden)]
                with open(p, "w") as fh:
                    json.dump(j, fh)
                rc, said = self.cli("build", cue, folder, "--out", out)
                self.assertEqual((rc, text in said), (0, hint), said)
                rc, said = self.cli("line", cue, folder)
                self.assertEqual(rc, 0, said)
                new = [e for e in trackdir.read_json(folder)["racing_line"] if e not in j["racing_line"]]
                self.assertEqual([(e["x"], e["y"], e["z"]) for e in new],
                                 [(1800, 650, -400), (2700, 650, -400)] if hint else [])
            rc, said = self.cli("build", cue, folder, "--out", out)
            self.assertEqual((rc, text in said), (0, False), said)

    def test_build_prints_start_hint(self):
        import json
        from mmtrack import trackdir
        plane = synth.plane(0, rect=(0, 0, 10000, 4000))
        geo = synth.section((3, 1, 1), {0: [synth.poly0([(1, 2, 0), (4, 5, 0), (7, 8, 0)])]}, objects=[plane])
        nodes = [(1000, 1000, 0, 1), (9000, 1000, 0, 2), (9000, 3000, 0, 3), (1000, 3000, 0, 0)]
        gtb = synth.make_gt(geo=geo, nodes=nodes, extra_chunks=[synth.start_chunk(900, 1000, 0)])
        with tempfile.TemporaryDirectory() as d:
            cue = make_disc_in(d, "disc", {"MANIACS/TRACK/A.GT": gtb})
            folder = os.path.join(d, "a")
            self.cli("export", cue, "A", folder)
            rc, text = self.cli("build", cue, folder, "--out", os.path.join(d, "x.GT"))
            self.assertEqual(rc, 0, text)
            self.assertNotIn("Hinweis", text)
            p = os.path.join(folder, "track.json")
            j = json.load(open(p))
            j["start"]["x"] = 5000
            trackdir.write_json(p, j)
            rc, text = self.cli("build", cue, folder, "--out", os.path.join(d, "x.GT"))
            self.assertEqual(rc, 0, text)
            self.assertIn("Punkt 0", text)

    def test_hints_step(self):
        import test_trackdir
        with tempfile.TemporaryDirectory() as d:
            cue = make_disc_in(d, "disc", {"MANIACS/TRACK/A.GT": test_trackdir.drivable()})
            folder = os.path.join(d, "a")
            self.cli("export", cue, "A", folder)
            p = os.path.join(folder, "track.json")
            for z, hint in ((-60, False), (-300, True)):
                j = json.load(open(p))
                j["befahrbar"] = [{"name": "klotz", "visible": False, "faces": [
                    {"v": [[1000, 1000, z], [1000, 1500, z], [1500, 1500, z], [1500, 1000, z]]}]}]
                with open(p, "w") as fh:
                    json.dump(j, fh)
                rc, text = self.cli("build", cue, folder, "--out", os.path.join(d, "x.GT"))
                self.assertEqual(rc, 0, text)
                self.assertEqual("Befahrbar klotz: Kante bei" in text and "300 über dem Boden" in text, hint, text)

    def test_bridge(self):
        import test_trackdir as b
        case = b.BridgeBuildTest()
        with tempfile.TemporaryDirectory() as d:
            cue = make_disc_in(d, "disc", {"MANIACS/TRACK/A.GT": b.crossing()})
            folder, out = os.path.join(d, "a"), os.path.join(d, "x.GT")
            self.cli("export", cue, "A", folder)
            p = os.path.join(folder, "track.json")
            for entries, rc_, want in ((case.across(section=0), 2, "Fehler: " + case.BY_HAND % "quer"),
                                       (case.across(), 0, case.CROSSING % "quer"),
                                       (case.along(dicke=50), 0, "Befahrbar längs: dicke unter 100;")):
                j = json.load(open(p))
                j["befahrbar"] = entries
                with open(p, "w") as fh:
                    json.dump(j, fh)
                rc, text = self.cli("build", cue, folder, "--out", out)
                self.assertEqual((rc, text.count(want)), (rc_, 1), text)
                self.assertEqual(os.path.exists(out), rc == 0)

    def test_line_command_bad_folder(self):
        with tempfile.TemporaryDirectory() as d:
            cue = make_disc_in(d, "disc", {"MANIACS/TRACK/A.GT": synth.make_gt()})
            rc, text = self.cli("line", cue, os.path.join(d, "fehlt"))
        self.assertEqual(rc, 2)
        self.assertNotIn("Traceback", text)


if __name__ == "__main__":
    unittest.main()


def folder_with(d, images):
    with open(os.path.join(d, "track.json"), "w") as f:
        json.dump({"images": images} if images is not None else {}, f)
    return d


class PackHintTest(unittest.TestCase):
    def test_has_block_images(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(cli._has_block_images(folder_with(d, {"a": {"bloecke": True}, "b": {}})))
            self.assertFalse(cli._has_block_images(folder_with(d, {"a": {"bloecke": False}})))
            self.assertFalse(cli._has_block_images(folder_with(d, None)))
            self.assertFalse(cli._has_block_images(folder_with(d, ["kaputt"])))
            self.assertFalse(cli._has_block_images(folder_with(d, {"a": "kaputt"})))
            with open(os.path.join(d, "track.json"), "w") as f:
                f.write("{kaputt")
            self.assertFalse(cli._has_block_images(d))

    def run_pack(self, d, fake_pack, **own):
        """own: functions of cli to use in place of the mocks."""
        fakes = dict({"_build": lambda *a: (types.SimpleNamespace(lba=7), None, b"new"), "_hints": mock.Mock(), "_large_pictures": mock.Mock()}, **own)
        args = types.SimpleNamespace(cue="x.cue", track="RATMAZE1", file=d, out=os.path.join(d, "out"),
                                     id="t.x", version="1.0.0", name=None, platz=None, ersetzen=False)
        err, out = io.StringIO(), io.StringIO()
        with mock.patch.object(cli.disc, "image_sha256", return_value=pack.PAL_DISC_SHA256), \
                mock.patch.object(cli, "_track", return_value=types.SimpleNamespace(lba=7, name="RATMAZE1.GT")), \
                mock.patch.multiple(cli, **fakes), \
                mock.patch.object(cli.disc, "read_file", return_value=b""), \
                mock.patch.object(cli.pack, "pack", side_effect=fake_pack), \
                contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            rc = cli.cmd_pack(args)
        return rc, out.getvalue() + err.getvalue()

    def test_pack_prints_every_hint_once(self):
        def build(cue, folder, hints):
            hints += ["Befahrbar a: eins", "Befahrbar b: zwei"]
            return types.SimpleNamespace(lba=7), None, b"new"

        def fake(new, f, orig, sha, out, *_):
            os.makedirs(out, exist_ok=True)
            open(os.path.join(out, "manifest.toml"), "w").close()
            return out
        with tempfile.TemporaryDirectory() as d:
            rc, text = self.run_pack(folder_with(d, None), fake, _build=build, _hints=cli._hints)
        self.assertEqual((rc, text.count("Befahrbar a: eins\n"), text.count("Befahrbar b: zwei\n")), (0, 1, 1), text)

    def test_pack_block_hint(self):
        def too_big(*a):
            raise pack.PackError("RATMAZE1: die Strecke ist zu groß")

        def needs_8mb(new, f, orig, sha, out, pid, version, name):
            os.makedirs(out, exist_ok=True)
            with open(os.path.join(out, "manifest.toml"), "w") as fh:
                fh.write('[[requirement]]\nrequires_feature = "%s"\n' % pack.RAM8_FEATURE)
            return out

        for fake in (too_big, needs_8mb):
            with tempfile.TemporaryDirectory() as d:
                rc, text = self.run_pack(folder_with(d, {"a": {"bloecke": True}}), fake)
                self.assertIn(cli.BLOCK_HINT, text, fake.__name__)
                self.assertIn("zu groß" if fake is too_big else "8 MB RAM", text)
            with tempfile.TemporaryDirectory() as d:
                rc, text = self.run_pack(folder_with(d, {"a": {}}), fake)
                self.assertNotIn(cli.BLOCK_HINT, text)
