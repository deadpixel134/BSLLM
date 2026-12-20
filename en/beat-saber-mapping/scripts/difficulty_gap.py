"""Compare finished-chart counts and an optional BeatLeader estimate with agreed ranges.

Reads numbers only. Does not rate, edit, or install a map.
"""
import argparse
from fractions import Fraction


def compare(low, high, first, last):
    """Minimum signed gap from the expected interval, using exact arithmetic."""
    if not (0 < low <= high and 0 <= first <= last):
        raise ValueError("Use positive lower and upper bounds in order and nonnegative results.")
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
                        help="One estimate or the lower and upper bounds of the finished chart")
    args = parser.parse_args()
    if not (args.average or args.peak or args.stars):
        parser.error("Choose at least one metric.")
    if args.stars and not 0 < args.stars[0] <= args.stars[1]:
        parser.error("Give --stars two positive values, lower bound first.")
    if args.estimate and (not args.stars or len(args.estimate) > 2 or min(args.estimate) <= 0):
        parser.error("Use --estimate with --stars and one or two positive values.")

    rows = []
    for name, values in (("Average NPS", args.average), ("Peak 5 s NPS", args.peak)):
        if values:
            low, high, count, *length = values
            seconds = length[0] if length else Fraction(5)
            if seconds <= 0 or count < 0 or count.denominator != 1:
                parser.error("Enter a nonnegative integer note count and a positive duration.")
            value = count / seconds
            rows.append((name, low, high, value, value))
    if args.stars:
        if args.estimate:
            rows.append(("Estimated BeatLeader ★", *args.stars, args.estimate[0], args.estimate[-1]))
        else:
            print("No BeatLeader estimate available. Skipping this comparison.")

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
            percent = "below 10%"
        print(f"{name}  {float(low):g}~{float(high):g} → {value}  {percent}")
    if ask:
        print("Ask the user about " + ", ".join(ask))
        print("Offer to keep the chart, raise the difficulty or lower it. Recommend keeping a natural pattern first.")
        print("For a change, compare the scope and expected values of two or three comfortable options in the chosen direction.")
        print("Preserve the signature movements and choreography unless the user specifies a change.")
        print("Apply only the option the user approves.")
    elif rows:
        print("All compared metrics are within 10% of the agreed ranges.")


if __name__ == "__main__":
    main()
