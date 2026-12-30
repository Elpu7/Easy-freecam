"""Print GitHub job summary rows from the JaCoCo XML report."""

import argparse
from pathlib import Path
import sys
import xml.etree.ElementTree as ET


METRICS = {"LINE": "Line", "BRANCH": "Branch", "METHOD": "Method", "INSTRUCTION": "Instruction"}


def coverage_rows(report):
    root = ET.parse(report).getroot()
    if root.tag != "report":
        raise ValueError("Expected a JaCoCo report")

    totals = {}
    for counter in root.findall("counter"):
        metric = counter.get("type")
        if metric not in METRICS:
            continue
        covered, missed = int(counter.attrib["covered"]), int(counter.attrib["missed"])
        if metric in totals or min(covered, missed) < 0:
            raise ValueError(f"Invalid report-level {metric} counter")
        totals[metric] = (covered, covered + missed)
    if not totals:
        raise ValueError("No report-level JaCoCo counters")

    rows = []
    for metric, label in METRICS.items():
        covered, total = totals.get(metric, (0, 0))
        value = f"{100 * covered / total:.2f}% ({covered}/{total})" if total else "N/A (no items)"
        rows.append(f"| {label} coverage | {value} |")
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args(argv)
    try:
        print("\n".join(coverage_rows(args.report)))
    except FileNotFoundError:
        print("| JaCoCo coverage | Unavailable (XML report was not generated) |")
    except (OSError, ET.ParseError, KeyError, ValueError) as error:
        print(f"{args.report}: {error}", file=sys.stderr)
        print("| JaCoCo coverage | Unavailable (could not read XML report) |")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
