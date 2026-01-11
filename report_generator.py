"""Generate JSON and Markdown reports from churn analysis."""
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from data_model import ChurnAnalysis, FileChurnData


def get_single_touch_files(analysis: ChurnAnalysis) -> List[FileChurnData]:
    """Get files that were only modified once (stable code)."""
    return [f for f in analysis.file_churn.values() if f.total_modifications == 1]


def get_high_churn_files(analysis: ChurnAnalysis, limit: int = 50, min_score: float = 0) -> List[FileChurnData]:
    """Get files with highest churn scores."""
    files = [f for f in analysis.file_churn.values() if f.churn_score >= min_score]
    return sorted(files, key=lambda x: x.churn_score, reverse=True)[:limit]


def get_line_range_hotspots(analysis: ChurnAnalysis, limit: int = 50, min_touches: int = 1) -> List[Dict]:
    """Get line ranges with highest touch counts."""
    all_ranges = []
    for filepath, data in analysis.file_churn.items():
        for range_key, repo_touches in data.line_range_touches.items():
            total_touches = sum(repo_touches.values())
            if total_touches >= min_touches:
                all_ranges.append({
                    "filepath": filepath,
                    "range": range_key,
                    "total_touches": total_touches,
                    "repo_touches": dict(repo_touches),
                    "repos_count": len(repo_touches)
                })
    return sorted(all_ranges, key=lambda x: x["total_touches"], reverse=True)[:limit]


def get_cross_platform_files(analysis: ChurnAnalysis, min_repos: int = 2) -> List[FileChurnData]:
    """Get files modified across multiple repositories."""
    files = [f for f in analysis.file_churn.values() if len(f.repos_modified_in) >= min_repos]
    return sorted(files, key=lambda x: x.churn_score, reverse=True)


def get_divergent_files(analysis: ChurnAnalysis, min_divergence: float = 0.3) -> List[Dict]:
    """Get files with divergent modification patterns across repos."""
    return _find_divergent_files(analysis, min_divergence)


def output_file_list(
    files: List,
    output_path: Optional[str] = None,
    format: str = "plain"
) -> str:
    """Output a list of files to stdout or file.

    Args:
        files: List of FileChurnData objects or dicts
        output_path: Optional path to write to (if None, returns string)
        format: "plain" for simple list, "detailed" for more info

    Returns:
        The formatted output string
    """
    lines = []

    for item in files:
        if isinstance(item, FileChurnData):
            if format == "detailed":
                repos = ",".join(sorted(item.repos_modified_in))
                lines.append(f"{item.filepath}\t{item.churn_score:.0f}\t{item.total_modifications}\t{repos}")
            else:
                lines.append(item.filepath)
        elif isinstance(item, dict):
            if "divergence_score" in item:
                # Divergent file
                if format == "detailed":
                    repos_info = " ".join(f"{r}:{d['mods']}" for r, d in item['repo_data'].items())
                    lines.append(f"{item['filepath']}\t{item['divergence_score']:.2f}\t{repos_info}")
                else:
                    lines.append(item['filepath'])
            elif "range" in item:
                # Line range hotspot
                if format == "detailed":
                    repos = ",".join(sorted(item['repo_touches'].keys()))
                    lines.append(f"{item['filepath']}\t{item['range']}\t{item['total_touches']}\t{repos}")
                else:
                    lines.append(f"{item['filepath']}:{item['range']}")
            else:
                lines.append(str(item))

    output = "\n".join(lines)

    if output_path:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(output + "\n")

    return output


def generate_json_report(analysis: ChurnAnalysis, output_path: str) -> None:
    """Export analysis data to JSON file."""
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(analysis.to_json(indent=2))


