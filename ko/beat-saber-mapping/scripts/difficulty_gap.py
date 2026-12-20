"""Compare finished-chart counts and an optional BeatLeader estimate with agreed ranges.

Reads numbers only. Does not rate, edit, or install a map.
"""
import argparse
from fractions import Fraction


def compare(low, high, first, last):
    """Minimum signed gap from the expected interval, using exact arithmetic."""
    if not (0 < low <= high and 0 <= first <= last):
        raise ValueError("예상 범위는 양수, 결과는 0 이상이며 하한부터 입력해야 합니다.")
    if first > high:
        return (first - high) / high
    if last < low:
        return (last - low) / low
    return Fraction(0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--average", nargs=4, type=Fraction,
                        metavar=("LOW", "HIGH", "NOTES", "SECONDS"))
    parser.add_argument("--peak", nargs=3, type=Fraction,
                        metavar=("LOW", "HIGH", "NOTES_IN_5S"))
    parser.add_argument("--stars", nargs=2, type=Fraction, metavar=("LOW", "HIGH"))
    parser.add_argument("--estimate", nargs="+", type=Fraction, metavar="STAR",
                        help="완성본의 예상 별점 한 개 또는 하한과 상한")
    args = parser.parse_args()
    if not (args.average or args.peak or args.stars):
        parser.error("비교할 지표가 필요합니다.")
    if args.stars and not 0 < args.stars[0] <= args.stars[1]:
        parser.error("--stars에는 양수인 하한과 상한을 차례로 입력하세요.")
    if args.estimate and (not args.stars or len(args.estimate) > 2 or min(args.estimate) <= 0):
        parser.error("--estimate에는 --stars와 함께 양수 한 개 또는 두 개를 입력하세요.")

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
        else:
            print("BeatLeader ★ 추정 보류 (판정 제외)")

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
    main()
