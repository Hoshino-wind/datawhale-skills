#!/usr/bin/env python3
"""校验 L01，生成独立 Skill、ZIP 及单智能体知识库。仅依赖 Python 3.8+ 标准库。"""
import argparse
import csv
import re
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "datawhale-learning-navigation"
SOURCE = ROOT / NAME
DIST = ROOT / "dist"
REF_PATH = re.compile(r"references/([\w./-]+\.md)\b")
LOCAL = re.compile(r"<!-- local-only -->.*?<!-- /local-only -->\n*", re.S)
PLANNER = "scripts/plan.py"
ROADMAP = "scripts/roadmap.py"
FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}


def read_text(path):
    text = path.read_text(encoding="utf-8")
    if text.startswith("\ufeff") or not text.strip():
        raise ValueError(f"{path.relative_to(ROOT)} 为空或含 BOM")
    return text


def parse_skill(text):
    """读取本项目使用的一行字段和一层 metadata。"""
    header, sep, body = text.partition("\n---\n")
    if not header.startswith("---\n") or not sep or not body.strip():
        raise ValueError("SKILL.md 缺少完整的 frontmatter 或正文")
    fields, metadata = {}, {}
    in_metadata = False
    for line in header.splitlines()[1:]:
        if not line.strip():
            continue
        key, colon, value = line.strip().partition(":")
        value = value.strip()
        nested = line.startswith("  ")
        if not colon or not key or (nested and not in_metadata):
            raise ValueError(f"frontmatter 行格式错误：{line}")
        target = metadata if nested else fields
        if key in target:
            raise ValueError(f"frontmatter 重复字段：{key}")
        if not nested:
            in_metadata = key == "metadata"
            if key not in FIELDS or (in_metadata and value):
                raise ValueError(f"不支持的字段或结构：{line}")
        target[key] = value.strip('"')

    if fields.get("name") != NAME or len(NAME) > 64 or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", NAME):
        raise ValueError("name 应为合法的 Skill 目录名且与目录一致")
    if not 1 <= len(fields.get("description", "")) <= 1024:
        raise ValueError("description 应为 1–1024 个字符")
    if metadata.get("code") != "L01" or not metadata.get("version"):
        raise ValueError("metadata 需要 code 为 L01 和非空 version")
    if len(body.splitlines()) > 500 or any(p in body for p in ("C:\\", "/Users/", "/home/", "~/")):
        raise ValueError("SKILL.md 正文超过 500 行或包含本机路径")
    return body.lstrip(), metadata["version"]


def check_questions():
    rows = csv.DictReader(read_text(ROOT / "evals/questions.csv").splitlines(), strict=True)
    seen = set()
    positive = 0
    if rows.fieldnames != ["id", "skill", "question", "should_trigger", "expect", "gh_needed", "source"]:
        raise ValueError("题库表头不完整")
    for row in rows:
        if None in row or not all(row.values()) or row["id"] in seen:
            raise ValueError(f"题库第 {rows.line_num} 行列数、空值或 ID 有误")
        target = {"L01": NAME, "none": "none"}.get(row["skill"])
        if row["should_trigger"] != target:
            raise ValueError(f"题库第 {rows.line_num} 行触发目标有误")
        seen.add(row["id"])
        positive += row["skill"] == "L01"
    if not 0 < positive < len(seen):
        raise ValueError("题库需要同时包含学习导航和不触发的用例")
    return positive, len(seen) - positive


def check_capabilities(cards):
    known = set()
    for line in cards["capability-map.md"].splitlines():
        if not re.match(r"^\|\s*C\d", line):
            continue
        fields = [c.strip() for c in line.strip("|").split("|")]
        if (len(fields) != 5 or not all(fields) or fields[0] in known
                or not re.fullmatch(r"C\d{2}", fields[0])):
            raise ValueError(f"能力编号或自检表格有误：{fields[0]}")
        known.add(fields[0])
    if not known:
        raise ValueError("能力地图没有可用的能力")
    for name, text in cards.items():
        unknown = set(re.findall(r"(?<![a-zA-Z0-9])C\d{2}(?!\d)", text)) - known
        if unknown:
            raise ValueError(f"{name} 包含未定义的能力：{sorted(unknown)}")


