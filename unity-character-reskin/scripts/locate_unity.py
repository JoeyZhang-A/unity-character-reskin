"""Read-only Unity text-asset search. Candidate paths are not runtime evidence."""
import argparse
import collections
import concurrent.futures
import json
import os
from pathlib import Path
import re
import sys

MODELS = {".fbx", ".blend", ".obj", ".dae", ".glb", ".gltf", ".vrm"}
LINKS = {".unity", ".prefab", ".asset", ".controller", ".overridecontroller"}
GUID = re.compile(rb"guid:\s*([0-9a-fA-F]{32})")
LABEL = re.compile(rb"(?m)^[ \t]*(?:-[ \t]*)?(?:m_Name|value|m_Address|m_AssetName|m_RuntimeKey):[ \t]*([^\r\n]{1,360})\r?$")
LOAD = re.compile(r"Resources\s*\.\s*Load|Addressables|Instantiate|Spawn|LoadAsset", re.I)
SCRIPT_TOKEN = re.compile(r"[\w.-]+")
NUMERIC = re.compile(r"\b0[xX][0-9a-fA-F_]+[uUlL]*\b|\b[0-9a-fA-F]{16,}\b")
ESCAPE = re.compile(r"\\u([0-9a-fA-F]{4})")


def linked(p):
    return p.is_symlink() or getattr(p, "is_junction", lambda: False)()


def project_files(root, warnings):
    def note(error):
        warnings.append("walk: " + str(error))
    for folder, dirs, files in os.walk(root / "Assets", onerror=note):
        base = Path(folder)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not linked(base / d))
        for name in sorted(files):
            kind = os.path.splitext(name)[1].lower()
            if kind in LINKS or kind in MODELS or kind == ".cs":
                p = base / name
                if not linked(p):
                    yield p.relative_to(root).as_posix(), kind


def key(text):
    return re.sub(r"[\s_.-]+", "", text.casefold())


def scene_ok(hint, rel):
    if not hint:
        return True
    p = hint.strip().replace("\\", "/").casefold()
    if not p.endswith(".unity"):
        p += ".unity"
    return p == (rel if "/" in p else rel.rsplit("/", 1)[-1]).casefold()


def read_metadata(path, warnings):
    try:
        if not path.exists() or linked(path):
            return ""
        return path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as e:
        warnings.append(str(e))
        return ""


