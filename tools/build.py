#!/usr/bin/env python3
"""
鲸宝 Skill 构建脚本：校验 → 同步公共文件 → 生成各平台安装包。

用法（在 datawhale-skills 目录下）：
    python tools/build.py            # 校验 + 同步 + 生成 dist/
    python tools/build.py --check    # 只校验，不写任何文件

只用 Python 标准库，Windows / macOS / Linux 都能运行（需要 Python 3.8+）。

生成的 dist/ 目录：
    dist/skills/<skill-name>/        标准 Agent Skills 文件夹：拷到支持 Skill 的客户端的 skills 目录即可
    dist/<skill-name>.zip            同上的压缩包：用于客户端的「导入 Skill」按钮或上传到技能市场
    dist/single-agent/               不支持 Skill 的平台（智能体 / Bot / GPTs 一类）：
        prompt.md                      粘贴到系统提示词（人设与回复逻辑）
        knowledge/*.md                 上传到知识库
"""
import re
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ["datawhale-learning-navigation", "datawhale-community-events", "datawhale-contribution"]
SHARED = ROOT / "shared"
DIST = ROOT / "dist"

SECTION_LABEL = {
    "datawhale-learning-navigation": "学习导航（L01）",
    "datawhale-community-events": "社区活动（L02）",
    "datawhale-contribution": "社区贡献（L03）",
}

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MAX_NAME, MAX_DESC, MAX_BODY_LINES = 64, 1024, 500


def parse_frontmatter(text):
    """极简 frontmatter 解析：只处理本项目用到的写法（顶层 key: value 和一层 metadata）。"""
    if not text.startswith("---\n"):
        raise ValueError("SKILL.md 必须以 --- 开头")
    end = text.index("\n---", 4)
    fm, body = text[4:end], text[end + 4:].lstrip("\n")
    data, current = {}, None
    for line in fm.splitlines():
        if not line.strip():
            continue
        if line.startswith("  ") and current:
            k, v = line.strip().split(":", 1)
            data[current][k.strip()] = v.strip().strip('"')
        else:
            k, v = line.split(":", 1)
            k, v = k.strip(), v.strip()
            if v == "":
                data[k], current = {}, k
            else:
                data[k], current = v.strip('"'), None
    return data, body


