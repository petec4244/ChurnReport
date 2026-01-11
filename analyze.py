#!/usr/bin/env python3
"""
Code Churn Analysis Tool

Analyzes git repositories to identify code churn patterns and generate
interactive visualizations for identifying areas of architectural uncertainty.
"""
import argparse
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from data_model import ChurnAnalysis, RepoStats
from git_parser import analyze_repository, get_repo_info, count_repo_lines
from html_generator import generate_dashboard
from report_generator import (
    generate_json_report,
    generate_markdown_report,
    get_single_touch_files,
    get_high_churn_files,
    get_line_range_hotspots,
    get_cross_platform_files,
    get_divergent_files,
    output_file_list,
)


SCRIPT_DIR = Path(__file__).parent.resolve()
DEFAULT_MACOS = SCRIPT_DIR.parent / "hiwave-macos"
DEFAULT_LINUX = SCRIPT_DIR.parent / "hiwave-linux"
DEFAULT_WINDOWS = SCRIPT_DIR.parent / "hiwave-windows"


def parse_date(date_str: str) -> datetime:
    """Parse a date string in YYYY-MM-DD format."""
    try:
        return datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        raise argparse.ArgumentTypeError(f"Invalid date format: {date_str}. Use YYYY-MM-DD.")


def run_analysis(
    macos_path: Optional[Path],
    linux_path: Optional[Path],
    windows_path: Optional[Path],
    output_dir: Path,
    since: Optional[datetime] = None,
    until: Optional[datetime] = None,
    file_pattern: Optional[str] = None,
    bucket_size: int = 50,
    branch: Optional[str] = None,
    verbose: bool = False,
    list_single_touch: bool = False,
    list_high_churn: bool = False,
    list_hotspots: bool = False,
    list_cross_platform: bool = False,
    list_divergent: bool = False,
    list_limit: int = 50,
    list_detailed: bool = False,
) -> None:
    """Run the churn analysis on the specified repositories."""

    repos = []
    repo_configs = [
        ("hiwave-macos", macos_path),
        ("hiwave-linux", linux_path),
        ("hiwave-windows", windows_path),
    ]

    for name, path in repo_configs:
        if path and path.exists():
            repos.append((name, path))
            if verbose:
                info = get_repo_info(path)
                print(f"  {name}: {info.get('branch', 'unknown')} ({info.get('commit_count', '?')} commits)")

    if not repos:
        print("Error: No valid repositories found.")
        print("Specify at least one repository path.")
        sys.exit(1)

    if verbose:
        print(f"\nAnalyzing {len(repos)} repositories...")
        if since:
            print(f"  Since: {since.strftime('%Y-%m-%d')}")
        if until:
            print(f"  Until: {until.strftime('%Y-%m-%d')}")
        if file_pattern:
            print(f"  File pattern: {file_pattern}")
        print(f"  Bucket size: {bucket_size} lines")
        print()

    analysis = ChurnAnalysis(
        repos=[name for name, _ in repos],
        date_range_start=since,
        date_range_end=until,
        bucket_size=bucket_size
    )

    # Collect repo statistics (line counts, etc.)
    if verbose:
        print("Counting lines in repositories...")
    for repo_name, repo_path in repos:
        info = get_repo_info(repo_path)
        line_stats = count_repo_lines(repo_path)

        analysis.repo_stats[repo_name] = RepoStats(
            name=repo_name,
            total_lines=line_stats["total_lines"],
            total_files=line_stats["total_files"],
            commit_count=info.get("commit_count", 0),
            branch=info.get("branch", ""),
            lines_by_extension=line_stats["lines_by_extension"]
        )

        if verbose:
            print(f"  {repo_name}: {line_stats['total_lines']:,} lines in {line_stats['total_files']:,} files")

    if verbose:
        print()

    total_changes = 0
    for repo_name, repo_path in repos:
        if verbose:
            print(f"Analyzing {repo_name}...", end=" ", flush=True)

        repo_changes = 0
        for change in analyze_repository(
            repo_path=repo_path,
            repo_name=repo_name,
            since=since,
            until=until,
            branch=branch,
            file_pattern=file_pattern
        ):
            analysis.add_file_change(change)
            repo_changes += 1

        total_changes += repo_changes
        if verbose:
            print(f"{repo_changes} file changes")

    if verbose:
        print(f"\nTotal: {total_changes} file changes across {len(analysis.file_churn)} unique files")
        print()

    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    dashboard_path = output_dir / f"dashboard_{timestamp}.html"
    generate_dashboard(analysis, str(dashboard_path))
    if verbose:
        print(f"Generated: {dashboard_path}")

    latest_dashboard = output_dir / "dashboard.html"
    generate_dashboard(analysis, str(latest_dashboard))

    json_path = output_dir / f"churn_data_{timestamp}.json"
    generate_json_report(analysis, str(json_path))
    if verbose:
        print(f"Generated: {json_path}")

    latest_json = output_dir / "churn_data.json"
    generate_json_report(analysis, str(latest_json))

    report_path = output_dir / f"report_{timestamp}.md"
    generate_markdown_report(analysis, str(report_path))
    if verbose:
        print(f"Generated: {report_path}")

    latest_report = output_dir / "report.md"
    generate_markdown_report(analysis, str(latest_report))

    # Check if any list output is requested
    any_list_output = any([
        list_single_touch, list_high_churn, list_hotspots,
        list_cross_platform, list_divergent
    ])

    if any_list_output:
        output_format = "detailed" if list_detailed else "plain"
        print()  # Blank line before lists

        if list_single_touch:
            files = get_single_touch_files(analysis)
            if list_limit:
                files = files[:list_limit]
            print(f"# Single-Touch Files ({len(files)} files)")
            print(output_file_list(files, format=output_format))
            print()

            list_path = output_dir / "single_touch_files.txt"
            output_file_list(files, str(list_path), format=output_format)

        if list_high_churn:
            files = get_high_churn_files(analysis, limit=list_limit)
            print(f"# High Churn Files ({len(files)} files)")
            print(output_file_list(files, format=output_format))
            print()

            list_path = output_dir / "high_churn_files.txt"
            output_file_list(files, str(list_path), format=output_format)

        if list_hotspots:
            hotspots = get_line_range_hotspots(analysis, limit=list_limit)
            print(f"# Line Range Hotspots ({len(hotspots)} ranges)")
            print(output_file_list(hotspots, format=output_format))
            print()

            list_path = output_dir / "line_range_hotspots.txt"
            output_file_list(hotspots, str(list_path), format=output_format)

        if list_cross_platform:
            files = get_cross_platform_files(analysis)
            if list_limit:
                files = files[:list_limit]
            print(f"# Cross-Platform Files ({len(files)} files)")
            print(output_file_list(files, format=output_format))
            print()

            list_path = output_dir / "cross_platform_files.txt"
            output_file_list(files, str(list_path), format=output_format)

        if list_divergent:
            files = get_divergent_files(analysis)
            if list_limit:
                files = files[:list_limit]
            print(f"# Divergent Development Files ({len(files)} files)")
            print(output_file_list(files, format=output_format))
            print()

            list_path = output_dir / "divergent_files.txt"
            output_file_list(files, str(list_path), format=output_format)

    print(f"\nAnalysis complete!")
    print(f"  Dashboard: {latest_dashboard}")
    print(f"  JSON Data: {latest_json}")
    print(f"  Report: {latest_report}")

    if any_list_output:
        print(f"  Lists saved to: {output_dir}")


