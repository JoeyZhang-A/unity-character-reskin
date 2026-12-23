# unity-character-reskin

**简体中文** · [English](README.en.md) · [English overview](docs/overview.en.png)

**给 Unity 角色换皮，只重做你选的动作。** 先选角色和动作，再在 Blender 里检查模型和动画，最后决定接入哪些 Unity 场景。

[下载最新版本](https://github.com/JoeyZhang-A/unity-character-reskin/releases/latest) · [查看介绍图](docs/overview.png) · [可编辑 SVG](docs/overview.svg) · [MIT](LICENSE) · 制作者 **Joey**

这是一个供 Codex 使用的 Skill，附带只读检查脚本。你可以直接描述要改什么，不必先知道动画控制器、骨骼或预制体的名字。下面的示例使用虚构的工程路径、角色名和场景名，使用时替换成自己的内容。

## 快速开始

1. **安装**。从 [Releases](https://github.com/JoeyZhang-A/unity-character-reskin/releases/latest) 下载名称以 `-bundle.zip` 结尾的分享包。解压后只复制包含 `SKILL.md` 的 `unity-character-reskin` 文件夹，到用户目录的 `.agents/skills/` 下。已安装旧版时先备份，再更新原目录，避免出现两份同名技能。
2. **准备环境**。使用可以访问本地文件和运行命令的 Codex。准备与项目匹配的 Unity 编辑器、Blender 和可用的 Python 3。提供角色参考图或模型，可选提供动作参考。新画三视图需要图像生成能力。
3. **开始对话**。在 Codex 输入 `$` 选择技能，附上参考图或模型，粘贴下面的示例。如果刚安装后找不到技能，重启 Codex 并检查路径。详见 [Codex 官方技能说明](https://learn.chatgpt.com/docs/build-skills)。

```text
$unity-character-reskin
用附件给 D:\Games\SnowRun 里的 Player 换皮。
只重做转向和射击，其他动作沿用。动作验收后我再选场景。
```

最终文件位置应为 `~/.agents/skills/unity-character-reskin/SKILL.md`。Windows 对应 `%USERPROFILE%\.agents\skills\unity-character-reskin\SKILL.md`。工程根目录是同时包含 `Assets` 和 `ProjectSettings` 的文件夹。技能文件放在 Codex 技能目录中，无需导入 Unity。

## 按功能使用

### 1. 扫描工程，选择角色和动作

不知道角色名时，可以先做只读检查。这一步不需要准备角色图。

```text
$unity-character-reskin
只读检查 D:\Games\SnowRun，列出能找到的角色、现有动作和相关场景。
先让我选，不要开始制作。
```

扫描结果是候选线索。确认实际使用的角色后，在同一对话中选择角色和动作。下表每一行都是独立的回复示例。

| 目的 | 可以这样说 |
| --- | --- |
| 只换外观 | 选择 Player，使用附件中的新造型，全部沿用原动作。 |
| 替换几项动作 | 选择 Player，重做左转、右转和射击，其他动作全部沿用。 |
| 只改动作的一部分 | 射击时只改上半身抬枪姿势，保留下半身滑行、位移和开火时机。 |
| 指定参考 | 用附件里的动作文件作为左转参考，右转继续用原动作。 |
| 区分同名角色 | 选择玩家生成器创建的 Player，不改主菜单展示用的同名角色。 |

若多个状态共用片段，先核实能不能只改指定状态。无法隔离时会暂停说明影响。同一角色在不同场景使用不同骨架时，先确定制作参考，实际接入范围留到最后选。

### 2. 确认外观

对照正面、侧面和背面确认比例、轮廓和装备空间。可以只指出要改的位置。

> 正面和侧面保留，背包缩小一点。请更新背面图后再让我确认。

### 3. 确认模型面数与贴图精度

Codex 结合原角色和游戏镜头给出两项建议。你可以回复「两项都按建议值，确认建模」，也可以改数值。下面只是一组示例。

> Blender 本体约 1 万个四边形，Unity 含常用装备少于 4 万个三角形。主体贴图 2048 × 2048，附件 1024 × 1024。确认按这两项制作。

只确认其中一项时，另一项仍需敲定。其他常规技术细节由 Codex 处理。

### 4. 在 Blender 验收模型

打开模型版 `.blend`，旋转查看正背面、手脚、衣物、装备和贴图。核对实际面数与贴图尺寸。确认模型后才开始绑定和动作适配。

> 模型已检查，造型和贴图通过。请按第 1 步确认的动作清单继续。

### 5. 在 Blender 实播动作

打开独立保存的动作版 `.blend`，按随附的动作名、帧段和切换方法逐一播放。检查关节变形、穿插、脚滑、装备跟随和循环衔接。可以针对某个动作返工。

> 左转和滑行通过。射击第 12 至 18 帧右手离开握把，请只修这一段，另存新版给我复查。

验收通过后请明确回复「动作通过，列出可接入的场景」。游戏实时瞄准、命中判定等需在 Unity 中另测。动作确认本身不会授权写入场景。

### 6. 选择接入场景

Codex 会列出场景路径、对应实例及兼容性。只从已核实的候选中选择。即使开头提过某个场景，也会在此处再次确认实际范围。

| 范围 | 回复示例 |
| --- | --- |
| 单选 | 只接入 `Assets/Scenes/Race.unity` 的玩家角色。 |
| 多选 | 接入清单中的第 1、3 项。不要改菜单和教学场景。 |
| 全部兼容 | 确认接入本次清单中全部已核实兼容的场景。 |
| 暂不接入 | 先交付两个 Blender 文件，保留现有 Unity 工程。 |

> **写入边界** 选择场景前，Unity 工程仅供只读核查。若无法将共享资源的影响限制在所选范围内，暂停接入。场景选择和各次确认由 Skill 指令引导执行，没有独立的权限拦截程序。

## 工作流程与交付

[![unity-character-reskin 的安装、调用方式和六次人工确认](docs/overview.png)](docs/overview.png)

直接使用指定成品且无需改模时，可以省略第 2、4 步。其余步骤保留。返工只重新确认受影响的内容。新版本影响已选场景时，会重新核实接入范围。

选定场景后，按授权范围逐个场景检查角色生成、动作、装备、镜头和交互，对比未选角色和动作。交付可编辑的 Blender 文件、已接入的 Unity 角色和动作配置、可用预览、验证记录及回退说明。若选择暂不接入，交付停在 Blender 阶段。缺少工具或验证条件时，说明具体未验证项。

## 开发者工具

以下命令在仓库根目录运行。定位脚本使用 Python 标准库，输出 JSON。建议先用扫描命令选角色，再用定位命令追踪引用。

```bash
python -B unity-character-reskin/scripts/list_unity_actions.py "D:/Games/SnowRun"
python -B unity-character-reskin/scripts/locate_unity.py "D:/Games/SnowRun" "Player" --scene "Assets/Scenes/Race.unity"
python -B -m unittest discover -s tests -v
```

- [角色与动作扫描](unity-character-reskin/scripts/list_unity_actions.py) 检查文本场景、预制体和控制器。通过 `--scene` 限定场景，使用 `--limit` 调整显示数量。状态名和静态引用不代表运行时行为。脚本生成、二进制资源和混合树等情况需要进一步核查。
- [Unity 检查指南](unity-character-reskin/references/unity.md) 说明如何使用 `ReskinAudit.cs` 比较角色快照、核实动作来源和检查共享影响。
- [Blender 制作与检查指南](unity-character-reskin/references/production.md) 包含 `audit_blender.py` 的用法和统计范围。动作效果需要实播检查。
- [制作标准](unity-character-reskin/references/standards.md) 说明如何区分面数统计口径、贴图尺寸和实际导入结果。

## 开源许可

[MIT License](LICENSE) · Copyright © 2026 Joey。本仓库不包含 Unity、Blender、游戏工程、角色模型或第三方动作素材。
