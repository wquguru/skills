---
name: pi-sub-agent
description: 将具体执行委派给 pi coding agent + ZenMux deepseek/deepseek-v4-pro（强执行模型，1M 上下文、推理型、便宜），Claude 负责任务匹配判断、任务书编写、驱动（一次性 pi -p 或 tmux 交互长程）、硬超时重试、独立验收与失败裁决。含 3D 素材来源、Spec-Driven、强类型可验证节点、推理档位开关等最佳实践。触发词：pi 委派、把执行外包给便宜模型、deepseek、deepseek-v4-pro、v4 pro 执行、pi sub agent
license: MIT
allowed-tools: "Read,Write,Edit,Bash,AskUserQuestion"
version: "2.0.0"
---

# Pi Sub-Agent：贵模型编排，便宜模型执行

把写码/生成类执行工作委派给 `pi + zenmux/deepseek/deepseek-v4-pro`，Claude 只做编排、驱动、验收。省的不只是钱（deepseek-v4-pro 计费 ~$0.44 输入 / $0.87 输出 每百万 token，远低于 Opus），更是 Claude 自己的上下文——执行细节全部留在 pi 会话里，Claude 只接收结论。

> **执行模型**：`deepseek/deepseek-v4-pro`（经 ZenMux 聚合，复用现有 ZenMux key）。1M 上下文、**推理型**（`capabilities.reasoning=true`）、**纯文本无多模态**。
>
> **方法论溯源（诚实标注）**：本 skill 的核心方法论与多数「坑」来自 **ling-3.0-flash 时代的实测对照实验**。执行模型已升级为能力更强的 deepseek-v4-pro，因此：① 凡明确标 `⚠️待实测` 的模型专属弱区判断，是**尚未在 deepseek 上独立复测的稳妥默认**，按保守做法执行即可，别当成已验证结论；② 与模型无关的流程纪律（Spec-Driven、独立验收、硬超时、失败裁决）与**仍走 ZenMux 通道**的坑（请求级死挂）继续适用。

## 0. 先判断值不值得委派（最重要的一步）

原则不变：**执行模型能力 < 任务难度时，委派比自己写更贵**（驱动开销 + 返修轮次可能反超）。deepseek-v4-pro 能力档明显高于 ling 级，这条风险显著下降，但不为零——仍先做任务-模型匹配：

| 放心委派 | 需谨慎 / 剥离弱项后再委派 |
|---|---|
| 逻辑/状态机、CRUD、模板化页面 | 复杂空间几何推理（尺度归一、bbox、Raycaster 命中）`⚠️待实测` |
| 结构化转换：NL→JSON、schema 约束输出 | 开放式设计决策（该 Claude 定，别外包） |
| 单文件或多文件自包含产物、按明确 spec 施工 | 需要跨很多轮的复杂调试（给它推理档 + 强类型可缓解，见 §1/§2） |
| 资源核验（会自己 curl/API 确认 URL 存在） | 视觉/听觉自检（**无多模态**，见 §5） |

设计任务时主动**把最容易翻车的部分从执行方职责里剥离或前置**（如：空间数学放进确定性代码层由 Claude 预算，只让执行方做 NL→命令翻译 / 照 spec 装配）——同一个模型，任务形状对了，成绩能翻几个档。

### 0.1 资源/3D 类任务：复杂空间推理仍建议 Claude 预算 `⚠️待实测`

两条对执行方友好的形状，共同点是不让它同时既设计几何又算空间关系：

- **要真实/复杂模型** → 别让它手搓几何，**把免费素材库入口当显式步骤写进任务书**，它只管加载、场景逻辑与交互调度。
- **要风格化/自建几何**（如 Q 版角色、磁带机）→ 让它堆 primitive，但**坐标、尺度、比例、朝向尽量由 Claude 预先算好写进 spec**，执行方做"照 spec 逐件拼装"。

