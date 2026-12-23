"""Build or check explicitly choreographed v3 Tech arcs. Never edit the input."""
import argparse
import json
import math
import sys
from bisect import bisect_right
from collections import defaultdict
from pathlib import Path
from zipfile import BadZipFile

if __package__:
    from .bar_review import read_chart
    from .flow_review import ANGLES, decode, finite
    from .tech_phrase import lock, manual_reasons
else:
    from bar_review import read_chart
    from flow_review import ANGLES, decode, finite
    from tech_phrase import lock, manual_reasons

MODES = ("straight", "cw", "ccw")


def parse(spec):
    fields = spec.split(":")
    if len(fields) not in (3, 4, 6) or fields[0] not in ("L", "R"):
        raise ValueError("경로는 L:시작박:끝박[:straight|cw|ccw[:머리승수:꼬리승수]]입니다.")
    hand = "LR".index(fields[0])
    start, end = (finite(float(t)) for t in fields[1:3])
    mode = MODES.index(fields[3]) if len(fields) >= 4 else 0
    mu, tmu = (map(float, fields[4:]) if len(fields) == 6 else (1., 1.))
    if start >= end or min(finite(mu), finite(tmu)) < 0:
        raise ValueError("시작박 < 끝박이고 두 승수는 0 이상이어야 합니다.")
    return hand, start, end, mode, mu, tmu


def matches(arc, required):
    for key, expected in required.items():
        value = finite(arc.get(key, 0))
        if key in ("mu", "tmu"):
            if not math.isclose(value, expected, rel_tol=1e-6, abs_tol=1e-7):
                return False
        elif value != expected:
            return False
    return not arc.get("customData")


def plan(chart, specs, *, check=False, locks=()):
    """Resolve named adjacent anchors, preserving all notes and pre-existing arcs."""
    if not str(chart.get("version", "")).startswith("3.") or not specs:
        raise ValueError("v3 난이도와 하나 이상의 경로가 필요합니다.")
    groups = defaultdict(list)
    for obj in chart["colorNotes"]:
        note = decode(obj)
        groups[note.hand, note.beat].append((note, obj.get("customData", {})))
    times = [sorted(b for c, b in groups if c == h) for h in range(2)]
    if any(key not in groups for key in locks):
        raise ValueError("잠글 타격을 찾을 수 없습니다.")

    def anchor(h, b):
        items = groups.get((h, b), [])
        if not items:
            raise ValueError(f"{b}박에 해당 손의 노트가 없습니다.")
        reasons = manual_reasons([n for n, _ in items], {})
        if any(set(data) - {"color"} for _, data in items):
            reasons.append("customData")
        if reasons:
            raise ValueError(f"{b}박은 직접 확인하세요 ({', '.join(reasons)}).")
        return items[0][0]

    existing = chart.get("sliders", [])
    chains = chart.get("burstSliders", [])
    added, kept, review = [], [], []
    seen = set()
    for spec in specs:
        try:
            h, a, b, mode, mu, tmu = parse(spec)
            if (h, a, b) in seen:
                raise ValueError("같은 손의 경로를 중복 지정했습니다.")
            seen.add((h, a, b))
            head, tail = anchor(h, a), anchor(h, b)
            if times[h][bisect_right(times[h], a)] != b:
                raise ValueError("중간에 같은 손의 타격이 있습니다. 구간을 나눠 확인하세요.")
            if mode and (head.x != tail.x or (ANGLES[head.direction] - ANGLES[tail.direction]) % 180):
                raise ValueError("cw/ccw는 같은 열에서 두 화살표가 같거나 정반대일 때만 사용하세요.")
            if any(s.get("c", 0) == h and s.get("b", 0) <= b and s.get("tb", 0) >= a
                   for s in chains):
                raise ValueError("같은 손의 체인과 닿습니다. 직접 확인하세요.")
            arc = dict(c=h, b=head.beat, x=int(head.x), y=int(head.y), d=head.direction,
                       mu=mu, tb=tail.beat, tx=int(tail.x), ty=int(tail.y), tc=tail.direction,
                       tmu=tmu, m=mode)
            # A tail can also be the next head. Only intersecting interiors compete.
            hits = [s for s in existing if s.get("c", 0) == h
                    and s.get("b", 0) < b and s.get("tb", 0) > a]
            matching = [s for s in hits if matches(s, arc)]
            if len(matching) > 1:
                raise ValueError("같은 안내선이 중복됩니다. 기존 연출과 구분해 직접 확인하세요.")
            if matching:
                kept.append(matching[0])
                if len(hits) > 1:
                    review.append({"path": spec, "other_arcs": len(hits) - 1})
            elif hits:
                raise ValueError("기존 Arc가 다른 경로입니다. 연출·양 끝·곡선·변환을 직접 확인하세요.")
            elif check:
                raise ValueError("설계한 Arc가 빠졌습니다.")
            elif (h, a) in locks or (h, b) in locks:
                raise ValueError("잠긴 타격에 Arc를 추가할 수 없습니다.")
            else:
                added.append(arc)
        except ValueError as exc:
            raise ValueError(f"{spec} — {exc}") from exc
    return {"added": added, "matched": kept, "review": review}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", type=Path)
    p.add_argument("--member", help="ZIP 안의 난이도 파일명")
    p.add_argument("--arc", action="append", required=True, help="손별 경로마다 반복. 예: L:8:10:cw:1:0.8")
    p.add_argument("--lock", action="append", type=lock, default=[], help="새 연결을 금지할 타격. 예: R:8")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="지정한 경로가 모두 구현됐는지 검사")
    mode.add_argument("--output", type=Path, help="기존 파일을 덮어쓰지 않고 새 .dat 사본에 반영")
    args = p.parse_args()
    try:
        chart = read_chart(args.path, args.member)
        result = plan(chart, args.arc, check=args.check, locks=args.lock)
        if args.output:
            if args.output.suffix.lower() != ".dat":
                raise ValueError("출력은 새 난이도 .dat 파일이어야 합니다.")
            if result["added"]:
                chart.setdefault("sliders", []).extend(result["added"])
                chart["sliders"].sort(key=lambda s: s.get("b", 0))
            data = json.dumps(chart, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            plan(json.loads(data), args.arc, check=True)
            with args.output.open("x", encoding="utf-8") as f:
                f.write(data)
            result["output"] = str(args.output)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
    except (BadZipFile, OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
