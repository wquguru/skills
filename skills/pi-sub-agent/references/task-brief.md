# 写任务书与驱动

把任务交给 pi 之前要写清楚什么，以及怎么驱动它跑完（一次性 `pi -p` 与 tmux 长程两种模式）。判断值不值得委派、验收与失败裁决留在 SKILL.md。

## Navigation

- [2. 写任务书（一次给全，不指望澄清）](#2-写任务书一次给全不指望澄清)
  - [2.3 没有编译器，就自己造一个可验证节点](#23-没有编译器就自己造一个可验证节点)
  - [2.4 产物规模 vs `maxTokens`：一条可以先算的硬约束](#24-产物规模-vs-maxtokens一条可以先算的硬约束)
- [3. 驱动](#3-驱动)
  - [一次性任务：`pi -p`（含硬超时）](#一次性任务pi--p含硬超时)
  - [多轮/长程任务：tmux 交互会话（推荐，天然免 `timeout`）](#多轮长程任务tmux-交互会话推荐天然免-timeout)

---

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

### 2.3 没有编译器，就自己造一个可验证节点

给 ling 的核心拐杖是"强类型编译或 schema 兜底"。但有整类任务天然没有：**单文件 + CDN 的
前端产物**（无 tsc、无 schema，`node --check` 只能抓语法）、纯 canvas/WebGL 渲染、shell 胶水。
这时**由 Claude 写一个无头验证脚本，当任务书的一部分交付**，让它替代编译器：

```js
// Claude 预先写好；任务书写明"只运行，不修改"
await page.goto('http://localhost:8099/');
await page.click('#btnStart');
await new Promise(r => setTimeout(r, 2000));
const probe = await page.evaluate(() => ({
  errs:  window.__errs,                              // console + pageerror 收集
  h:     [-80,-40,0,40,80].map(x => terrainH(x, 0)), // 关键函数值域探针
  calls: renderer.info.render.calls,                 // draw call 上限
}));
```

要点：

- **断言给数值，不给形容词**：`terrainH` 在 `x∈[-80,80]` 必须落在 `[-8, 30]`；
  `calls < 400`；`errs.length === 0`。执行方要的是红/绿信号，不是审美判断。
- 把探针挂在 `window` 上（或导出）作为**硬性接口写进 spec**，否则每轮 harness 都要改。
- 无头跑 WebGL 需要 `--enable-unsafe-swiftshader --use-angle=swiftshader`；
  帧率会掉到个位数（"滑了 5 米速度 94 km/h"就是这么来的），但**画面正确性不受影响**，
  截图照样能用来判断渲染对不对。

### 2.4 产物规模 vs `maxTokens`：一条可以先算的硬约束

写任务书前先估产物行数，跟执行方的 `maxTokens` 对一下：

| 模型 | `maxTokens` | 单轮可写代码量（约 3 字符/token） |
|---|---|---|
| `ling-3.0-flash` | 8192 | ~25k 字符 ≈ **600–800 行** |
| `deepseek-v4-pro` | 32768 | ~100k 字符 ≈ 2500+ 行 |

超了就必须提前拆，二选一：

- **拆成多文件**（前端可用 `<script type="module">` 引外部 `.js`，依然零构建），每个单元单轮写得完；
- **禁止全文件重写**，任务书写死"只允许定点补丁 / 只输出改动的函数"。

不拆的后果是它中途被截断、或者自作主张精简掉一半功能还报"已完成"。
**产物量级本身就是选模型的一个理由**——900 行的单文件产物，光这一条就该走 deepseek 档。

## 3. 驱动

> 下方命令以 `--model deepseek/deepseek-v4-pro` 示例；用廉价快档时把它换成 `--model inclusionai/ling-3.0-flash`，其余流程一致。tmux 里也可用 `--model` 启动或进 pi 后 `Ctrl+P` 切换，发任务前**先看状态栏确认是目标模型**。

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
