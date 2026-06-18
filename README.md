# Mini Claude Code

一个从零手写的**迷你编码智能体（Coding Agent）**。在终端里用自然语言驱动，它能自己**读代码、改代码、跑命令**——内核与 Claude Code / Cursor Agent 同源（`LLM + 工具调用循环 + 安全确认`），只是更精简、更透明，专门用来彻底搞懂「智能体到底是怎么工作的」。

> 典型用法：
> 「写一个 `add.py` 计算 2+3 并打印，然后运行它验证结果」
> → Agent 自动：✍️ 写文件 → ⚙️（你确认后）运行 → 📋 报告结果「5，正确」

## ✨ 特性

- 💬 自然语言多轮对话
- 📖 读文件（`read_file`）
- 📁 列目录（`list_files`）
- ✍️ 写 / 改文件（`write_file`）
- ⚙️ 执行命令（`run_command`：可运行代码、跑测试、用 git）
- 🛡️ 安全网：执行前确认、危险命令拦截、调用失败重试、循环上限防死循环
- 🔌 模型中立：基于 OpenAI 兼容接口，DeepSeek / Qwen / Kimi / OpenAI 通吃

## 🧠 核心原理

智能体 = **LLM + 一个循环 + 一堆工具**。每一轮：

```
用户输入 → 模型思考
         ├─ 要调工具：执行工具(Action) → 把结果(Observation)喂回模型 → 继续思考
         └─ 给最终答案：输出，结束本轮
```

这正是 **ReAct 范式**（Thought → Action → Observation），但用 OpenAI 原生 **function calling** 实现，比「提示词 + 正则解析」更稳健。

## 🚀 快速开始

需要 Python 3.10+。

```powershell
# 1. 创建虚拟环境并安装依赖
py -m venv .venv
.venv\Scripts\Activate.ps1            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt      # 国内可加 -i https://pypi.tuna.tsinghua.edu.cn/simple

# 2. 配置模型
copy .env.example .env               # 然后编辑 .env，填入你的 key
# 默认 DeepSeek：LLM_BASE_URL=https://api.deepseek.com  LLM_MODEL=deepseek-chat

# 3. 运行
python agent.py
```

## 🛠️ 工具一览

| 工具 | 作用 | 需确认 |
|---|---|---|
| `read_file(path)` | 读取文件内容 | 否 |
| `list_files(path)` | 列出目录 | 否 |
| `write_file(path, content)` | 写入/覆盖文件 | 否 |
| `run_command(command)` | 执行 shell 命令 | ✅ 是 |

## 🔒 安全设计（生产级关注点）

- **执行前确认（human-in-the-loop）**：`run_command` 执行前需用户 `y/N` 确认。
- **危险命令拦截**：`rm -rf`、`del /s`、`format` 等命中黑名单直接拒绝。
- **调用重试**：LLM 接口抖动时自动重试 3 次（指数退避）。
- **容错 + 防死循环**：工具出错返回错误信息而非崩溃；单轮工具调用设上限。

## ⚖️ 关键设计取舍

- **原生 function calling vs ReAct 提示词解析** → 选前者：模型直接返回结构化 `tool_calls`，避免正则解析的脆弱性。
- **通用工具循环** → 新增工具只需「函数 + JSON Schema」，主循环零改动。
- **虚拟环境隔离** → 每个项目独立依赖，避免版本冲突。

## 📁 项目结构

```
mini-claude-code/
├─ agent.py          # 主程序：Agent 循环 + 工具 + 安全机制
├─ requirements.txt  # 依赖
├─ .env.example      # 模型配置模板（复制为 .env）
└─ sample.txt        # 测试用文件
```

## 🗺️ 后续可扩展

- [ ] 多轮记忆压缩（长对话不超上下文窗口）
- [ ] 流式输出
- [ ] Eval 自动评估 + 可观测性（Langfuse）
- [ ] 子 agent / todo 规划

---

学习项目，灵感来自 Anthropic Claude Code 与 Thorsten Ball《How to Build an Agent》。
