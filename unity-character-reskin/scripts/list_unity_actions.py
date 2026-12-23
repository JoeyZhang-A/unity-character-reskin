"""Read-only discovery of Animator owners, controller states and scene hints.

Uses a small subset of Unity text serialization. Output is for choosing what
to inspect, never a verdict on actor identity, clip binding or compatibility.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re

from locate_unity import GUID, linked, project_files, read_metadata, scene_ok

BLOCK = re.compile(rb"(?m)^--- !u!(\d+) &(-?\d+)[^\r\n]*")
NAME = re.compile(rb"(?m)^  m_Name:[ \t]*([^\r\n]*)")
OWNER = re.compile(rb"(?m)^  m_GameObject:[ \t]*\{fileID:[ \t]*(-?\d+)")
CONTROLLER = re.compile(rb"(?m)^  m_Controller:[ \t]*([^\r\n]+)")
META = re.compile(r"(?m)^guid:\s*([a-fA-F0-9]{32})")
KINDS = {".unity", ".prefab", ".controller", ".overridecontroller"}


def label(block):
    match = NAME.search(block)
    value = match[1].decode("utf-8", "replace").strip() if match else ""
    if value.startswith('"'):
        try:
            return json.loads(value)
        except ValueError:
            pass
    return value.strip("'\"")


def documents(blob):
    last = None
    for current in BLOCK.finditer(blob):
        if last:
            yield last[1], last[2], blob[last.end():current.start()]
        last = current
    if last:
        yield last[1], last[2], blob[last.end():]


def controller_guid(block):
    entry = CONTROLLER.search(block)
    guid = GUID.search(entry[1]) if entry else None
    return guid[1].lower().decode("ascii") if guid else None


def discover(project, scene=None, limit=100, max_mb=64):
    root = Path(project).expanduser().resolve()
    if any(linked(root / d) for d in ("Assets", "ProjectSettings")):
        raise ValueError("Inspect linked project roots manually before scanning")
    if not (root / "Assets").is_dir() or not (root / "ProjectSettings/ProjectVersion.txt").is_file():
        raise ValueError("Expected a Unity project root with Assets and ProjectSettings")
    if scene is not None and not scene.strip():
        raise ValueError("Scene cannot be blank")
    if not 1 <= limit <= 5000 or not 1 <= max_mb <= 512:
        raise ValueError("limit must be 1..5000 and max-mb 1..512")
    warnings = []
    paths, ids = {}, {}
    consumers = defaultdict(set)
    states = defaultdict(list)
    overrides = {}
    actors, scenes = [], []
    for rel, kind in project_files(root, warnings):
        if kind not in KINDS:
            continue
        if kind == ".unity":
            if not scene_ok(scene, rel):
                continue
            scenes.append(rel)
        else:
            meta = read_metadata(root / (rel + ".meta"), warnings)
            guid = META.search(meta)
            if guid:
                key = guid[1].lower()
                if key in paths:
                    warnings.append("ambiguous GUID: " + rel)
                    paths[key] = None
                else:
                    paths[key] = rel
                ids[rel] = key
            else:
                warnings.append("missing GUID: " + rel)
        try:
            with (root / rel).open("rb") as handle:
                blob = handle.read(max_mb * 1024 * 1024 + 1)
        except OSError as error:
            warnings.append(str(error))
            continue
        if len(blob) > max_mb * 1024 * 1024:
            warnings.append("size limit: " + rel)
            continue
        if b"\0" in blob[:512] or not BLOCK.search(blob):
            warnings.append("not text YAML: " + rel)
            continue
        if kind in (".prefab", ".unity"):
            for ref in GUID.finditer(blob):
                consumers[ref[1].lower().decode("ascii")].add(rel)
        owners, animators = {}, []
        for class_id, file_id, block in documents(blob):
            if class_id == b"1":
                owners[file_id] = label(block)
            elif class_id == b"95":
                owner = OWNER.search(block)
                animators.append((file_id, owner[1] if owner else None, controller_guid(block)))
            elif class_id == b"1102":
                state = label(block)
                if state:
                    states[rel].append({"name": state, "file_id": file_id.decode("ascii")})
            elif class_id == b"221":
                overrides[rel] = controller_guid(block)
        for file_id, owner, guid in animators:
            actors.append((rel, file_id.decode("ascii"), owners.get(owner), guid))

    def scene_hints(source):
        stack, seen, result = [source], set(), set()
        while stack:
            node = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            if node.lower().endswith(".unity"):
                result.add(node)
            elif node in ids and paths.get(ids[node]) == node:
                stack.extend(consumers[ids[node]])
        return sorted(result)

    hints, results = {}, []
    for rel, file_id, name, guid in actors:
        if rel not in hints:
            hints[rel] = scene_hints(rel)
        if scene and not hints[rel]:
            continue
        controller = paths.get(guid)
        base = controller
        visited = set()
        while base in overrides:
            if base in visited:
                warnings.append("override cycle: " + base)
                base = None
                break
            visited.add(base)
            base = paths.get(overrides[base])
        results.append({"source": rel, "animator_id": file_id, "name": name,
                        "controller": controller, "state_source": base,
                        "states": states.get(base, []), "scene_hints": hints[rel]})
    results.sort(key=lambda a: (not a["scene_hints"], a["source"], a["animator_id"]))
    return {"runtime_verified": False, "scope": "Static Animator candidates only. Verify in the project.",
            "actor_count": len(results), "truncated": len(results) > limit, "actors": results[:limit],
            "scene_count": len(scenes), "warning_count": len(warnings), "warnings": warnings[:limit]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    parser.add_argument("--scene", help="Optional exact scene filename or Assets path")
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--max-mb", type=int, default=64)
    args = parser.parse_args()
    try:
        print(json.dumps(discover(args.project, args.scene, args.limit, args.max_mb), indent=2))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
