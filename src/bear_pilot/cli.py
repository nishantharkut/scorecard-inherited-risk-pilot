import argparse
from collections.abc import Sequence
from pathlib import Path

from .analysis import analyze
from .collect import COLLECT_WORKERS, collect
from .ecosystems import REGISTRIES, SAMPLE_WORKERS, sample
from .osv import ECOSYSTEMS
from .probe import probe, summarize, summarize_shared


def positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("expected a positive integer") from None
    if number <= 0:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return number


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Collect and analyze inherited supply chain risk."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    sampling = commands.add_parser(
        "sample", help="Build a CSV sample from ecosyste.ms rankings."
    )
    sampling.add_argument("output", type=Path, help="Output sample CSV.")
    sampling.add_argument(
        "size",
        nargs="?",
        type=positive_int,
        default=100,
        help="Packages per ranking (default: 100).",
    )
    sampling.add_argument(
        "ecosystems",
        nargs="*",
        metavar="ecosystem",
        help="Registry names (default: npm pypi).",
    )
    sampling.add_argument(
        "--workers",
        type=positive_int,
        default=SAMPLE_WORKERS,
        help="Ranking pages to fetch at once (default: %(default)s).",
    )

    collection = commands.add_parser(
        "collect", help="Collect dependency, Scorecard and OSV data for a sample."
    )
    collection.add_argument("sample", type=Path, help="Input sample CSV.")
    collection.add_argument(
        "directory", type=Path, help="Output directory for study CSVs."
    )
    collection.add_argument(
        "--workers",
        type=positive_int,
        default=COLLECT_WORKERS,
        help="Threads for API lookups (default: %(default)s).",
    )
    collection.add_argument(
        "--resume",
        action="store_true",
        help="Reuse completed lookups for the same sample.",
    )

    pilot = commands.add_parser(
        "probe", help="Collect dependency data for a single package version."
    )
    pilot.add_argument("ecosystem", choices=ECOSYSTEMS)
    pilot.add_argument("package", help="Package name.")
    pilot.add_argument("version", help="Exact package version.")
    pilot.add_argument(
        "directory",
        type=Path,
        nargs="?",
        default=Path("."),
        help="Existing CSV output directory.",
    )

    analysis = commands.add_parser(
        "analyze", help="Report findings from a study snapshot."
    )
    analysis.add_argument(
        "directory",
        type=Path,
        help="Directory with sample.csv, nodes.csv and repos.csv.",
    )
    analysis.add_argument(
        "ecosystems",
        nargs="*",
        metavar="ecosystem",
        help="Limit per-ecosystem sections.",
    )

    summary = commands.add_parser(
        "summarize", help="Print a table from single-package probe CSVs."
    )
    summary.add_argument(
        "directory",
        type=Path,
        nargs="?",
        default=Path("data/2026-12-14-express-pilot"),
        help="Probe CSV directory (default: data/2026-12-14-express-pilot).",
    )
    summary.add_argument(
        "--shared",
        action="store_true",
        help="Show low-scoring repositories shared by probes.",
    )

    args = parser.parse_args(argv)
    if args.command == "sample":
        for ecosystem in args.ecosystems:
            if ecosystem not in REGISTRIES:
                sampling.error(
                    f"unknown ecosystem {ecosystem!r}. Choose from {', '.join(REGISTRIES)}"
                )
        sample(
            args.output,
            args.size,
            args.ecosystems or ("npm", "pypi"),
            workers=args.workers,
        )
    elif args.command == "collect":
        options = {"workers": args.workers}
        if args.resume:
            options["resume"] = True
        collect(args.sample, args.directory, **options)
    elif args.command == "probe":
        probe(args.ecosystem, args.package, args.version, args.directory)
    elif args.command == "analyze":
        analyze(args.directory, args.ecosystems)
    elif args.shared:
        summarize_shared(args.directory)
    else:
        summarize(args.directory)
