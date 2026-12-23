"""Offline examples using only synthetic Unity text assets and Python's standard library."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "unity-character-reskin" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from list_unity_actions import discover
from locate_unity import inspect


def actor(controller, name="Hero", index=1):
    return f"""--- !u!1 &{index}
GameObject:
  m_Name: {name}
--- !u!95 &{index + 100}
Animator:
  m_GameObject: {{fileID: {index}}}
  m_Controller: {{fileID: 9100000, guid: {controller}, type: 2}}
"""


def ref(guid):
    return f"""--- !u!1001 &200
PrefabInstance:
  m_SourcePrefab: {{fileID: 100100000, guid: {guid}, type: 3}}
"""


class Discovery(unittest.TestCase):
    def put(self, name, data, guid=None):
        p = self.root / "Assets" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(("%YAML 1.1\n" + data).encode() if isinstance(data, str) else data)
        if guid:
            p.with_name(p.name + ".meta").write_text("guid: " + guid + "\n", encoding="utf8")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "测试 Demo"
        settings = self.root / "ProjectSettings"
        settings.mkdir(parents=True)
        (settings / "ProjectVersion.txt").write_text("m_EditorVersion: 2022.3.0f1\n", encoding="utf8")
        self.put("Main.controller", """--- !u!1102 &15
AnimatorState:
  m_Name: Idle
--- !u!1102 &17
AnimatorState:
  m_Name: "\\u5C04\\u51FB"
--- !u!1102 &18
AnimatorState:
  m_Name: Idle
""", "a"*32)
        self.put("Variant.overrideController", "--- !u!221 &1\nAnimatorOverrideController:\n"
                 "  m_Controller: {fileID: 9100000, guid: " + "a"*32 + ", type: 2}\n", "b"*32)
        self.put("Hero.prefab", actor("b"*32), "c"*32)
        self.put("Parent.prefab", ref("c"*32), "d"*32)
        self.put("One/Level.unity", ref("c"*32))
        self.put("Two/Level.unity", ref("d"*32))
        self.put("Lobby.unity", actor("a"*32, "同名") + actor("a"*32, "同名", 2))

    def test_unity_state_keys_and_nested_references(self):
        info = discover(self.root)
        self.assertFalse(info["runtime_verified"])
        self.assertEqual(info["actor_count"], 3)
        hero = next(r for r in info["actors"] if r["name"] == "Hero")
        self.assertEqual(hero["controller"], "Assets/Variant.overrideController")
        self.assertEqual(hero["state_source"], "Assets/Main.controller")
        self.assertEqual([s["name"] for s in hero["states"]], ["Idle", "射击", "Idle"])
        self.assertEqual(len({s["file_id"] for s in hero["states"]}), 3)
        self.assertEqual(hero["scene_hints"], ["Assets/One/Level.unity", "Assets/Two/Level.unity"])

    def test_exact_scene_vs_ambiguous_filename(self):
        single = discover(self.root, "Assets/One/Level.unity")
        self.assertEqual(single["actor_count"], 1)
        self.assertEqual(single["actors"][0]["scene_hints"], ["Assets/One/Level.unity"])
        self.assertEqual(discover(self.root, "Level")["scene_count"], 2)
        self.assertEqual(discover(self.root, "Missing")["actor_count"], 0)
        self.assertEqual(inspect(self.root, "Hero", "Level")["status"], "multiple_candidates")

    def test_multiple_instances_are_distinct(self):
        actors = discover(self.root, "Lobby")["actors"]
        self.assertEqual([r["name"] for r in actors], ["同名", "同名"])
        self.assertNotEqual(actors[0]["animator_id"], actors[1]["animator_id"])

    def test_binary_asset_and_unresolved_controller(self):
        self.put("Opaque.prefab", b"\x00\x00", "e"*32)
        self.put("Missing.unity", actor("f"*32, "Other"))
        info = discover(self.root, "Missing")
        self.assertIn("not text YAML: Assets/Opaque.prefab", info["warnings"])
        self.assertIsNone(info["actors"][0]["controller"])
        self.assertEqual(info["actors"][0]["states"], [])

    def test_override_cycle(self):
        self.put("Variant.overrideController", "--- !u!221 &1\nAnimatorOverrideController:\n"
                 "  m_Controller: {fileID: 9100000, guid: " + "b"*32 + ", type: 2}\n", "b"*32)
        report = discover(self.root, "Level")
        self.assertTrue(any("cycle" in w for w in report["warnings"]))
        self.assertFalse(report["actors"][0]["states"])

    def test_limits_and_invalid_input(self):
        info = discover(self.root, limit=1)
        self.assertTrue(info["truncated"])
        self.assertEqual(len(info["actors"]), 1)
        self.assertEqual(info["actor_count"], 3)
        for options in ({"limit": 0}, {"max_mb": -1}, {"scene": " "}):
            with self.assertRaises(ValueError):
                discover(self.root, **options)
        with self.assertRaises(ValueError):
            discover(self.root.parent)

    def test_both_commands_are_read_only(self):
        def snapshot():
            return {p.relative_to(self.root): (p.stat().st_mtime_ns, p.read_bytes())
                    for p in self.root.rglob("*") if p.is_file()}
        before = snapshot()
        for script, args in (("list_unity_actions.py", []), ("locate_unity.py", ["Hero"])):
            result = json.loads(subprocess.check_output(
                [sys.executable, "-B", str(SCRIPTS / script), str(self.root), *args]))
            self.assertFalse(result["runtime_verified"])
        self.assertEqual(before, snapshot())


if __name__ == "__main__":
    unittest.main()
