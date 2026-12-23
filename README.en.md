# unity-character-reskin

[简体中文](README.md) · **English**

**Reskin a Unity character and rework only the animations you choose.** Pick a character and its animations, inspect the model and motion in Blender, then decide which Unity scenes to update.

[Download the latest release](https://github.com/JoeyZhang-A/unity-character-reskin/releases/latest) · [Overview PNG](docs/overview.en.png) · [Editable SVG](docs/overview.en.svg) · [MIT license](LICENSE) · Created by **Joey**

This Codex skill includes read-only inspection scripts. You can describe what you want in plain language, even if you don't know the names of the prefabs, bones, or animation controllers. Replace the sample paths and names below with your own.

## Quick start

1. **Install the skill.** Download the file ending in `-bundle.zip` from [Releases](https://github.com/JoeyZhang-A/unity-character-reskin/releases/latest). Unzip it and copy the `unity-character-reskin` folder containing `SKILL.md` into your home directory under `.agents/skills/`. If you're updating an existing installation, back it up and replace that copy. Keep only one active copy.
2. **Prepare your tools.** Use Codex with local file and command access. Have Blender, Python 3, and a Unity Editor version that matches your project available. Supply a character reference image or finished model. Animation references are optional. Creating new front, side, and back views requires image generation support.
3. **Start a conversation.** In Codex, type `$` to select the skill. Attach a reference image or provide a model path. Paste the example below with your own project path and character name. If the skill doesn't appear, check the folder layout and restart Codex. See the [official Codex guide](https://learn.chatgpt.com/docs/build-skills).

```text
$unity-character-reskin
Reply in English. Use the attachment to reskin Player in D:\Games\SnowRun.
Redo only turning and shooting. I'll choose scenes after reviewing the animations.
```

The skill defaults to Chinese. Include **“Reply in English”** in your first request for English instructions, choices, and review prompts.

| Platform | Expected file location |
| --- | --- |
| Windows | `%USERPROFILE%\.agents\skills\unity-character-reskin\SKILL.md` |
| macOS or Linux | `~/.agents/skills/unity-character-reskin/SKILL.md` |

The Unity project root is the folder containing both `Assets` and `ProjectSettings`. Keep the skill in the Codex skills directory, outside the Unity project.

## How to use each feature

### 1. Find your character and choose animations

If you're unsure which character the game uses, start with a read-only scan. You only need the project path for this step.

```text
$unity-character-reskin
Reply in English. Inspect D:\Games\SnowRun in read-only mode.
List the characters, animations, and related scenes you can find.
Wait for my choice before starting any production work.
```

The scan identifies candidates. Once Codex checks which instance the game actually uses, specify which animations to keep or replace. Each row below is a separate example reply.

| Goal | Example reply |
| --- | --- |
| Change the appearance only | Use the attached design for Player. Keep all existing animations. |
| Replace selected animations | Redo the left turn, right turn, and shooting animations for Player. Keep the rest. |
| Change part of an animation | Change only the upper body as Player raises the weapon. Preserve the leg animation, root motion, and shot timing. |
| Supply a motion reference | Use the attached animation as the reference for the left turn. Keep the original right turn. |
| Distinguish characters with the same name | Use the Player created by the gameplay spawner. Leave the main menu preview named Player alone. |

If several states share a clip, Codex checks whether the change can be isolated. If it can't, the workflow pauses to explain the impact. If scenes use different rigs for the same character, choose a reference rig now. You'll select the scenes to change in step 6.

### 2. Approve the design

Review the front, side, and back views. Check the silhouette, proportions, clothing, and clearance for equipment. You can request a change to one view.

> Keep the front and side views. Make the backpack a little smaller and show me the revised back view for approval.

### 3. Set the polygon budget and texture resolution

Codex proposes both values based on the existing character and the in-game camera. You can approve both recommendations at once or supply your own numbers. Here's one example.

> Aim for about 10,000 quads for the body in Blender. Keep the Unity character under 40,000 triangles including equipped gear. Use 2048 × 2048 textures for the body and 1024 × 1024 for accessories. I approve both settings. Start modeling.

Modeling waits until you've approved both values. If you approve one, Codex asks only about the remaining one.

### 4. Inspect the model in Blender

Open the model `.blend` file. Rotate the character to inspect the hands, feet, clothing, equipment, and textures from all sides. Check the measured polygon counts and texture dimensions against your choices. Rigging begins after you approve the model.

> I checked the model in Blender. The shape and textures look good. Proceed with the animations we agreed on in step 1.

### 5. Play the animations in Blender

Open the separate animated `.blend` file. Use the supplied action names, frame ranges, and playback instructions to review each animation. Look for joint deformation, clipping, foot sliding, equipment drift, and visible seams in loops.

> The left turn and glide look good. The right hand leaves the grip on frames 12–18 of the shooting animation. Fix just those frames and save a new version for review.

When you're happy with the result, reply **“I approve the animations. Show me the compatible scenes.”** Approving the animations leaves the Unity project untouched. Runtime aiming and hit detection still need to be tested in Unity.

### 6. Choose the Unity scenes

Codex lists the scene paths, character instances, and compatibility findings. Choose from the verified options. Even if you named a scene at the start, confirm your final selection here.

| Scope | Example reply |
| --- | --- |
| One scene | Update only the player in `Assets/Scenes/Race.unity`. |
| Several scenes | Apply the changes to scenes 1 and 3. Leave the menu and tutorial alone. |
| All verified scenes | Update every scene marked compatible in this list. |
| Blender files only | Deliver both Blender files for now. Leave my Unity project unchanged. |

> **When changes are written**
>
> The workflow keeps Unity read-only until you select the scenes. If shared assets would affect an unselected character, state, or scene, integration pauses. These approvals are instructions for Codex. There is no separate program enforcing write permissions.

## Workflow and deliverables

[![Installation, example prompt, and six review steps for unity-character-reskin](docs/overview.en.png)](docs/overview.en.png)

If you supply a finished model that needs no mesh edits, you can skip steps 2 and 4. The other approvals still apply. Only the steps affected by a revision need another review.

After you choose scenes, Codex checks spawning, animations, equipment, camera behavior, and interactions in each selected scene within the authorized test scope. It also checks that other characters and animations remain unchanged.

You receive editable Blender files, the integrated Unity character and animation settings, available previews, test results, and rollback instructions. If you defer Unity integration, the handoff ends with the Blender files. Codex reports any checks it couldn't complete.

## Developer tools

Run these commands from the repository root or the extracted bundle. Both discovery scripts use the Python standard library and print JSON. Start with a scan, then trace references to a specific character.

```bash
python -B unity-character-reskin/scripts/list_unity_actions.py "D:/Games/SnowRun"
python -B unity-character-reskin/scripts/locate_unity.py "D:/Games/SnowRun" "Player" --scene "Assets/Scenes/Race.unity"
python -B -m unittest discover -s tests -v
```

- [Character and animation discovery](unity-character-reskin/scripts/list_unity_actions.py) reads text-based scenes, prefabs, and controllers. Use `--scene` to narrow the search and `--limit` to change the result count. Static references alone can't establish what plays at runtime. Check spawned characters, binary assets, and blend trees separately.
- [Unity inspection](unity-character-reskin/references/unity.md) explains how to use `ReskinAudit.cs` to compare character snapshots, trace animation sources, and identify shared dependencies.
- [Blender production and inspection](unity-character-reskin/references/production.md) describes how to use `audit_blender.py` and interpret mesh statistics. Review motion by playing it in Blender.
- [Production settings](unity-character-reskin/references/standards.md) covers polygon budgets, texture sizes, and measurements after import.

The three internal reference guides above are in Chinese. You can ask Codex to explain any of them in English.

## License

[MIT License](LICENSE) · Copyright © 2026 Joey. Unity, Blender, game projects, character models, and third-party animation assets are not included.
