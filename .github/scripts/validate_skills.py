"""Check the public catalog and its tracked local references, without network access."""

from pathlib import Path
import json
import re
import subprocess
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

from markdown_it import MarkdownIt
import yaml

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / "skills"
WEB = SKILLS / "minimal-web-stack"
MD = MarkdownIt()


def tracked():
    names = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    return {ROOT / name.decode() for name in names.split(b"\0") if name}


def links(text):
    for block in MD.parse(text):
        for token in block.children or []:
            if token.type in ("link_open", "image"):
                yield token.attrGet("href" if token.type == "link_open" else "src")


def frontmatter(text):
    parts = text.splitlines()
    if not parts or parts[0] != "---":
        raise ValueError("missing frontmatter")
    end = parts.index("---", 1)
    data = yaml.safe_load("\n".join(parts[1:end]))
    if not isinstance(data, dict):
        raise ValueError("expected a YAML mapping")
    name = data.get("name")
    if (
        not isinstance(name, str)
        or len(name) > 64
        or not re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", name)
    ):
        raise ValueError("invalid skill name")
    desc = data.get("description")
    if not isinstance(desc, str) or not desc.strip() or len(desc) > 1024:
        raise ValueError("invalid skill description")
    return data


def metadata(text):
    return frontmatter(text)["name"]


def skill_version(data):
    fields = data.get("metadata", {})
    value = fields.get("version") if isinstance(fields, dict) else None
    if not isinstance(value, str) or not re.fullmatch(
        r"(?:0|[1-9][0-9]*)(?:[.](?:0|[1-9][0-9]*)){2}", value
    ):
        raise ValueError("expected metadata.version in X.Y.Z format")
    return value


def check_catalog(files):
    dirs = {
        SKILLS / f.relative_to(SKILLS).parts[0]
        for f in files
        if f.is_relative_to(SKILLS) and f.parent != SKILLS
    }
    index = list(links((ROOT / "README.md").read_text()))
    for folder in sorted(dirs):
        name = folder.name
        if index.count(f"skills/{name}/") != 1:
            yield f"README.md: expected one entry for {name}"
        try:
            data = frontmatter((folder / "SKILL.md").read_text())
            skill_version(data)
            if data["name"] != name:
                yield f"{name}: directory and skill name differ"
            readme = (folder / "README.md").read_text().splitlines()
            for cmd in (
                "npx skills add zydo/skills --skill",
                "gh skill install zydo/skills",
            ):
                if f"{cmd} {name}" not in readme:
                    yield f"{name}: incorrect or missing {cmd} command"
        except (OSError, ValueError, yaml.YAMLError) as exc:
            yield f"{name}: {exc}"


def check_files(files):
    known = files | {parent for f in files for parent in f.parents}
    for f in sorted(files):
        rel = f.relative_to(ROOT)
        try:
            if f.suffix == ".md":
                for href in links(f.read_text()):
                    url = urlsplit(href)
                    if url.scheme or url.netloc or not url.path:
                        continue
                    dest = (f.parent / unquote(url.path)).resolve()
                    if dest not in known or not dest.is_relative_to(ROOT):
                        yield f"{rel}: missing local target or outside repository: {href}"
                    elif f.is_relative_to(SKILLS) and not dest.is_relative_to(
                        SKILLS / rel.parts[1]
                    ):
                        yield f"{rel}: target outside installed skill: {href}"
            elif f.suffix == ".json":
                json.loads(f.read_text())
            elif f.suffix in {".yaml", ".yml"}:
                list(yaml.safe_load_all(f.read_text()))
            elif f.suffix == ".svg":
                if ET.parse(f).getroot().tag.split("}")[-1] != "svg":
                    yield f"{rel}: expected SVG root"
        except (ValueError, OSError, yaml.YAMLError, ET.ParseError) as exc:
            yield f"{rel}: {exc}"


def check_pins():
    pins = json.loads((WEB / "references/versions.json").read_text())
    templates = WEB / "assets/templates"
    if (
        f"FROM node:{pins['node']}-slim AS base"
        not in (templates / "Dockerfile").read_text().splitlines()
    ):
        yield "Dockerfile: align Node image with versions.json"
    image = yaml.safe_load((templates / "docker-compose.yml").read_text())["services"][
        "db"
    ]["image"]
    if image != f"pgvector/pgvector:pg{pins['postgres']}":
        yield "Compose: align database image with versions.json"
    for f in [
        *(ROOT / ".github/workflows").glob("*.yml"),
        templates / ".github/workflows/ci.yml",
    ]:
        for action in re.findall(r"^\s*(?:- )?uses:\s*([^\s]+)", f.read_text(), re.M):
            if not action.startswith("./") and not re.fullmatch(
                r"[^@]+@[a-f0-9]{40}", action
            ):
                yield f"{f.name}: pin {action} to a full commit SHA"


if __name__ == "__main__":
    files = tracked()
    errors = [*check_catalog(files), *check_files(files), *check_pins()]
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Validated {len(files)} tracked files and the skill catalog")