def load_source():
    skill = read_text(SOURCE / "SKILL.md")
    body, version = parse_skill(skill)
    # 只分发入口直接列出的知识卡，避免打入本地草稿或个人学习记录。
    names = sorted(set(REF_PATH.findall(body)))
    if not names or any("/" in n for n in names):
        raise ValueError("知识卡必须直接位于 references/ 下")
    cards = {n: read_text(SOURCE / "references" / n) for n in names}
    for name, text in cards.items():
        missing = set(REF_PATH.findall(text)) - cards.keys()
        if missing:
            raise ValueError(f"{name} 引用了未列出的知识卡：{sorted(missing)}")
    check_capabilities(cards)
    if len(LOCAL.findall(body)) != 1 or PLANNER in LOCAL.sub("", body) or PLANNER not in body:
        raise ValueError("离线脚本的说明必须放在 local-only 区块内")
    scripts = (PLANNER, ROADMAP, "scripts/audit.py", "scripts/learning.py", "scripts/navigation.py", "scripts/guide.py",
               "scripts/timebox.py", "scripts/adjustment.py", "scripts/portfolio.py", "scripts/recovery.py")
    planner = {key: read_text(SOURCE / key) for key in scripts}
    for key, source in planner.items():
        compile(source, key, "exec")
    return skill, body, cards, planner, version


def build(out, skill, body, cards, planner):
    files = {"SKILL.md": skill, **planner}
    files.update({f"references/{name}": text for name, text in cards.items()})
    with zipfile.ZipFile(out / f"{NAME}.zip", "w") as archive:
        for path, text in files.items():
            dest = out / "skills" / NAME / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            data = text.encode("utf-8")
            dest.write_bytes(data)
            # 固定归档元数据，同一份源码重复构建不受文件时间影响。
            entry = zipfile.ZipInfo(f"{NAME}/{path}")
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)

    agent = out / "single-agent"
    knowledge = agent / "knowledge"
    knowledge.mkdir(parents=True)
    filenames = "|".join(re.escape(name) for name in cards)
    reference = re.compile(rf"(?<![\w./-])(?:references/)?({filenames})(?![\w.-])")

    def convert(text):
        # 只改本地卡片名，保留教程 README 以及用户计划的文件名。
        return reference.sub(r"L01-\1", text).replace("SKILL.md", "学习导航系统提示词")

    (agent / "prompt.md").write_text(convert(LOCAL.sub("", body)), encoding="utf-8")
    for name, text in cards.items():
        (knowledge / f"L01-{name}").write_text(convert(text), encoding="utf-8")
    (agent / "README.md").write_text(
        "# Datawhale 学习导航（L01）\n\n"
        "把 `prompt.md` 的正文设为系统提示词，按原文件名上传 `knowledge/` 下的全部知识卡。\n"
        "平台无法联网时按 `L01-fallback.md` 处理。无法保存计划时，输出可复制的完整 Markdown。\n",
        encoding="utf-8",
    )


def publish(skill, body, cards, planner):
    # 在同一文件系统内完成构建后再替换。若替换失败，保留上一版。
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        staged = Path(tmp) / "dist"
        staged.mkdir()
        build(staged, skill, body, cards, planner)
        previous = Path(tmp) / "previous"
        if DIST.exists():
            DIST.rename(previous)
        try:
            staged.rename(DIST)
        except OSError:
            if previous.exists():
                previous.rename(DIST)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="仅检查源文件与题库，不写文件")
    args = parser.parse_args()
    try:
        skill, body, cards, planner, version = load_source()
        positive, negative = check_questions()
        print(f"L01 {version} 校验通过，{len(cards)} 张知识卡，{positive} 道正例、{negative} 道负例。")
        if not args.check:
            publish(skill, body, cards, planner)
            print(f"已生成 dist/skills/{NAME}/、dist/{NAME}.zip、dist/single-agent/")
    except (OSError, ValueError, SyntaxError, KeyError, csv.Error) as exc:
        parser.exit(1, f"检查或构建失败：{exc}\n")


if __name__ == "__main__":
    main()
