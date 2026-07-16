from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export per-agent Markdown task cards from work_packages.json.")
    parser.add_argument("--input", type=Path, default=Path("work_packages.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/agent_tasks"))
    return parser.parse_args()


def load_work_packages(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or data.get("format") != "agent_work_packages_v1":
        raise ValueError(f"{path} must be an agent_work_packages_v1 manifest.")
    packages = data.get("packages")
    if not isinstance(packages, list):
        raise ValueError(f"{path} must contain a packages list.")
    return data


def slug(value: str) -> str:
    normalized = re.sub(r"[^a-zA-Z0-9]+", "_", value.strip().lower()).strip("_")
    return normalized or "agent"


def bullet_list(items: list[str]) -> str:
    return "\n".join(f"- `{item}`" for item in items)


def text_list(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items)


def render_task_card(package: dict[str, Any], global_safety: list[str]) -> str:
    package_id = str(package["id"])
    name = str(package["name"])
    return "\n".join(
        [
            f"# {package_id}: {name}",
            "",
            f"Status: `{package['status']}`",
            "",
            "## Scope",
            "",
            str(package["scope"]),
            "",
            "## Owned Paths",
            "",
            bullet_list(list(package["owned_paths"])),
            "",
            "## Not Responsible For",
            "",
            text_list(list(package["not_responsible_for"])),
            "",
            "## Open Source Stack",
            "",
            text_list(list(package["open_source_stack"])),
            "",
            "## Deliverables",
            "",
            text_list(list(package["deliverables"])),
            "",
            "## Acceptance Commands",
            "",
            bullet_list(list(package["acceptance_commands"])),
            "",
            "## Package Safety Boundary",
            "",
            text_list(list(package["safety_boundary"])),
            "",
            "## Global Safety Boundary",
            "",
            text_list(global_safety),
            "",
            "## Handoff Rules",
            "",
            "- Work only inside owned paths unless the main agent explicitly expands scope.",
            "- Keep outputs verifiable with the acceptance commands above.",
            "- Do not add memory reads, hooks, injection, anti-cheat bypass, or network match automation.",
            "- Prefer existing open-source stack boundaries over inventing new frameworks.",
            "",
        ]
    )


def export_task_cards(input_path: Path, out_dir: Path) -> dict[str, Any]:
    data = load_work_packages(input_path)
    global_safety = [str(item) for item in data.get("safety_boundary", []) if isinstance(item, str)]
    exported: list[dict[str, str]] = []
    out_dir.mkdir(parents=True, exist_ok=True)
    for package in data["packages"]:
        if not isinstance(package, dict):
            continue
        package_id = str(package.get("id", "agent"))
        name = str(package.get("name", "task"))
        filename = f"{package_id}_{slug(name)}.md"
        path = out_dir / filename
        path.write_text(render_task_card(package, global_safety), encoding="utf-8")
        exported.append({"id": package_id, "name": name, "path": path.as_posix()})
    manifest = {
        "format": "agent_task_cards_v1",
        "source": input_path.as_posix(),
        "output_dir": out_dir.as_posix(),
        "card_count": len(exported),
        "cards": exported,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    args = parse_args()
    manifest = export_task_cards(args.input, args.out)
    print(f"wrote {args.out / 'manifest.json'}")
    print(f"cards={manifest['card_count']}")


if __name__ == "__main__":
    main()
