"""Print a GitHub job summary row for the JUnit results from Gradle."""

from pathlib import Path
import sys
import xml.etree.ElementTree as ET


def main():
    totals = dict.fromkeys(("tests", "failures", "errors", "skipped"), 0)
    reports = sorted(Path.cwd().glob("*/build/test-results/**/TEST-*.xml"))
    if not reports:
        print("| JUnit tests | No XML reports generated |")
        return 0

    for report in reports:
        try:
            suite = ET.parse(report).getroot()
            counts = {key: int(suite.attrib[key]) for key in totals}
            if (suite.tag != "testsuite" or min(counts.values()) < 0
                    or counts["tests"] < counts["failures"] + counts["errors"] + counts["skipped"]):
                raise ValueError("Invalid JUnit test counts")
        except (ET.ParseError, OSError, KeyError, ValueError) as error:
            print(f"{report}: {error}", file=sys.stderr)
            print("| JUnit tests | Could not read results |")
            return 1
        for key, count in counts.items():
            totals[key] += count

    failed = totals["failures"] + totals["errors"]
    passed = totals["tests"] - failed - totals["skipped"]
    result = "Failed" if failed else "Passed" if passed else "No tests executed"
    print(f"| JUnit tests | {result} ({passed} passed, {failed} failed, "
          f"{totals['skipped']} skipped) |")
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
