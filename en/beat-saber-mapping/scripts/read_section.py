"""Read small parts of bundled guidance without loading the entire reference tree."""
import argparse
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent / "references"
SHORT = 4000  # Output below this is rarely cut, so it carries no notice.
LIMIT = 27000  # UTF-8 bytes. Common agent shells replace longer output with a preview.


def slug(title):
    """The anchor GitHub gives a heading."""
    title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title).strip().lower()
    return re.sub(r"[^\w\- ]", "", title).replace(" ", "-")


def outline(lines):
    """(line, level, title) of each heading. Fenced examples can contain lines that look like headings."""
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
            headings.append((i, len(line) - len(line.lstrip("#")), line.lstrip("# ")))
    return headings


def locate(query, root=ROOT):
    """Name, lines and range of e.g. checks, checks:10-14 or references/checks.md#a-heading."""
    name, mark, wanted = re.fullmatch(r"([^:#]*)([:#]?)(.*)", query.strip(), re.S).groups()
    name = name.removeprefix("references/").removesuffix(".md")
    path = root / (name + ".md")
    if (not re.fullmatch(r"[A-Za-z0-9_-]+", name) or not path.is_file()
            or path.resolve().parent != root.resolve() or path.is_symlink()):
        raise ValueError(f"Unknown document {name}. Choose a Markdown file in references.")
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if mark == "#":
        headings = outline(lines)
        for k, (start, level, title) in enumerate(headings):
            if slug(title) == slug(wanted):
                end = next((n for n, deep, _ in headings[k+1:] if deep <= level), len(lines) + 1) - 1
                return name, lines, start, end
        raise ValueError(f"{name} has no heading {wanted}. List its headings with: read_section.py {name}")
    if mark == ":":
        matches = re.fullmatch(r"([0-9]+)(?:-([0-9]+))?", wanted)
        if not matches:
            raise ValueError("Use e.g. checks:10-14")
        start = int(matches[1])
        end = int(matches[2] or start)
        if not 1 <= start <= end <= len(lines):
            raise ValueError(f"{name} has lines 1-{len(lines)}")
        return name, lines, start, end
    return name, lines, None, None


def select(query, root=ROOT):
    name, lines, start, end = locate(query, root)
    if start:
        return "\n".join([f"{name}:{start}-{end}", *lines[start-1:end]])
    headings = outline(lines)
    result = [f"{name}.md (1-{len(lines)})"]
    for k, (start, _, title) in enumerate(headings):
        end = headings[k + 1][0] - 1 if k + 1 < len(headings) else len(lines)
        result.append(f"{start}-{end} {title}")
    return "\n".join(result)


def collect(queries, root=ROOT, limit=LIMIT):
    """Whole sections up to the limit, then the exact command for the rest. Nothing is dropped silently."""
    shown, rest, seen, used = [], [], [], 0
    for query in queries:
        name, lines, start, end = locate(query, root)
        if start:
            if any(name == n and a <= start and end <= b for n, a, b in seen):
                continue
            seen.append((name, start, end))
        text = select(query, root)
        size = len(text.encode("utf-8")) + 1
        if not rest and used + size <= limit:
            shown.append(text)
            used += size
        elif not shown and not rest and start:
            # One section alone is too long. Stop between lines.
            stop, used = start, limit
            total = len(lines[start-1].encode("utf-8"))
            while stop < end and total + len(lines[stop].encode("utf-8")) + 1 <= limit - 200:
                total += len(lines[stop].encode("utf-8")) + 1
                stop += 1
            shown.append(select(f"{name}:{start}-{stop}", root))
            if stop < end:
                rest.append(f"{name}:{stop+1}-{end}")
        else:
            rest.append(f"{name}:{start}-{end}" if start else name)
    if rest:
        shown.append(f'NOT SHOWN YET. Run next: python -B "{Path(__file__).resolve()}" ' + " ".join(rest))
    return "\n".join(shown)


def budget(text):
    """Output tokens to allow, rounded up. Korean needs almost half a token per byte."""
    return -(-len(text.encode("utf-8")) // 200) * 100


def notice(text):
    """An agent's own output cap cuts out the middle, so the first and the last line say how to notice."""
    if len(text.encode("utf-8")) <= SHORT:
        return text
    *body, last = text.split("\n")
    gap = ('If this output has a gap such as "tokens truncated", the missing part is unread. '
           "Read that section again with a larger limit.")
    tail = [gap, last] if last.startswith("NOT SHOWN YET") else [last, "END. " + gap]
    return "\n".join([f"Allow at least {budget(text) + 200} output tokens for this command.", *body, *tail])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sections", nargs="+",
                        help="Any number of e.g. checks (headings), handoffs:5-9 or references/checks.md#a-heading")
    try:
        print(notice(collect(parser.parse_args().sections)))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{parser.prog}: error: {exc}\n")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