def generate_markdown_report(analysis: ChurnAnalysis, output_path: str) -> None:
    """Generate a Markdown summary report."""
    lines = []

    lines.append("# Code Churn Analysis Report")
    lines.append("")
    lines.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")
    lines.append("## Overview")
    lines.append("")
    lines.append(f"- **Repositories Analyzed:** {', '.join(analysis.repos)}")
    if analysis.date_range_start:
        lines.append(f"- **Date Range:** {analysis.date_range_start.strftime('%Y-%m-%d')} to {analysis.date_range_end.strftime('%Y-%m-%d') if analysis.date_range_end else 'present'}")
    lines.append(f"- **Total Files Modified:** {len(analysis.file_churn)}")
    lines.append(f"- **Total Commits Analyzed:** {sum(len(d.commits) for d in analysis.file_churn.values())}")
    lines.append(f"- **Cross-Repo Files:** {len(analysis.get_cross_repo_files())}")
    lines.append(f"- **Line Range Bucket Size:** {analysis.bucket_size} lines")
    lines.append("")

    # Repository Statistics
    if analysis.repo_stats:
        lines.append("## Repository Statistics")
        lines.append("")
        total_lines = sum(s.total_lines for s in analysis.repo_stats.values())
        lines.append(f"**Total lines across all repos:** {total_lines:,}")
        lines.append("")
        lines.append("| Repository | Total Lines | Total Files | Commits | Branch |")
        lines.append("|------------|-------------|-------------|---------|--------|")

        for repo_name in analysis.repos:
            stats = analysis.repo_stats.get(repo_name)
            if stats:
                lines.append(f"| {repo_name} | {stats.total_lines:,} | {stats.total_files:,} | {stats.commit_count:,} | {stats.branch} |")

        lines.append("")

        # Top file types per repo
        lines.append("### Lines by File Type")
        lines.append("")
        for repo_name in analysis.repos:
            stats = analysis.repo_stats.get(repo_name)
            if stats and stats.lines_by_extension:
                top_exts = sorted(
                    stats.lines_by_extension.items(),
                    key=lambda x: x[1]["lines"],
                    reverse=True
                )[:5]
                ext_str = ", ".join(f"{ext} ({data['lines']:,})" for ext, data in top_exts)
                lines.append(f"- **{repo_name}:** {ext_str}")
        lines.append("")

    lines.append("## Top 10 Highest-Churn Files")
    lines.append("")
    lines.append("| Rank | File | Churn Score | Modifications | Repos |")
    lines.append("|------|------|-------------|---------------|-------|")

    top_files = analysis.get_top_churn_files(10)
    for i, file_data in enumerate(top_files, 1):
        repos = ", ".join(sorted(file_data.repos_modified_in))
        filepath = file_data.filepath
        if len(filepath) > 60:
            filepath = "..." + filepath[-57:]
        lines.append(f"| {i} | `{filepath}` | {file_data.churn_score:.0f} | {file_data.total_modifications} | {repos} |")

    lines.append("")

    lines.append("## Top 10 Highest-Churn Line Ranges")
    lines.append("")
    lines.append("| Rank | File | Line Range | Touches | Repos |")
    lines.append("|------|------|------------|---------|-------|")

    top_ranges = analysis.get_top_churn_line_ranges(10)
    for i, range_data in enumerate(top_ranges, 1):
        filepath = range_data["filepath"]
        if len(filepath) > 40:
            filepath = "..." + filepath[-37:]
        repos = ", ".join(sorted(range_data["repo_touches"].keys()))
        lines.append(f"| {i} | `{filepath}` | {range_data['range']} | {range_data['total_touches']} | {repos} |")

    lines.append("")

    cross_repo_files = analysis.get_cross_repo_files()
    if cross_repo_files:
        lines.append("## Cross-Repository Files")
        lines.append("")
        lines.append("Files modified across multiple repositories may indicate:")
        lines.append("- Core shared functionality")
        lines.append("- Platform-specific adaptations of common code")
        lines.append("- Potential candidates for refactoring into shared modules")
        lines.append("")
        lines.append("| File | Modifications | Repos | Lines +/- |")
        lines.append("|------|---------------|-------|-----------|")

        sorted_cross = sorted(cross_repo_files, key=lambda x: x.churn_score, reverse=True)[:15]
        for file_data in sorted_cross:
            filepath = file_data.filepath
            if len(filepath) > 50:
                filepath = "..." + filepath[-47:]
            repos = ", ".join(sorted(file_data.repos_modified_in))
            lines_changed = f"+{file_data.total_lines_added}/-{file_data.total_lines_deleted}"
            lines.append(f"| `{filepath}` | {file_data.total_modifications} | {repos} | {lines_changed} |")

        lines.append("")

    lines.append("## Divergent Modification Patterns")
    lines.append("")
    lines.append("Files with significantly different modification patterns across repos:")
    lines.append("")

    divergent_files = _find_divergent_files(analysis)
    if divergent_files:
        for file_info in divergent_files[:10]:
            lines.append(f"### `{file_info['filepath']}`")
            lines.append("")
            lines.append(f"**Divergence Score:** {file_info['divergence_score']:.2f}")
            lines.append("")
            lines.append("| Repository | Modifications | Active Line Ranges |")
            lines.append("|------------|---------------|-------------------|")
            for repo, data in file_info['repo_data'].items():
                lines.append(f"| {repo} | {data['mods']} | {data['ranges']} |")
            lines.append("")
    else:
        lines.append("No significant divergent patterns detected.")
        lines.append("")

    lines.append("## Recommendations")
    lines.append("")
    lines.append("Based on the churn analysis, consider reviewing the following areas:")
    lines.append("")

    recommendations = _generate_recommendations(analysis)
    for i, rec in enumerate(recommendations, 1):
        lines.append(f"{i}. **{rec['title']}**")
        lines.append(f"   - {rec['description']}")
        if rec.get('files'):
            lines.append(f"   - Files: {', '.join(f'`{f}`' for f in rec['files'][:5])}")
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("*This report was automatically generated by the Code Churn Analysis Tool.*")

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))


