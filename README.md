# 🤖 Mini Claude Code

> 从零手写的**迷你编码智能体（Coding Agent）**——在终端用自然语言驱动，让 AI 自己**读代码、改代码、跑命令**。
> 内核与 Claude Code / Cursor Agent 同源（`LLM + 工具调用循环 + 安全确认`），但只有 ~280 行、完全透明，专门用来彻底搞懂「智能体到底是怎么工作的」。

**技术栈**：`Python 3.10+` · `OpenAI SDK（原生 function calling）` · `rich` · 兼容 DeepSeek / 通义千问 / 智谱 GLM / Kimi / OpenAI

---

## 📖 背景与目标

「Agent」常被讲得像魔法。我想亲手验证一句话：**智能体 = LLM + 一个循环 + 一堆工具**。

于是不依赖任何 Agent 框架，从零手写了这个编码助手——每一行都看得懂，把"**思考 → 调用工具 → 观察结果 → 再思考**"的闭环讲透，并补上真实工程里绕不开的**安全**与**鲁棒性**。

## 🎬 演示

```text
你 > 写一个 add.py 计算 2+3 并打印，然后运行它验证

🔧 write_file(path='add.py', content='print(2 + 3)')
⚠️  Agent 想执行： python add.py
允许吗？(y/N) y
🔧 run_command(command='python add.py')

助手 >
已创建 add.py 并运行，输出为 5，结果正确 ✅
```

一句自然语言 → Agent 自己**写文件 → 申请运行（你确认）→ 验证结果**。

## ✨ 核心特性

- 💬 自然语言多轮对话
- 📖 读文件（`read_file`） / 📁 列目录（`list_files`） / ✍️ 写改文件（`write_file`）
- ⚙️ 执行命令（`run_command`：跑代码、跑测试、用 git）
- 🛡️ 安全网：执行前确认、危险命令拦截、调用失败重试、循环上限防死循环
- 🔌 模型中立：基于 OpenAI 兼容接口，DeepSeek / Qwen / 智谱 / Kimi / OpenAI 通吃

## 🧠 工作原理

智能体 = **LLM + 一个循环 + 一堆工具**。每一轮的流程如下：

```mermaid
flowchart TD
    U[用户输入] --> L[LLM 思考]
    L -->|返回 tool_calls| T{安全检查}
    T -->|危险命令| X[🛑 直接拦截]
    T -->|需确认的命令| C{用户 y/N}
    T -->|只读类工具| E[执行工具]
    C -->|y| E
    C -->|N| D[返回 用户拒绝 ]
    E --> O[Observation 结果]
    X --> O
    D --> O
    O -->|结果喂回模型| L
    L -->|无 tool_calls| A[输出最终答案] --> Z[结束本轮]
```

这就是 **ReAct 范式**（Thought → Action → Observation），但用 OpenAI 原生 **function calling** 实现——模型直接返回结构化的 `tool_calls`，比「提示词 + 正则解析」更稳健。

## 🛠️ 工具一览

| 工具 | 作用 | 需确认 |
|---|---|---|
| `read_file(path)` | 读取文件内容 | 否 |
| `list_files(path)` | 列出目录 | 否 |
| `write_file(path, content)` | 写入/覆盖文件 | 否 |
| `run_command(command)` | 执行 shell 命令 | ✅ 是 |

> 新增工具只需「一个函数 + 一段 JSON Schema」，主循环零改动——这是工具系统的可扩展性所在。

## 🔒 安全设计（生产级关注点）

- **执行前确认（human-in-the-loop）**：`run_command` 执行前需用户 `y/N` 确认。
- **危险命令拦截**：`rm -rf`、`del /s`、`format`、`mkfs`、fork 炸弹等命中黑名单**直接拒绝**，连问都不问。
- **调用重试**：LLM 接口抖动时自动重试 3 次（指数退避）。
- **容错 + 防死循环**：工具出错返回错误信息而非崩溃；参数非法 JSON 也能恢复；单轮工具调用设上限（10 次）。

## ⚖️ 关键设计取舍

| 问题 | 我的选择 | 为什么 |
|---|---|---|
| 工具调用怎么解析？ | **原生 function calling** | 模型直接给结构化 `tool_calls`，避免正则解析的脆弱 |
| 怎么加新工具？ | 函数 + JSON Schema，**主循环不动** | 关注点分离、易扩展 |
| 命令执行的风险？ | **确认 + 黑名单拦截** | 在"自动化"和"安全"之间取平衡 |
| 接口/网络抖动？ | **3 次指数退避重试** | 生产环境稳定性 |
| Agent 失控空转？ | **单轮工具调用上限** | 防死循环、控成本 |

## 🚀 快速开始

需要 Python 3.10+。

```powershell
# 1. 创建虚拟环境并安装依赖
py -m venv .venv
.venv\Scripts\Activate.ps1            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt      # 国内可加 -i https://pypi.tuna.tsinghua.edu.cn/simple

# 2. 配置模型
copy .env.example .env               # 然后编辑 .env，填入你的 key
# 例如智谱：LLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4  LLM_MODEL=glm-4-flash

# 3. 运行
python agent.py
```

## 📁 项目结构

```
mini-claude-code/
├─ agent.py          # 主程序：Agent 循环 + 4 个工具 + 安全机制（~280 行）
├─ requirements.txt  # 依赖（openai / python-dotenv / rich）
├─ .env.example      # 模型配置模板（复制为 .env）
└─ sample.txt        # 测试用文件
```

## 💡 这个项目展示了什么

- **理解并从零实现 Agent 核心机制**：LLM + 工具循环 + 原生 Function Calling（ReAct）
- **工具系统设计**：统一接口、JSON Schema 声明、新增工具零侵入
- **生产级工程意识**：安全（确认/拦截）、鲁棒性（重试/容错/防死循环/超时）
- **模型中立的抽象**：一套代码，DeepSeek / Qwen / 智谱 / Kimi / OpenAI 都能跑

## 🗺️ 后续可扩展

- [ ] 多轮记忆压缩（长对话不超上下文窗口）
- [ ] 流式输出
- [ ] Eval 自动评估 + 可观测性（Langfuse）
- [ ] 子 agent / TODO 规划

---

学习项目，灵感来自 Anthropic Claude Code 与 Thorsten Ball《How to Build an Agent》。
