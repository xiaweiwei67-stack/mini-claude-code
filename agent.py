"""
Mini Claude Code — Stage 4: 健壮性（从"能跑"到"靠谱"）

在 Stage 3（读/写/列/执行命令 + 执行前确认）基础上，加三层安全网：
    1. 危险命令拦截：rm -rf / del /s / format ... 直接拒绝
    2. LLM 调用自动重试：网络/接口抖动时重试 3 次
    3. 工具容错：工具出错返回错误信息而不是让程序崩溃
配合已有的"确认"和"循环上限(防死循环)"，这就是一个像样的迷你编码 Agent。
"""

import json
import os
import subprocess
import sys
import time

from dotenv import load_dotenv
from openai import OpenAI
from rich.console import Console
from rich.markdown import Markdown

load_dotenv()
console = Console()


# ============ 工具实现 ============
def read_file(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        return f"[读取失败] {e}"


def list_files(path: str = ".") -> str:
    try:
        names = sorted(os.listdir(path))
        if not names:
            return "（空目录）"
        return "\n".join(
            f"{'📁' if os.path.isdir(os.path.join(path, n)) else '📄'} {n}"
            for n in names
        )
    except Exception as e:
        return f"[列目录失败] {e}"


def write_file(path: str, content: str) -> str:
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return f"已写入 {path}（{len(content)} 字符）"
    except Exception as e:
        return f"[写入失败] {e}"


def run_command(command: str) -> str:
    try:
        result = subprocess.run(
            command, shell=True, capture_output=True,
            text=True, timeout=30, encoding="utf-8", errors="replace",
        )
        out = ((result.stdout or "") + (result.stderr or "")).strip() or "(无输出)"
        return f"[退出码 {result.returncode}]\n{out}"
    except subprocess.TimeoutExpired:
        return "[执行超时（超过 30 秒）]"
    except Exception as e:
        return f"[执行失败] {e}"


TOOLS = {
    "read_file": read_file,
    "list_files": list_files,
    "write_file": write_file,
    "run_command": run_command,
}

NEEDS_CONFIRM = {"run_command"}  # 需要"执行前确认"的危险工具

# 危险命令黑名单（基础版；真实系统还需沙箱隔离）
DANGEROUS_PATTERNS = [
    "rm -rf", "rm -r ", "rm -f", "rmdir /s", "rd /s", "del /s", "del /q",
    "format ", "format c", "mkfs", "dd if=", "shutdown", "reboot",
    "remove-item -recurse", "remove-item -r ", ":(){",
]


def is_dangerous(command: str) -> bool:
    low = command.lower()
    return any(p in low for p in DANGEROUS_PATTERNS)


TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "读取指定路径的文本文件内容。",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string", "description": "文件路径"}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "列出某个目录下的文件和子目录。",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string", "description": "目录路径，默认 '.'"}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "把内容写入文件（会覆盖原文件）。创建或修改文件时调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "文件路径"},
                    "content": {"type": "string", "description": "要写入的完整内容"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": "在 shell 里执行命令，用于运行程序、跑测试、用 git。例如 'python hello.py'。",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "要执行的命令（Windows 环境）"}
                },
                "required": ["command"],
            },
        },
    },
]


def _fmt_args(args: dict) -> str:
    parts = []
    for k, v in args.items():
        s = str(v)
        if len(s) > 60:
            s = s[:60].replace("\n", "↵") + f"...(共{len(str(v))}字)"
        parts.append(f"{k}={s!r}")
    return ", ".join(parts)