def _find_divergent_files(analysis: ChurnAnalysis, min_divergence: float = 0.3) -> List[Dict]:
    """Find files with divergent modification patterns across repos."""
    divergent = []

    for filepath, file_data in analysis.file_churn.items():
        if len(file_data.repos_modified_in) < 2:
            continue

        repo_mods = {}
        repo_ranges = {}

        for commit in file_data.commits:
            repo = commit.repo_name
            repo_mods[repo] = repo_mods.get(repo, 0) + 1

        for range_key, repo_touches in file_data.line_range_touches.items():
            for repo in repo_touches:
                if repo not in repo_ranges:
                    repo_ranges[repo] = set()
                repo_ranges[repo].add(range_key)

        if len(repo_mods) < 2:
            continue

        mod_values = list(repo_mods.values())
        max_mods = max(mod_values)
        min_mods = min(mod_values)

        if max_mods > 0:
            divergence_score = (max_mods - min_mods) / max_mods
        else:
            divergence_score = 0

        all_ranges = set()
        for ranges in repo_ranges.values():
            all_ranges.update(ranges)

        if len(all_ranges) > 1:
            range_overlap = len(set.intersection(*[set(r) for r in repo_ranges.values()])) / len(all_ranges) if repo_ranges else 1
            divergence_score = max(divergence_score, 1 - range_overlap)

        if divergence_score >= min_divergence:
            divergent.append({
                'filepath': filepath,
                'divergence_score': divergence_score,
                'repo_data': {
                    repo: {
                        'mods': repo_mods.get(repo, 0),
                        'ranges': len(repo_ranges.get(repo, set()))
                    }
                    for repo in file_data.repos_modified_in
                }
            })

    return sorted(divergent, key=lambda x: x['divergence_score'], reverse=True)


def _generate_recommendations(analysis: ChurnAnalysis) -> List[Dict]:
    """Generate recommendations based on churn patterns."""
    recommendations = []

    top_files = analysis.get_top_churn_files(5)
    high_churn_files = [f for f in top_files if f.churn_score > 10]
    if high_churn_files:
        recommendations.append({
            'title': 'High Churn Files - Architectural Review',
            'description': 'These files have been modified frequently across multiple repos. Consider reviewing their architecture for potential simplification or abstraction.',
            'files': [f.filepath for f in high_churn_files]
        })

    top_ranges = analysis.get_top_churn_line_ranges(10)
    hot_ranges = [r for r in top_ranges if r['total_touches'] > 5]
    if hot_ranges:
        hotspot_files = list(set(r['filepath'] for r in hot_ranges))[:5]
        recommendations.append({
            'title': 'Line Range Hotspots',
            'description': 'Specific line ranges in these files are being modified repeatedly. This may indicate ongoing bug fixes or feature adjustments in localized areas.',
            'files': hotspot_files
        })

    cross_repo = analysis.get_cross_repo_files()
    multi_repo_files = [f for f in cross_repo if len(f.repos_modified_in) == len(analysis.repos)]
    if multi_repo_files:
        recommendations.append({
            'title': 'Cross-Platform Synchronization',
            'description': 'These files are modified across all repositories. Consider creating a shared module or ensuring changes are consistently applied.',
            'files': [f.filepath for f in sorted(multi_repo_files, key=lambda x: x.churn_score, reverse=True)[:5]]
        })

    divergent = _find_divergent_files(analysis)
    if divergent:
        recommendations.append({
            'title': 'Divergent Development Patterns',
            'description': 'These files show different modification patterns across repos. This may indicate platform-specific implementations that could benefit from a unified approach.',
            'files': [d['filepath'] for d in divergent[:5]]
        })

    all_files = list(analysis.file_churn.values())
    single_touch = [f for f in all_files if f.total_modifications == 1]
    if len(single_touch) > len(all_files) * 0.5:
        recommendations.append({
            'title': 'Many Single-Touch Files',
            'description': f'{len(single_touch)} files ({len(single_touch)*100//len(all_files)}%) were only modified once. This is healthy and indicates stable code.',
            'files': []
        })

    if not recommendations:
        recommendations.append({
            'title': 'No Major Concerns',
            'description': 'The codebase appears to have healthy churn patterns. Continue monitoring for changes.',
            'files': []
        })

    return recommendations