def check_skill(name):
    errors, warnings = [], []
    d = ROOT / name
    f = d / "SKILL.md"
    if not f.exists():
        return [f"{name}: 缺少 SKILL.md"], warnings
    raw = f.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append(f"{name}: SKILL.md 带 BOM，部分客户端会解析失败，请存为无 BOM 的 UTF-8")
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    try:
        fm, body = parse_frontmatter(text)
    except ValueError as e:
        return [f"{name}: {e}"], warnings

    n = fm.get("name", "")
    if n != name:
        errors.append(f"{name}: name「{n}」必须和文件夹名一致")
    if not NAME_RE.match(n) or len(n) > MAX_NAME:
        errors.append(f"{name}: name 只能用小写字母、数字和连字符，最多 {MAX_NAME} 个字符")
    desc = fm.get("description", "")
    if not desc:
        errors.append(f"{name}: 缺少 description")
    elif len(desc) > MAX_DESC:
        errors.append(f"{name}: description {len(desc)} 字符，超过 {MAX_DESC}")
    if "\n" in desc:
        errors.append(f"{name}: description 请写成一行")
    extra = set(fm) - {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
    if extra:
        warnings.append(f"{name}: frontmatter 有非标准字段 {sorted(extra)}，部分客户端可能报错")

    lines = body.count("\n") + 1
    if lines > MAX_BODY_LINES:
        warnings.append(f"{name}: 正文 {lines} 行，建议不超过 {MAX_BODY_LINES} 行，把细节移到 references/")

    for ref in sorted(set(re.findall(r"references/([\w.-]+\.md)", body))):
        if not (d / "references" / ref).exists() and not (SHARED / ref).exists():
            errors.append(f"{name}: 正文引用了 references/{ref}，但文件不存在")
    for p in d.rglob("*"):
        if p.is_file() and p.suffix == ".md" and p.read_bytes().startswith(b"\xef\xbb\xbf"):
            errors.append(f"{name}: {p.relative_to(ROOT)} 带 BOM")
        if p.is_dir() and p.parent != d and p.parent.name == "references":
            warnings.append(f"{name}: {p.relative_to(ROOT)} 是多层目录，规范建议引用只深一层")
    for abs_hint in ("C:\\", "/Users/", "/home/", "~/"):
        if abs_hint in body:
            warnings.append(f"{name}: 正文出现本机路径「{abs_hint}」，换到别的电脑会失效")
    return errors, warnings


def sync_shared():
    for name in SKILLS:
        dest = ROOT / name / "references"
        dest.mkdir(parents=True, exist_ok=True)
        for f in SHARED.glob("*.md"):
            shutil.copy2(f, dest / f.name)


def build_dist():
    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "skills").mkdir(parents=True)
    for name in SKILLS:
        src, dst = ROOT / name, DIST / "skills" / name
        shutil.copytree(src, dst)
        with zipfile.ZipFile(DIST / f"{name}.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(dst.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(DIST / "skills"))
    build_single_agent()


def build_single_agent():
    """给不支持 Skill 的平台：一份系统提示词 + 一组知识库文件。"""
    out = DIST / "single-agent"
    kdir = out / "knowledge"
    kdir.mkdir(parents=True)
    parts = [
        "# Datawhale 鲸宝助手",
        "",
        "你是 Datawhale 社区的鲸宝助手，帮助学习者和贡献者。你有三项能力，先判断用户意图，只按对应的一节回答：",
        "",
        "| 用户想要 | 用哪一节 |",
        "| --- | --- |",
    ]
    sections = []
    for name in SKILLS:
        fm, body = parse_frontmatter((ROOT / name / "SKILL.md").read_text(encoding="utf-8"))
        code = fm.get("metadata", {}).get("code", name)
        title = body.splitlines()[0].lstrip("# ").strip()
        parts.append(f"| {fm['description'].split('。')[0]} | {title} |")
        for other, label in SECTION_LABEL.items():
            body = body.replace(f"交给 `{other}`", f"按「{label}」一节回答").replace(f"交给 {other}", f"按「{label}」一节回答").replace(f"`{other}`", f"「{label}」一节")
        body = re.sub(r"references/([\w.-]+\.md)", lambda m: f"知识库文件 {kdir_name(name, m.group(1))}", body)
        body = re.sub(r"^#", "##", body, flags=re.M)
        sections.append(body.strip())
        for f in sorted((ROOT / name / "references").glob("*.md")):
            target = kdir / kdir_name(name, f.name)
            if not target.exists():
                shutil.copy2(f, target)
    parts += [
        "",
        "意图不清时问一句：「你是想学习、想参加活动，还是想为社区做贡献？」跨意图时先答主意图，末尾一句引导到另一节。",
        "",
        "知识库里的文件名就是下文提到的文件。",
        "",
    ]
    (out / "prompt.md").write_text("\n".join(parts) + "\n\n" + "\n\n---\n\n".join(sections) + "\n", encoding="utf-8")
    (out / "README.md").write_text(
        "# 单智能体版本\n\n"
        "给不支持 Agent Skills 的平台使用（各类智能体 / Bot 搭建平台）。\n\n"
        "1. 把 `prompt.md` 的全部内容粘贴到「系统提示词 / 人设与回复逻辑」。\n"
        "2. 把 `knowledge/` 里的所有文件上传到知识库。\n"
        "3. 平台不能运行命令时，助手会自动按「只有知识卡」模式回答（见 shared-fallback.md）。\n"
        "4. 提示词有长度上限的平台：只保留需要的那一节，或把三个 Skill 分别建成三个智能体。\n",
        encoding="utf-8",
    )


def kdir_name(skill, filename):
    """公共文件只放一份；各 Skill 自己的文件加前缀避免重名。"""
    if (SHARED / filename).exists():
        return f"shared-{filename}"
    prefix = {"datawhale-learning-navigation": "L01", "datawhale-community-events": "L02",
              "datawhale-contribution": "L03"}[skill]
    return f"{prefix}-{filename}"


def main():
    check_only = "--check" in sys.argv
    if not check_only:
        sync_shared()
    all_err, all_warn = [], []
    for name in SKILLS:
        e, w = check_skill(name)
        all_err += e
        all_warn += w
    for w in all_warn:
        print("警告：", w)
    for e in all_err:
        print("错误：", e)
    if all_err:
        print(f"\n校验失败：{len(all_err)} 个错误，未生成安装包。")
        sys.exit(1)
    print(f"校验通过：{len(SKILLS)} 个 Skill，{len(all_warn)} 个警告。")
    if not check_only:
        build_dist()
        print(f"已生成：{DIST.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
