#!/usr/bin/env python3
"""Install the ArchDSL MCP server and register it in Claude Desktop.

    python3 install.py            create .venv, install dependencies, update the configuration
    python3 install.py --dry-run  only show what would be configured
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1] / "src"
VENV = HERE / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def default_config():
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/Claude/claude_desktop_config.json"
    if os.name == "nt":
        return Path(os.environ["APPDATA"]) / "Claude/claude_desktop_config.json"
    return Path.home() / ".config/Claude/claude_desktop_config.json"


def read_config(path):
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    try:
        return json.loads(text) if text.strip() else {}
    except json.JSONDecodeError as exc:
        sys.exit(f"{path} is not valid JSON ({exc}). Fix it first; nothing was changed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="change nothing")
    parser.add_argument("--config", type=Path, default=default_config(), help="client configuration file")
    args = parser.parse_args()

    if sys.version_info < (3, 10):
        sys.exit(f"Python 3.10 or later is required, this is {sys.version.split()[0]}")
    if not (TOOLS / "archdsl.py").is_file():
        sys.exit(f"archdsl.py not found in {TOOLS}")

    entry = {"command": str(PYTHON), "args": [str(HERE / "server.py")], "env": {"ARCHDSL_HOME": str(TOOLS)}}
    config = read_config(args.config)
    config.setdefault("mcpServers", {})["archdsl"] = entry

    if args.dry_run:
        print(f"Would set in {args.config}:")
        print(json.dumps({"mcpServers": {"archdsl": entry}}, indent=2))
        return

    if not PYTHON.exists():
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
    subprocess.run([str(PYTHON), "-m", "pip", "install", "-q", "-r", str(HERE / "requirements.txt")], check=True)
    # Fail here rather than silently inside the client.
    subprocess.run([str(PYTHON), "-c", "import server"], check=True, cwd=HERE,
                   env={**os.environ, "ARCHDSL_HOME": str(TOOLS)})

    args.config.parent.mkdir(parents=True, exist_ok=True)
    if args.config.exists():
        backup = args.config.with_name(f"{args.config.name}.{time.strftime('%Y%m%d-%H%M%S')}.bak")
        shutil.copy2(args.config, backup)
        print(f"Previous configuration saved to {backup}")
    args.config.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    print(f"Server 'archdsl' registered in {args.config}")
    print("Quit Claude Desktop completely and reopen it.")


if __name__ == "__main__":
    main()
