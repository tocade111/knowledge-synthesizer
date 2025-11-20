import os
from http import HTTPStatus
from pathlib import Path
from typing import Optional

import yaml
from dotenv import load_dotenv
import dashscope
from dashscope import Generation

# ==== 路径与配置加载 ====

BASE_DIR = Path(__file__).resolve().parent  # /root/knowledge-synthesizer/rl-knowledge-synthesizer
ENV_PATH = BASE_DIR / ".env"
CONFIG_PATH = BASE_DIR / "config" / "config.yaml"

# 显式指定 .env 路径，避免 python-dotenv 自己找出错
load_dotenv(dotenv_path=ENV_PATH)


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


CFG = load_config()


# ==== 统一 LLM 调用入口 ====

def call_llm(
    prompt: str,
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
) -> str:
    """
    统一的大模型调用入口。
    当前只实现 DashScope / Qwen。
    """

    # 1. 读取 API Key
    api_key = os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        raise RuntimeError(
            "DASHSCOPE_API_KEY 未设置。\n"
            "请确认：\n"
            f"1）项目根目录存在 .env 文件：{ENV_PATH}\n"
            "2）其中有一行：DASHSCOPE_API_KEY=你的真实key；\n"
            "3）当前命令是在项目根目录下执行（python -m v1.main_v1）。"
        )

    # 2. 设置给 dashscope
    dashscope.api_key = api_key

    # 3. 从 config 读取参数
    model = model or CFG["llm"]["model"]
    temperature = (
        temperature if temperature is not None else CFG["llm"].get("temperature", 0.3)
    )
    max_tokens = max_tokens or CFG["llm"].get("max_tokens", 2048)

    # 4. 调用 Qwen（最基础文本生成）
    response = Generation.call(
        model=model,
        prompt=prompt,
        temperature=temperature,
        max_tokens=max_tokens,
    )

    # 5. 错误处理
    if response.status_code != HTTPStatus.OK:
        raise RuntimeError(
            f"DashScope error: status={response.status_code}, "
            f"code={getattr(response, 'code', None)}, "
            f"message={getattr(response, 'message', None)}"
        )

    # 6. 提取文本内容
    output = getattr(response, "output", None)

    # 常见情况：output 是字符串
    if isinstance(output, str):
        return output

    # 有些版本是 dict，例如 {"text": "..."} 或 {"choices": [...]}
    if isinstance(output, dict):
        # 优先 text
        if "text" in output and isinstance(output["text"], str):
            return output["text"]

        # 有 choices 时，从 message.content 取
        choices = output.get("choices")
        if isinstance(choices, list) and choices:
            top = choices[0]
            message = top.get("message") or {}
            content = message.get("content")
            if isinstance(content, str):
                return content

    # 兜底
    return str(output if output is not None else response)
