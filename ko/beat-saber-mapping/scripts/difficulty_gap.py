"""Compare finished-chart counts and an optional BeatLeader estimate with agreed ranges.

Reads numbers only. Does not rate, edit, or install a map.
"""
import argparse
import json
from fractions import Fraction
import sys


def compare(low, high, first, last):
    """Minimum signed gap from the expected interval, using exact arithmetic."""
    if not (0 < low <= high and 0 <= first <= last):
        raise ValueError("예상 범위는 양수, 결과는 0 이상이며 하한부터 입력해야 합니다.")
    if first > high:
        return (first - high) / high
    if last < low:
        return (last - low) / low
    return Fraction(0)


def coverage(low, high, first, last):
    """Classify the whole estimated interval independently of distance from a forecast."""
    compare(low, high, first, last)
    if first >= low and last <= high:
        return "met"
    if first > high or last < low:
        return "missed"
    return "uncertain"


def describe_gap(low, high, first, last):
    gap = compare(low, high, first, last)
    return dict(actual=[float(first), float(last)], relation=coverage(low, high, first, last),
                gap=float(gap), confirmationRequired=abs(gap) >= Fraction(1, 10))


def requirement_status(*, average=None, minimum=None, stars=None, estimate=None):
    result = {}
    if minimum is not None:
        if minimum <= 0:
            raise ValueError("Expected a positive minimum NPS")
        result["average"] = ("unknown" if average is None else "met" if average >= minimum else "missed")
    if stars is not None:
        low, high = stars
        if not 0 < low <= high:
            raise ValueError("Expected positive, ordered star limits")
        result["stars"] = (coverage(low, high, estimate[0], estimate[-1]) if estimate else "unknown")
    return result


NO_ESTIMATE = "Stars were not compared, because the finished chart has no estimate. Give it with --estimate. --stars and --required-stars are target ranges."


def add_options(parser):
    parser.add_argument("--json", action="store_true", help="Return a structured check, including approval status")
    parser.add_argument("--min-nps", type=Fraction, help="Required average, independent of the forecast")
    parser.add_argument("--actual-average", nargs=2, type=Fraction, metavar=("NOTES", "SECONDS"),
                        help="Supply results when no average forecast was given")
    parser.add_argument("--required-stars", nargs=2, type=Fraction, metavar=("LOW", "HIGH"),
                        help="Range the user insists on. The finished chart goes into --estimate")


def assessment(args, rows):
    if args.actual_average and args.average:
        raise ValueError("Give counts once, using either --average or --actual-average")
    actual = args.actual_average or (args.average[2:] if args.average else None)
    average = None
    if actual:
        count, duration = actual
        if count < 0 or count.denominator != 1 or duration <= 0:
            raise ValueError("Use nonnegative whole notes and positive seconds")
        average = count / duration
    metrics = {}
    for key, row in zip([k for k, use in (("average", args.average), ("peak", args.peak),
                                          ("stars", args.stars and args.estimate)) if use], rows, strict=True):
        _, low, high, first, last = row
        metrics[key] = describe_gap(low, high, first, last)
    if args.stars and not args.estimate:
        metrics["stars"] = dict(relation="unknown", confirmationRequired=False)
    required = requirement_status(average=average, minimum=args.min_nps,
                                  stars=args.required_stars, estimate=args.estimate)
    return dict(metrics=metrics, requirements=required, borderline=required.get("stars") == "uncertain",
                confirmationRequired=any(m["confirmationRequired"] for m in metrics.values()),
                requirementsMet=all(s == "met" for s in required.values()) if required else None,
                **({} if args.estimate or not (args.stars or args.required_stars) else dict(note=NO_ESTIMATE)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--average", nargs=4, type=Fraction,
                        metavar=("LOW", "HIGH", "NOTES", "SECONDS"))
    parser.add_argument("--peak", nargs=3, type=Fraction,
                        metavar=("LOW", "HIGH", "NOTES_IN_5S"))
    parser.add_argument("--stars", nargs=2, type=Fraction, metavar=("LOW", "HIGH"),
                        help="합의한 예상 범위. 완성본의 추정값은 --estimate에")
    parser.add_argument("--estimate", nargs="+", type=Fraction, metavar="STAR",
                        help="완성본의 예상 별점 한 개 또는 하한과 상한")
    add_options(parser)
    args = parser.parse_args()
    if not (args.average or args.peak or args.stars or args.required_stars or args.min_nps is not None):
        parser.error("비교할 지표가 필요합니다.")
    if args.stars and not 0 < args.stars[0] <= args.stars[1]:
        parser.error("--stars에는 양수인 하한과 상한을 차례로 입력하세요.")
    if args.estimate and (not (args.stars or args.required_stars) or len(args.estimate) > 2 or min(args.estimate) <= 0):
        parser.error("--estimate에는 --stars 또는 --required-stars와 함께 양수 한 개 또는 두 개를 입력하세요.")

    rows = []
    for name, values in (("평균 NPS", args.average), ("최고 5초 NPS", args.peak)):
        if values:
            low, high, count, *length = values
            seconds = length[0] if length else Fraction(5)
            if seconds <= 0 or count < 0 or count.denominator != 1:
                parser.error("노트 수는 0 이상의 정수, 시간은 양수여야 합니다.")
            value = count / seconds
            rows.append((name, low, high, value, value))
    if args.stars:
        if args.estimate:
            rows.append(("BeatLeader ★ 추정", *args.stars, args.estimate[0], args.estimate[-1]))

    try:
        result = assessment(args, rows)
    except (ValueError, OverflowError) as err:
        parser.error(str(err))
    if args.json:
        print(json.dumps(result, allow_nan=False))
        return
    if "note" in result:
        print("BeatLeader ★ 추정 보류 (판정 제외). 완성본의 추정값이 있으면 --estimate에 넣으세요. --stars와 --required-stars는 목표 범위입니다.")
    if result["requirements"]:
        print("필수 조건", json.dumps(result["requirements"]))
    if result["metrics"].get("stars", {}).get("relation") == "uncertain":
        print("추정 구간은 예상 범위에 일부만 겹칩니다. 필수 조건은 별도로 판단하세요.")
    ask = []
    for name, low, high, first, last in rows:
        try:
            gap = compare(low, high, first, last)
        except ValueError as e:
            parser.error(f"{name}: {e}")
        value = f"{float(first):g}" if first == last else f"{float(first):g}~{float(last):g}"
        percent = f"{float(gap):+.2%}"
        if abs(gap) >= Fraction(1, 10):
            ask.append(name)
        elif percent[1:] == "10.00%":
            percent = "10% 미만"
        print(f"{name}  {float(low):g}~{float(high):g} → {value}  {percent}")
    if ask:
        print("사용자에게 질문 — " + ", ".join(ask))
        print("유지 / 난이도 상승 / 난이도 하락 중 선택. 패턴이 자연스러우면 유지를 먼저 추천하세요.")
        print("상승·하락을 고르면 해당 방향에서 무리 없이 가능한 수정안 2~3개의 조정 폭과 예상 수치를 비교하세요.")
        print("기존 패턴의 특색과 안무를 유지하고, 별도 지시가 있는 부분은 그 지시를 따르세요.")
        print("구체적인 수정안을 승인받은 뒤 그 안만 반영하세요.")
    elif rows:
        print("비교한 항목 모두 차이 10% 미만")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
