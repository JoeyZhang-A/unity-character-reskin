// Editor-only, read-only. Execute in memory with entry ReskinAudit.Main after selecting
// one visual root, or call ReskinAudit.Capture(root) from a temporary Editor runner.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEditor;
using UnityEditor.Animations;

public static class ReskinAudit
{
    [Serializable] class MeshInfo
    {
        public string path, mesh, kind;
        public bool active, enabled, visibleToAnyCamera;
        public int bones, missingBones, emptyMaterialSlots, shaderErrors, otherSubmeshes;
        public long triangles;
    }

    [Serializable] class AnimatorInfo
    {
        public string path, controller, avatar;
        public bool active, enabled, humanoid, rootMotion;
        public string[] clips, parameters, states, unresolvedTransformPaths;
    }

    [Serializable] class Report
    {
        public string scene, root;
        public bool playing, prefabAsset;
        public int missingScripts, enabledSkins, lodGroups;
        public long enabledTrianglesBeforeLod;
        public List<MeshInfo> meshes = new List<MeshInfo>();
        public List<AnimatorInfo> animators = new List<AnimatorInfo>();
    }

    static void AddStates(AnimatorStateMachine group, string prefix, List<string> states)
    {
        if (!group) return;
        foreach (var node in group.states)
            if (node.state) states.Add(prefix + "." + node.state.name);
        foreach (var nested in group.stateMachines)
            if (nested.stateMachine) AddStates(nested.stateMachine, prefix + "." + nested.stateMachine.name, states);
    }

    static AnimatorInfo DescribeAnimator(Animator anim, Transform root)
    {
        var runtime = anim.runtimeAnimatorController;
        var clips = runtime ? runtime.animationClips.Where(c => c).Distinct().ToArray() : new AnimationClip[0];
        var graph = runtime;
        if (graph is AnimatorOverrideController overrides) graph = overrides.runtimeAnimatorController;
        var controller = graph as AnimatorController;
        var states = new List<string>();
        if (controller)
            foreach (var layer in controller.layers) AddStates(layer.stateMachine, layer.name, states);
        var missing = new HashSet<string>();
        foreach (var clip in clips)
            foreach (var b in AnimationUtility.GetCurveBindings(clip))
                if (b.type == typeof(Transform) && !string.IsNullOrEmpty(b.path) && !anim.transform.Find(b.path))
                    missing.Add(clip.name + " => " + b.path);
        return new AnimatorInfo {
            path = AnimationUtility.CalculateTransformPath(anim.transform, root),
            active = anim.gameObject.activeInHierarchy, enabled = anim.enabled,
            controller = runtime ? runtime.name : "", avatar = anim.avatar ? anim.avatar.name : "",
            humanoid = anim.avatar && anim.avatar.isHuman, rootMotion = anim.applyRootMotion,
            clips = clips.Select(c => c.name).OrderBy(n => n).ToArray(),
            parameters = controller ? controller.parameters.Select(p => p.name + "/" + p.type).ToArray() : new string[0],
            states = states.ToArray(), unresolvedTransformPaths = missing.OrderBy(n => n).ToArray()
        };
    }

    public static string Capture(GameObject root)
    {
        if (!root) throw new ArgumentException("Select the intended character hierarchy root.");
        var report = new Report {
            scene = root.scene.path, root = AnimationUtility.CalculateTransformPath(root.transform, null),
            playing = EditorApplication.isPlaying, prefabAsset = EditorUtility.IsPersistent(root),
            missingScripts = root.GetComponentsInChildren<Transform>(true).Sum(
                t => GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(t.gameObject)),
            lodGroups = root.GetComponentsInChildren<LODGroup>(true).Length
        };
        foreach (var render in root.GetComponentsInChildren<Renderer>(true))
        {
            var skin = render as SkinnedMeshRenderer;
            if (!skin && !(render is MeshRenderer)) continue;
            var filter = render.GetComponent<MeshFilter>();
            var mesh = skin ? skin.sharedMesh : (filter ? filter.sharedMesh : null);
            var materials = render.sharedMaterials;
            var info = new MeshInfo {
                path = AnimationUtility.CalculateTransformPath(render.transform, root.transform),
                kind = skin ? "skinned" : "rigid", mesh = mesh ? mesh.name : "",
                active = render.gameObject.activeInHierarchy, enabled = render.enabled,
                visibleToAnyCamera = render.isVisible,
                bones = skin ? skin.bones.Length : 0, missingBones = skin ? skin.bones.Count(b => !b) : 0,
                emptyMaterialSlots = materials.Count(m => !m),
                shaderErrors = materials.Count(m => m && (!m.shader || ShaderUtil.ShaderHasError(m.shader)))
            };
            if (mesh)
                for (int i = 0; i < mesh.subMeshCount; ++i)
                {
                    long count = mesh.GetIndexCount(i);
                    if (mesh.GetTopology(i) == MeshTopology.Triangles) info.triangles += count / 3;
                    else if (mesh.GetTopology(i) == MeshTopology.Quads) info.triangles += count / 4 * 2;
                    else info.otherSubmeshes++;
                }
            if (mesh && mesh.subMeshCount > 0 && materials.Length == 0) info.emptyMaterialSlots++;
            if (info.active && info.enabled)
            {
                report.enabledTrianglesBeforeLod += info.triangles;
                if (skin) report.enabledSkins++;
            }
            report.meshes.Add(info);
        }
        foreach (var anim in root.GetComponentsInChildren<Animator>(true))
            report.animators.Add(DescribeAnimator(anim, root.transform));
        return JsonUtility.ToJson(report, true);
    }

    public static string Main()
    {
        if (Selection.gameObjects.Length != 1) throw new ArgumentException("Select exactly one character root.");
        return Capture(Selection.activeGameObject);
    }
}
