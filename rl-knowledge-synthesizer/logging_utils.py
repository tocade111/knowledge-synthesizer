import logging
import os
from pathlib import Path
import yaml

# 项目根目录 = 当前文件所在目录
PROJECT_ROOT = Path(__file__).resolve().parent
CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


CFG = load_config()


def setup_logging() -> None:
    """
    根据 config/config.yaml 里的 logging 配置初始化日志系统。
    - 支持写文件 + 控制台输出
    - 支持设置日志级别
    """
    log_cfg = CFG.get("logging", {})

    level_str = log_cfg.get("level", "INFO").upper()
    level = getattr(logging, level_str, logging.INFO)

    to_file = log_cfg.get("to_file", True)
    to_console = log_cfg.get("to_console", True)
    filename = log_cfg.get("filename", "data/logs/app.log")

    handlers = []

    if to_file:
        log_path = PROJECT_ROOT / filename
        log_dir = log_path.parent
        os.makedirs(log_dir, exist_ok=True)
        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        handlers.append(file_handler)

    if to_console:
        console_handler = logging.StreamHandler()
        handlers.append(console_handler)

    # 如果已经配置过 logging，就不重复配置
    if logging.getLogger().handlers:
        return

    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        handlers=handlers or None,
    )
