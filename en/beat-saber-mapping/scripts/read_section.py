"""Read small parts of bundled guidance without loading the entire reference tree."""
import argparse
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent / "references"


def select(query, root=ROOT):
    name, _, limits = query.partition(":")
    name = name.removesuffix(".md")
    path = root / (name + ".md")
    if (not re.fullmatch(r"[A-Za-z0-9_-]+", name) or not path.is_file()
            or path.resolve().parent != root.resolve() or path.is_symlink()):
        raise ValueError(f"Unknown document {name}. Choose a Markdown file in references.")
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if limits:
        matches = re.fullmatch(r"([0-9]+)(?:-([0-9]+))?", limits)
        if not matches:
            raise ValueError("Use e.g. checks:10-14")
        start = int(matches[1])
        end = int(matches[2] or start)
        if not 1 <= start <= end <= len(lines):
            raise ValueError(f"{name} has lines 1-{len(lines)}")
        return "\n".join([f"{name}:{start}-{end}", *lines[start-1:end]])

    # Fenced examples can contain lines that look like headings.
    headings, fence = [], None
    for i, line in enumerate(lines, 1):
        if fence:
            if re.fullmatch(r" {0,3}" + fence[0] + "{" + str(len(fence)) + r",}\s*", line):
                fence = None
            continue
        opening = re.match(r" {0,3}(\x60{3,}|~{3,})", line)
        if opening:
            fence = opening[1]
        elif re.match(r"^#{2,3}\s", line):
            headings.append((i, line.lstrip("# ")))
    result = [f"{name}.md (1-{len(lines)})"]
    for k, (start, title) in enumerate(headings):
        end = headings[k + 1][0] - 1 if k + 1 < len(headings) else len(lines)
        result.append(f"{start}-{end} {title}")
    return "\n".join(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sections", nargs="+", help="e.g. checks handoffs:5-9")
    try:
        print("\n".join(select(q) for q in parser.parse_args().sections))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
