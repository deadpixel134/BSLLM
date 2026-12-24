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
        raise ValueError("Use positive lower and upper bounds in order and nonnegative results.")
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
                        help="Agreed forecast. The estimate of the finished chart goes into --estimate")
    parser.add_argument("--estimate", nargs="+", type=Fraction, metavar="STAR",
                        help="One estimate or the lower and upper bounds of the finished chart")
    add_options(parser)
    args = parser.parse_args()
    if not (args.average or args.peak or args.stars or args.required_stars or args.min_nps is not None):
        parser.error("Choose at least one metric.")
    if args.stars and not 0 < args.stars[0] <= args.stars[1]:
        parser.error("Give --stars two positive values, lower bound first.")
    if args.estimate and (not (args.stars or args.required_stars) or len(args.estimate) > 2 or min(args.estimate) <= 0):
        parser.error("Use --estimate with --stars or --required-stars and one or two positive values.")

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

    try:
        result = assessment(args, rows)
    except (ValueError, OverflowError) as err:
        parser.error(str(err))
    if args.json:
        print(json.dumps(result, allow_nan=False))
        return
    if "note" in result:
        print("No BeatLeader estimate available. Skipping this comparison. Give one with --estimate. --stars and --required-stars are target ranges.")
    if result["requirements"]:
        print("Required:", json.dumps(result["requirements"]))
    if result["metrics"].get("stars", {}).get("relation") == "uncertain":
        print("Partial overlap: the estimate is not fully within the forecast.")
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
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    main()