**稳妥默认**：尺度归一（`updateMatrixWorld(true)` + bbox）、Raycaster 命中、自适应相机距离这类确定性数学，**由 Claude 预算成成品代码块贴进任务书**，执行方只粘贴不改公式。deepseek-v4-pro 推理更强、也许能自己做对，但这是历史上最易翻车处；复杂几何**至少**让它先复述空间方案再动手（Spec-Driven，§2）。（实测教训：任务书里 Claude 写错一句 `rotation.x=Math.PI/2`，执行方照抄不误——spec 正确性永远是你的责任。）

- **免费 3D/游戏素材来源**（可写进任务书，均于 2026-07 curl 200 复核）：
  - `https://threejsassets.com/` — three.js 就绪素材
  - `https://www.kenney.nl/` — CC0 游戏素材（模型/贴图/音效）
  - `https://github.com/Fasani/three-js-resources` — three.js 素材/工具资源索引
  - `https://github.com/KhronosGroup/glTF-Sample-Assets` — 官方 glTF 样例，raw 直链稳定可用（实测可作 rigged 替身模型）
- **免登录 rigged 替身模型的直链**（找不到特定角色时按规格降级用，raw 直连、可跨域 fetch，2026-07 复核 200）：
  - `https://raw.githubusercontent.com/mrdoob/three.js/master/examples/models/gltf/RobotExpressive/RobotExpressive.glb` — 带骨骼动画的机器人
  - `https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/RiggedFigure/glTF-Binary/RiggedFigure.glb` — 简易 rigged 人形
  用替身时在页面**如实标注"替代模型"**。
- **别写进"免登录直链"任务书的坑**：poly.pizza 下载走 reCAPTCHA 实测 403，Sketchfab 要 OAuth——某些角色的免登录直链就是不存在。
- **3D 草图/运镜走 Blender MCP**：让执行方调 Blender MCP 用基础几何体搭布局、设摄像机轨迹，产出粗模当视频生成底稿，而非死磕手写几何。

## 1. 前置检查

```bash
pi --list-models 2>/dev/null | grep -i 'deepseek-v4-pro' || echo "NOT-CONFIGURED"
```

`NOT-CONFIGURED` → 该模型未接入。经 ZenMux 接入（复用现有 ZenMux key）只需在 `~/.pi/agent/models.json` 的 `zenmux` provider `models` 数组里加一条：

```json
{
  "id": "deepseek/deepseek-v4-pro",
  "name": "DeepSeek V4 Pro (ZenMux)",
  "reasoning": true,
  "thinkingLevelMap": { "minimal":"high","low":"high","medium":"high","high":"high","xhigh":"high","max":"high" },
  "input": ["text"],
  "contextWindow": 1000000,
  "maxTokens": 32768,
  "cost": { "input": 0.435, "output": 0.87, "cacheRead": 0.003625, "cacheWrite": 0 }
}
```
（ZenMux catalog id 可用 `curl -s https://zenmux.ai/api/v1/models -H "Authorization: Bearer $ZENMUX_API_KEY"` 复核。若无 ZenMux key，跑 `/pi-setup` 配一个。）加完 `pi --list-models | grep deepseek-v4-pro` 应看到 `context 1M / thinking yes / images no`，再发一条 `pi -p "回OK"` 冒烟确认联通。

**推理档位**：deepseek-v4-pro 是推理型，**委派编码任务建议开思考**（让它在"写-测-喂报错"里自查纠错）。上表 `thinkingLevelMap` 已把常用档位映射到 `high`（DeepSeek 低档位多为 `null`/不支持，映射到 high 最稳）。纯批量/低延迟的结构化转换任务想省 token，可临时压低。

## 2. 写任务书（一次给全，不指望澄清）

任务书质量决定产出质量（即便执行方会推理，仍别指望它猜你的意图）。必含五要素：

