# backend/scripts/gen_api_doc.py 示例核心逻辑
import json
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

with open("../docs/API_AUTO.md", "w", encoding="utf-8") as f:
    f.write("\n".join(lines))