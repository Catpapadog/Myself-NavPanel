from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.main import app

spec = app.openapi()
lines = [f"# {spec['info']['title']} 接口清单\n"]

for path, methods in spec["paths"].items():
    for method, detail in methods.items():
        summary = detail.get("summary", "")
        lines.append(f"### `{method.upper()} {path}` - {summary}")
        if "requestBody" in detail:
            lines.append("- **请求体**：见 Schema 定义")
        lines.append("")

output_path = REPO_ROOT / "docs" / "API_AUTO.md"
output_path.parent.mkdir(parents=True, exist_ok=True)
output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")