1. **目标**：一句话 + 产物形态（如"单文件 index.html，无构建步骤"）。
2. **硬性约束**：技术选型、禁止事项（如"禁止手搓几何体"）、CDN/依赖方式。
3. **资源**：外部 URL **Claude 先自己 `curl -sI -L` 验证过再写进任务书**；把"先确认资源存在再用"写成显式步骤。
4. **验收标准**：写明你将如何验收（零 console error、截图哪些功能等），让它对着靶子施工。
5. **汇报格式**：完成后报告最终选用的资源 URL、验证方式、自检结果，以及**是否改动了你给的成品代码/坐标（应为「无」）**。

**spec 的正确性是你的责任**：执行方会**忠实执行**任务书，包括你写错的地方——它不会替你 catch spec bug。几何/坐标/朝向这类你替它算好的数，写进任务书前自己先过一遍脑子。

两条放大产出质量的写法：

- **施工前先对规格（Spec-Driven）**：复杂/多文件改动，先让它**复述任务并列出"本次要改哪些部分"**，你核对无误再放它动手。deepseek 有 1M 上下文，漏改风险低于 ling 级，但联动修改仍易架构漂移，先对齐一次比事后返工便宜。
- **优先强类型语言**：能上 TypeScript 就别用裸 JS。编译器的严格报错是它"写-测-喂报错"自愈闭环的**可验证节点**。同理批量结构化输出用 JSON Schema/Pydantic 约束。
- **「替换函数/整块重写」要显式写"删除旧的 X"**：实测执行方在"用新函数替换旧函数"时**容易留下旧定义**，JS 里重复的 `function` 声明是**致命 SyntaxError→整页白屏**。任务书里把"删除原 X"写成显式步骤；验收时优先对产物做语法检查（见 §5 第 2 条）。

## 3. 驱动

### 一次性任务：`pi -p`（含硬超时）

```bash
cd <工作目录> && pi --provider zenmux --model deepseek/deepseek-v4-pro -p "<任务书>"
```

**必须包硬超时**：ZenMux 偶发**请求级死挂**（进程 CPU 冻结、零输出，实测约 1/10 会话）。macOS 默认**没有 `timeout`**，用以下之一：

- 有 GNU coreutils：`gtimeout 600 pi --provider zenmux --model deepseek/deepseek-v4-pro -p "..."`
- 便携看门狗（无 coreutils）：
  ```bash
  pi --provider zenmux --model deepseek/deepseek-v4-pro -p "..." & PID=$!
  ( sleep 600; kill -0 $PID 2>/dev/null && kill $PID 2>/dev/null ) & WD=$!
  wait $PID; kill $WD 2>/dev/null
  ```
- 在本 agent 环境里：直接用 Bash 工具的 `run_in_background: true` 起 pi，再用 Monitor/轮询看输出——这天然带超时且不占前台。

超时后先 `curl -s -o /dev/null -w '%{http_code}' https://zenmux.ai/api/v1` 确认网关可达（秒回即可，404 也算通），然后原样重跑——瞬态故障重跑通常立刻成功。最多重试 2 次。

### 多轮/长程任务：tmux 交互会话（推荐，天然免 `timeout`）

同一会话连续多轮（保留 pi 侧上下文），Claude 轮询驱动：

```bash
tmux new-session -d -s pi-sub -x 220 -y 50 -c "<工作目录>"
tmux send-keys -t pi-sub -l 'pi'; tmux send-keys -t pi-sub Enter
# 首次启动可能出 trust-folder 提示（Enter 确认）；确认状态栏显示 deepseek/deepseek-v4-pro 再发任务
# 若默认模型不是它：进 pi 后可 Ctrl+P 切换，或用 --model 启动：pi --provider zenmux --model deepseek/deepseek-v4-pro

tmux send-keys -t pi-sub -l '<任务书或反馈>'; tmux send-keys -t pi-sub Enter
tmux capture-pane -t pi-sub -p | tail -40   # 轮询，间隔 20-60s；本 agent 里可用后台循环检测 "Working..." 消失来判空闲
```