def execute_tool(name: str, args: dict) -> str:
    """执行工具：① 未知工具拦下 ② 危险命令拦下 ③ 危险工具先确认 ④ 出错不崩。"""
    if name not in TOOLS:
        return f"[未知工具 {name}]"

    if name in NEEDS_CONFIRM:
        cmd = args.get("command", "")
        if is_dangerous(cmd):  # ① 危险命令：直接拦截，连问都不问
            console.print(f"[red]🛑 已拦截危险命令：{cmd}[/red]")
            return "[已拦截：检测到危险命令，出于安全拒绝执行]"
        console.print(f"[yellow]⚠️  Agent 想执行：[/yellow] [bold]{cmd}[/bold]")
        ok = console.input("[yellow]允许吗？(y/N) [/yellow]").strip().lower()
        if ok != "y":
            return "[用户拒绝执行该命令]"

    try:  # ④ 工具内部出错也不让主程序崩
        return TOOLS[name](**args)
    except Exception as e:
        return f"[工具执行出错] {e}"


def call_llm(client: OpenAI, model: str, messages: list):
    """调用 LLM，失败自动重试 3 次（抗网络/接口抖动）。"""
    last_err = None
    for attempt in range(3):
        try:
            return client.chat.completions.create(
                model=model, messages=messages, tools=TOOLS_SCHEMA,
            )
        except Exception as e:
            last_err = e
            wait = 1.5 * (attempt + 1)
            console.print(f"[dim]⚠️ LLM 调用失败（第 {attempt + 1}/3 次），{wait:.0f}s 后重试…[/dim]")
            time.sleep(wait)
    raise last_err


def build_client() -> OpenAI:
    api_key = os.getenv("LLM_API_KEY")
    base_url = os.getenv("LLM_BASE_URL")
    if not api_key or api_key.startswith("sk-在这里"):
        console.print("[red]没读到有效的 LLM_API_KEY，请先把 .env.example 复制成 .env 并填好 key。[/red]")
        sys.exit(1)
    return OpenAI(api_key=api_key, base_url=base_url)


def main() -> None:
    client = build_client()
    model = os.getenv("LLM_MODEL", "deepseek-chat")

    messages = [
        {
            "role": "system",
            "content": (
                "你是一个运行在 Windows 终端里的编程助手，可以读目录、读写文件、执行命令。"
                "需要时主动调用工具，写完代码可以用 run_command 运行验证。"
                "不要尝试执行删除/格式化等破坏性命令。"
            ),
        }
    ]

    console.print(
        f"[bold green]Mini Claude Code[/bold green] · Stage 4（健壮版）  "
        f"model: [yellow]{model}[/yellow]   输入 [cyan]exit[/cyan] 退出\n"
    )

    while True:
        try:
            user_input = console.input("[bold cyan]你 > [/bold cyan]").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n再见！")
            break
        if user_input.lower() in {"exit", "quit", ":q"}:
            console.print("再见！")
            break
        if not user_input:
            continue

        messages.append({"role": "user", "content": user_input})

        # ===== Agent 循环（range(10) = 防死循环上限）=====
        for _ in range(10):
            try:
                response = call_llm(client, model, messages)
            except Exception as e:
                console.print(f"[red]LLM 多次重试仍失败：{e}[/red]\n")
                break

            msg = response.choices[0].message

            if msg.tool_calls:
                messages.append(msg)
                for call in msg.tool_calls:
                    name = call.function.name
                    try:  # ② 参数解析容错
                        args = json.loads(call.function.arguments or "{}")
                    except json.JSONDecodeError:
                        messages.append({
                            "role": "tool", "tool_call_id": call.id,
                            "content": "[参数不是合法 JSON，请重新生成]",
                        })
                        continue
                    console.print(f"[dim]🔧 {name}({_fmt_args(args)})[/dim]")
                    result = execute_tool(name, args)
                    messages.append({
                        "role": "tool", "tool_call_id": call.id, "content": str(result),
                    })
                continue

            reply = msg.content or ""
            messages.append({"role": "assistant", "content": reply})
            console.print("[bold magenta]助手 >[/bold magenta]")
            console.print(Markdown(reply))
            console.print()
            break
        else:
            console.print("[red]（达到工具调用上限，先停下）[/red]\n")


if __name__ == "__main__":
    main()