def watch_mode(
    macos_path: Optional[Path],
    linux_path: Optional[Path],
    windows_path: Optional[Path],
    output_dir: Path,
    interval_minutes: int,
    **kwargs
) -> None:
    """Run analysis in watch mode, regenerating every N minutes."""
    print(f"Watch mode enabled. Regenerating every {interval_minutes} minutes.")
    print("Press Ctrl+C to stop.\n")

    while True:
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Running analysis...")
        try:
            run_analysis(macos_path, linux_path, windows_path, output_dir, **kwargs)
        except Exception as e:
            print(f"Error during analysis: {e}")

        print(f"Waiting {interval_minutes} minutes until next run...")
        time.sleep(interval_minutes * 60)


def main() -> None:
    """Main entry point for the CLI."""
    parser = argparse.ArgumentParser(
        description="Analyze git repositories for code churn patterns.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic usage with defaults (analyzes sibling hiwave-* repos)
  python analyze.py --output ./reports/

  # Specify custom repo paths
  python analyze.py \\
    --macos ~/code/hiwave-macos \\
    --linux ~/code/hiwave-linux \\
    --windows ~/code/hiwave-windows \\
    --output ./churn-reports/

  # With date filter and file pattern
  python analyze.py \\
    --since 2024-06-01 \\
    --file-pattern "src/**/*.rs" \\
    --output ./reports/

  # Watch mode (regenerate every 30 minutes)
  python analyze.py --output ./reports/ --watch 30

  # Output specific file lists
  python analyze.py --output ./reports/ --list-high-churn --list-detailed

  # Output all lists with detailed info
  python analyze.py --output ./reports/ --list-all --list-detailed --list-limit 100
        """
    )

    parser.add_argument(
        "--macos",
        type=Path,
        default=DEFAULT_MACOS,
        help=f"Path to macOS repository (default: {DEFAULT_MACOS})"
    )
    parser.add_argument(
        "--linux",
        type=Path,
        default=DEFAULT_LINUX,
        help=f"Path to Linux repository (default: {DEFAULT_LINUX})"
    )
    parser.add_argument(
        "--windows",
        type=Path,
        default=DEFAULT_WINDOWS,
        help=f"Path to Windows repository (default: {DEFAULT_WINDOWS})"
    )
    parser.add_argument(
        "--output", "-o",
        type=Path,
        default=Path("./reports"),
        help="Output directory for reports (default: ./reports)"
    )
    parser.add_argument(
        "--since",
        type=parse_date,
        help="Only include commits after this date (YYYY-MM-DD)"
    )
    parser.add_argument(
        "--until",
        type=parse_date,
        help="Only include commits before this date (YYYY-MM-DD)"
    )
    parser.add_argument(
        "--file-pattern",
        type=str,
        help="Glob pattern to filter files (e.g., 'src/**/*.rs')"
    )
    parser.add_argument(
        "--bucket-size",
        type=int,
        default=50,
        help="Line range bucket size (default: 50)"
    )
    parser.add_argument(
        "--branch",
        type=str,
        help="Branch to analyze (default: current branch)"
    )
    parser.add_argument(
        "--watch",
        type=int,
        metavar="MINUTES",
        help="Watch mode: regenerate every N minutes"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose output"
    )

    # List output options
    list_group = parser.add_argument_group('List Output Options')
    list_group.add_argument(
        "--list-single-touch",
        action="store_true",
        help="Output list of single-touch files (stable code)"
    )
    list_group.add_argument(
        "--list-high-churn",
        action="store_true",
        help="Output list of high churn files"
    )
    list_group.add_argument(
        "--list-hotspots",
        action="store_true",
        help="Output list of line range hotspots"
    )
    list_group.add_argument(
        "--list-cross-platform",
        action="store_true",
        help="Output list of files modified across multiple repos"
    )
    list_group.add_argument(
        "--list-divergent",
        action="store_true",
        help="Output list of files with divergent modification patterns"
    )
    list_group.add_argument(
        "--list-all",
        action="store_true",
        help="Output all lists"
    )
    list_group.add_argument(
        "--list-limit",
        type=int,
        default=50,
        help="Maximum number of items per list (default: 50, 0 for unlimited)"
    )
    list_group.add_argument(
        "--list-detailed",
        action="store_true",
        help="Include detailed info (scores, repos) in list output"
    )

    args = parser.parse_args()

    # Handle --list-all
    if args.list_all:
        args.list_single_touch = True
        args.list_high_churn = True
        args.list_hotspots = True
        args.list_cross_platform = True
        args.list_divergent = True

    common_kwargs = {
        "since": args.since,
        "until": args.until,
        "file_pattern": args.file_pattern,
        "bucket_size": args.bucket_size,
        "branch": args.branch,
        "verbose": args.verbose,
        "list_single_touch": args.list_single_touch,
        "list_high_churn": args.list_high_churn,
        "list_hotspots": args.list_hotspots,
        "list_cross_platform": args.list_cross_platform,
        "list_divergent": args.list_divergent,
        "list_limit": args.list_limit if args.list_limit > 0 else None,
        "list_detailed": args.list_detailed,
    }

    if args.watch:
        watch_mode(
            args.macos, args.linux, args.windows,
            args.output, args.watch,
            **common_kwargs
        )
    else:
        run_analysis(
            args.macos, args.linux, args.windows,
            args.output,
            **common_kwargs
        )


if __name__ == "__main__":
    main()