**启动即挂起（job control quirk，实测高频）**：`pi` 一起就被 shell 挂到后台，`capture-pane` 返回**完全空白**、trust 提示都不显示。判据：`ps aux | grep '[p]i'` 看到 pi 进程状态为 `T`（stopped）。解法：`tmux send-keys -t pi-sub -l 'fg'; tmux send-keys -t pi-sub Enter` 拉回前台，trust 提示随即出现。别把空白 pane 误判为启动失败去重开。

挂死判定两条都要：
- **5 分钟零新输出** → 杀掉重开，计一次挂死；
- **有输出但无进展**（陷入重复执行相同 grep/自检命令的死循环）→ 同样按挂死处理，发一条打断消息或重开。

## 4. 修复反馈（结构化，限量）

验收失败时用结构化 bug 报告喂回：**「当前情况是…（含具体报错/截图观察），预期情况是…（引用验收标准）」**。一次只报一个问题域；坐标/数值类修复**把算好的确切值直接写进反馈**（执行方照抄=它的强项）。**同一问题最多 2 次反馈**——2 次修不好即触发裁决（§6），继续喂只会烧 token 不会收敛。

## 5. 独立验收（绝不信任执行方自报"完成"）

执行方会自报 "All checks passed / 已完成"，照单全收等于没验收。Claude 亲自跑：

1. **外链**：产物里全部外部 URL `curl -sI -L` 逐个 200。
2. **静态 review / 语法检查**：API 用法、回调结构、明显 bug；单文件 web 产物**先抽出脚本体 `node --check`**（能一秒逮到重复声明/括号不配等致命 SyntaxError——这类会让整页白屏而 console 未必立刻可见）。
   ```bash
   awk '/<script type="module">/{f=1;next} /<\/script>/{f=0} f' index.html > /tmp/m.mjs && node --check /tmp/m.mjs
   ```
3. **运行时**：web 产物起 `python3 -m http.server` + agent-browser 打开——console 零 error、截图确认功能可见（含**手机竖屏视口**）、模拟点击/拖拽/按键验证交互；脚本类直接跑并断言输出。
4. 验收产物（截图、curl/node --check 结果）存盘，和结论一起写进运行日志。

deepseek-v4-pro **纯文本、无多模态**（catalog `input_modalities:["text"]` 复核）——看不懂截图/音频，做不了视觉自检。这正是运行时/截图验收必须由 Claude 亲自跑的原因：执行方连"页面长歪了 / 磁带被挡住看不见"都感知不到，却照报"已完成"。

连它能做的文本级自检也别过度指望：执行方起本地 server 后自己 `curl localhost` 可能因 shell 里的 `http_proxy` 一路 502、卡进"反复重试 curl"的死循环（§3 第二种挂死）。别让它自证运行时——直接告诉它"不用自己验，我来渲染验收"，把轮次省下来。

## 6. 失败裁决与记录

- 同一问题 2 次反馈未修复 → 判定**超出能力圈**：Claude 收回自己写、或重设计任务形状（见 §0）再委派。如实记录降级原因——这是数据不是丢脸。
- **纯机械小修（删死代码/改一个常量）Claude 可直接接手**，比再走一个委派往返更省（生产模式下，见边界）。
- 全程计量：pi 侧轮次、挂死/重试次数、Claude 侧驱动 token + deepseek 计费。事后对比"委派总成本 vs 自己写"，回填 §0 的判断表（尤其把 deepseek 的真实弱区补进 `⚠️待实测` 处）。

## 边界

- 密钥绝不进任务书/日志（pi 配置已用惰性 shell 读 ZenMux key）。
- 生产模式下验收通过即可交付，Claude 可在裁决后 / 对机械小修接手改码；若是对照实验/评测，执行方必须独立完成全部代码，Claude 只反馈不改码。
- tmux 会话任务结束后保留供用户复查，报告里给出 `tmux attach -t <session>`。
- 需要更便宜的批量吞吐档时可另配 ling-3.0-flash 等更小模型，但本 skill 以 deepseek-v4-pro 为准；换更小模型时 §0/§0.1 的"剥离空间推理"约束要收得更紧。