def inspect(root, target, scene=None, limit=20, max_mb=64):
    # No imports or writes inside the project. Ignore Unity-generated caches.
    root = Path(root).expanduser().resolve()
    marker = root / "ProjectSettings/ProjectVersion.txt"
    if not marker.is_file() or not (root / "Assets").is_dir():
        raise ValueError("Expected a Unity project root with Assets and ProjectSettings/ProjectVersion.txt")
    if linked(root / "Assets") or linked(root / "ProjectSettings"):
        raise ValueError("Inspect linked project roots manually before scanning")
    if not key(target) or (scene is not None and not scene.strip()):
        raise ValueError("Pass a non-empty character name and, if used, a scene name or Assets path")
    if not (1 <= limit <= 200 and 1 <= max_mb <= 512):
        raise ValueError("limit must be 1..200 and max-mb 1..512")
    warnings = []
    version = re.search(r"(?m)^m_EditorVersion:\s*(\S+)", read_metadata(marker, warnings))
    build = read_metadata(marker.with_name("EditorBuildSettings.asset"), warnings)
    enabled = set(re.findall(r"(?m)^\s*-\s*enabled:\s*1\s*\n\s*path:\s*([^\r\n]+)", build))
    # Last saved editor context is a search hint, never proof of the current scene.
    setup = root / "Library/LastSceneManagerSetup.txt"
    active_hint = set()
    if setup.is_file() and not linked(root / "Library") and not linked(setup):
        for entry in re.split(r"(?m)^[ \t]*-[ \t]+path:[ \t]*", read_metadata(setup, warnings))[1:]:
            if re.search(r"(?m)^\s*isActive:[ \t]*1[ \t]*$", entry):
                active_hint.add(entry.split("\n", 1)[0].strip().strip('"'))
    wanted = key(target)
    names = {}
    contents = {}
    refs = collections.defaultdict(list)
    scripts = []
    scenes = []
    count = collections.Counter()

    def scan(info):
        rel, kind = info
        path = root / rel
        matched = wanted in key(path.stem)
        result = (rel, kind, matched, [], set(), None)
        if kind in MODELS or (kind == ".unity" and not scene_ok(scene, rel)):
            return result
        try:
            if path.stat().st_size > max_mb * 1024 * 1024:
                return (*result[:-1], "size limit: " + rel)
            with path.open("rb") as handle:
                header = handle.read(512)
                if b"\0" in header or (kind in LINKS and header and b"%YAML" not in header and b"--- !u!" not in header):
                    return (*result[:-1], "not text YAML: " + rel)
                blob = header + handle.read()
            if kind == ".cs":
                source = blob.decode("utf-8-sig", "replace")
                hits = []
                for i, line in enumerate(source.splitlines(), 1):
                    if line.strip().startswith(("//", "/*", "*")) or wanted not in key(line):
                        continue
                    # Never join adjacent source words into a fake actor name.
                    cleaned = NUMERIC.sub(" ", line)
                    if target.casefold() not in cleaned.casefold() and not any(
                        wanted in key(token) for token in SCRIPT_TOKEN.findall(cleaned)
                    ):
                        continue
                    hits.append({"line": i, "loader_hint": bool(LOAD.search(line))})
                hits.sort(key=lambda x: not x["loader_hint"])
                return rel, kind, matched, hits[:6], set(), None
            labels = []
            for hit in LABEL.finditer(blob):
                label = hit[1].decode("utf-8", "replace").strip().strip('"')
                label = ESCAPE.sub(lambda m: chr(int(m[1], 16)), label)
                if wanted in key(NUMERIC.sub(" ", label)) and label not in labels:
                    labels.append(label)
                if len(labels) >= 4:
                    break
            return rel, kind, matched, labels, {m[1].lower() for m in GUID.finditer(blob)}, None
        except OSError as e:
            return (*result[:-1], str(e))

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for rel, kind, named, hits, dep, problem in pool.map(scan, project_files(root, warnings)):
            count[kind] += 1
            if problem:
                warnings.append(problem)
            if kind == ".unity":
                if scene_ok(scene, rel):
                    scenes.append(rel)
                else:
                    continue
            if named:
                names[rel] = kind
            if kind == ".cs" and (named or hits):
                scripts.append({"path": rel, "mentions": hits})
            if hits:
                contents[rel] = hits
            for guid in dep:
                refs[guid].append(rel)

    # Follow GUIDs back to consumers, retaining one shortest path per evidence type.
    # Script references, equipment and inactive objects are all only leads.
    paths = collections.defaultdict(list)
    groups = (("asset", [p for p, k in names.items() if k not in {".cs", ".unity"}]),
              ("label", [p for p in contents if p.lower().endswith(tuple(LINKS))]),
              ("script", [s["path"] for s in scripts]))
    meta_cache = {}
    for source, seeds in groups:
        queue = collections.deque((p, [p]) for p in seeds)
        seen = set(seeds)
        while queue:
            rel, chain = queue.popleft()
            if rel.lower().endswith(".unity"):
                paths[rel].append({"via": source, "chain": chain})
                continue
            if rel not in meta_cache:
                meta = root / (rel + ".meta")
                try:
                    if not meta.is_file() or linked(meta):
                        warnings.append("missing or linked meta: " + rel)
                        meta_cache[rel] = None
                    else:
                        with meta.open("rb") as stream:
                            hit = re.search(rb"(?m)^guid:\s*([a-fA-F0-9]{32})", stream.read(4096))
                        meta_cache[rel] = hit[1].lower() if hit else None
                        if not hit:
                            warnings.append("no GUID: " + rel)
                except OSError as e:
                    warnings.append(str(e))
                    meta_cache[rel] = None
            for parent in refs.get(meta_cache[rel], ()):
                if parent not in seen:
                    seen.add(parent)
                    queue.append((parent, chain + [parent]))

    candidates = [{"path": s, "enabled_in_build_settings": s in enabled,
                   "last_active_hint": s in active_hint, "labels": contents.get(s, []),
                   "traces": paths.get(s, [])} for s in scenes if s in paths or scene]
    candidates.sort(key=lambda s: (not s["last_active_hint"], -len(s["traces"]), not s["enabled_in_build_settings"], s["path"]))
    scripts.sort(key=lambda a: (not any(x["loader_hint"] for x in a["mentions"]), a["path"]))
    models = [r for r, ext in names.items() if ext in MODELS or ext == ".prefab"]
    models.sort(key=lambda r: (key(Path(r).stem) != wanted, not r.lower().endswith(".prefab"), r))
    if scene and not candidates:
        status = "scene_not_found"
    elif len(candidates) > 1:
        status = "multiple_candidates"
    elif not candidates or not candidates[0]["traces"]:
        status = "no_static_match"
    else:
        status = "candidate_requires_verification"
    return {"project": str(root), "unity": version[1] if version else None, "target": target,
            "requested_scene": scene, "status": status, "runtime_verified": False,
            "scope": "Asset search only. Last active scene is a cache hint. Verify actual visual and loader in Unity.",
            "counts": {"scenes_in_project": count[".unity"], "scenes_considered": len(scenes),
                       "candidates": len(candidates), "model_or_prefab_names": len(models),
                       "script_matches": len(scripts), "warnings": len(warnings)},
            "scenes": candidates[:limit], "prefabs_and_models": models[:limit],
            "scripts": scripts[:limit], "warnings": warnings[:limit]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    parser.add_argument("target")
    parser.add_argument("--scene", help="Exact scene name or Assets/.../*.unity path")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--max-mb", type=int, default=64, help="Per text file, default 64 MiB")
    args = parser.parse_args()
    try:
        report = inspect(args.project, args.target, args.scene, args.limit, args.max_mb)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
