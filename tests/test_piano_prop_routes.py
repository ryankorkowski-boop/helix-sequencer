import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
import xml.etree.ElementTree as ET

from core import model_parser
from core.physical_targets import PhysicalTargets
from core.piano_prop_routes import MelodyRoute, discover_melody_routes, key_effects

def event(st, en, *pitches):
    return SimpleNamespace(start_ms=st, end_ms=en, notes=list(pitches))

class PianoPropRoutesTest(unittest.TestCase):
    def qualify(self, attrs, groups=(), mode="auto", allows=lambda _name: True):
        with tempfile.TemporaryDirectory() as d:
            layout = ET.Element("xrgb")
            models = ET.SubElement(layout, "models")
            mg = ET.SubElement(layout, "modelGroups")
            for n, vals in enumerate(attrs):
                label, x, y, attrs2, *subs = vals
                model = ET.SubElement(models, "model", {
                    "name": label, "WorldPosX": str(x), "WorldPosY": str(y),
                    "WorldPosZ": "0", "DisplayAs": "Single Line",
                    "StartChannel": str(1 + 3*n), "StringType": "Single Color Intensity",
                    "parm1": "1", "parm2":"1", "parm3":"0", **attrs2,
                })
                for sub in subs:
                    ET.SubElement(model, "subModel", sub)
            for label, names in groups:
                ET.SubElement(mg, "modelGroup", name=label, models=",".join(names), layout="minimalGrid")
            file = Path(d) / "xlights_rgbeffects.xml"
            ET.ElementTree(layout).write(file)
            parsed = model_parser.parse_layout(file)
            return discover_melody_routes(parsed, PhysicalTargets(file), parsed.models, mode=mode, allows=allows)

    def test_authored_spiral_keeps_path_order_and_mode_off(self):
        props = [(f"Fixture {i}", 0, i, {}) for i in range(8)]
        keys = tuple(f"Fixture {i}" for i in (1, 3, 5, 7, 6, 4, 2, 0))
        groups = [("HX Melody Keys spiral", keys)]
        self.assertEqual(self.qualify(props, groups, "authored")[0].keys, keys)
        self.assertEqual(self.qualify(props, groups, "off"), [])
        self.assertEqual(self.qualify(props, groups, "authored", lambda n: n!="Fixture 7"), [])

    def test_alias_and_shared_channel_rejected(self):
        props = [(f"Fixture {i}", 0, i, {}) for i in range(8)]
        props[2] = ("Fixture 2", 0, 2, {"StartChannel":"4"})
        names = tuple(row[0] for row in props)
        self.assertEqual(self.qualify(props,[("HX Melody Keys",names)],"authored"), [])
        self.assertEqual(self.qualify(props,[("HX Melody Keys",names[:6]+(names[0],))],"authored"), [])
        self.assertEqual(self.qualify(props,[("HX Melody Keys",names[:6]+("All Models",))],"authored"), [])

    def test_sparse_custom_grid_addresses_actual_pixels(self):
        rows = [
            (f"Proof Ring {i}", 0, i, {
                "DisplayAs": "Custom", "StringType": "RGB Nodes",
                "CustomModelCompressed": "1,0,0,0;2,30,41,2;3,22,31,3",
                "CustomWidth": "48", "CustomHeight": "70", "Depth": "4",
                "parm1": "48", "parm2": "70", "StartChannel": str(1 + i * 9),
            }) for i in range(8)
        ]
        keys = tuple(row[0] for row in rows)
        self.assertEqual(self.qualify(rows, [("HX Melody Keys rings", keys)])[0].keys, keys)
        rows[0][3]["CustomModelCompressed"] = "1,0,0,0;4,30,41,2"
        self.assertEqual(self.qualify(rows, [("HX Melody Keys rings", keys)]), [])

    def test_real_submodel_masks_must_be_disjoint(self):
        good = [{"name":f"Key {i}", "type":"ranges", "layout":"horizontal", "line0":str(i)} for i in range(1,9)]
        attrs = {"DisplayAs":"Vert Matrix", "StringType":"RGB Nodes", "parm1":"1", "parm2":"8", "parm3":"1"}
        props = [("Keyboard", 2, 3, attrs, *good)]
        keys = tuple(f"Keyboard/Key {i}" for i in range(1,9))
        self.assertEqual(self.qualify(props,[("HX Melody Keys",keys)])[0].keys, keys)
        good[-1]["line0"] = "6-7"
        self.assertEqual(self.qualify([("Keyboard", 2,3,attrs,*good)],[("HX Melody Keys",keys)]), [])

    def test_auto_numbered_route_is_not_broad_or_spatially_disconnected(self):
        rows = [(f"Mini Tree {i}", i,0,{}) for i in (2,4,7,5,3,1,6)]
        groups = [("All Display",tuple(n for n,*_ in rows))]
        self.assertEqual(self.qualify(rows,groups)[0].keys, tuple(f"Mini Tree {i}" for i in range(1,8)))
        broken = [row if row[0]!="Mini Tree 4" else ("Mini Tree 4", 90, 80,{}) for row in rows]
        self.assertEqual(self.qualify(broken,groups), [])

    def test_heritage_banks_reversed_and_missing_address_not_guessed(self):
        rows = [(f"{side} Candy Cane {i}", x, i,{}) for side,x in (("North", 0),("South",18)) for i in range(1,9)]
        route = self.qualify(rows,[],mode="heritage")[0]
        self.assertEqual(route.keys[0], "North Candy Cane 1")
        self.assertEqual(route.mirror[0], "South Candy Cane 8")
        self.assertEqual(self.qualify(rows[:-1],[],mode="heritage"), [])

    def test_order_chord_and_timing_follow_notes_without_broadcast(self):
        notes = [
            event(25, 120, (60,.6)),event(235, 450, (63,1),(67,.7),(72,.8)),
            event(575, 670, (67,.5)),event(800, 995, (60,.7))]
        route = MelodyRoute("ring", tuple(f"Key {i}" for i in range(13)))
        keys = key_effects(notes,[route],song_length_ms=1100,frame_ms=25)
        notes_only = [(a.target,a.start_ms,a.end_ms,a.note) for a in keys if a.phase=="hold"]
        self.assertEqual(notes_only,[("Key 0",25,125,60),("Key 12",225,450,72),
                                    ("Key 3",225,450,63),("Key 7",225,450,67),
                                    ("Key 7",575,675,67),("Key 0",800,1000,60)])
        self.assertEqual(keys, key_effects(notes[::-1],[route],song_length_ms=1100,frame_ms=25))
        self.assertTrue(all(a.phase == "hold" for a in keys))
        self.assertTrue(all(a.level_end<=a.level_start for a in keys))

    def test_b_d_b_returns_to_one_numbered_prop_and_stops_at_note_off(self):
        route = MelodyRoute("spiral", tuple(f"Ring {i:02d}" for i in range(1, 9)))
        notes = [event(100, 350, (71, .7)), event(450, 700, (74, .8)),
                 event(800, 1050, (71, .9))]
        for item, part in zip(notes, ["VERSE", "BRIDGE", "CHORUS"]):
            item.part = part
        plan = key_effects(notes, [route], song_length_ms=1200, frame_ms=50)
        self.assertEqual([(e.target, e.note, e.start_ms, e.end_ms) for e in plan],
                         [("Ring 01", 71, 100, 350), ("Ring 08", 74, 450, 700),
                          ("Ring 01", 71, 800, 1050)])
        self.assertTrue(all(e.phase == "hold" for e in plan))

    def test_mirrored_pair_and_restrike_and_silence(self):
        route = MelodyRoute("heritage",tuple(f"N{i}" for i in range(7)),tuple(f"S{i}" for i in reversed(range(7))))
        notes = [event(50,600,(60,.5)),event(150,200,(60,1)),event(500,700,(84,.9))]
        keys=key_effects(notes,[route],song_length_ms=600,frame_ms=25,in_blackout=lambda t:t>=400)
        holds=[a for a in keys if a.phase=="hold"]
        self.assertEqual([(a.target,a.start_ms,a.end_ms) for a in holds],
                         [("N0",50,125),("S6",50,125),("N0",150,200),("S6",150,200)])
        self.assertGreater(holds[2].level_start,holds[0].level_start)
        self.assertEqual([(a.target, a.start_ms, a.end_ms) for a in keys if a.phase == "release"],
                         [("N0", 200, 275), ("S6", 200, 275)])
        self.assertEqual(key_effects([], [route],song_length_ms=900,frame_ms=25), [])
        self.assertEqual(key_effects(notes, [route],song_length_ms=900,frame_ms=25,eligible=lambda _e,_p:False), [])

if __name__=="__main__":
    unittest.main()
