"""Git repository parsing for churn analysis."""
import subprocess
import re
from datetime import datetime
from pathlib import Path
from typing import Generator, List, Optional, Tuple
from fnmatch import fnmatch

from data_model import CommitInfo, FileChange, LineRange


def run_git_command(repo_path: Path, args: List[str]) -> str:
    """Run a git command and return the output."""
    cmd = ["git", "-C", str(repo_path)] + args
    result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if result.returncode != 0:
        raise RuntimeError(f"Git command failed: {' '.join(cmd)}\n{result.stderr}")
    return result.stdout


def parse_git_log(
    repo_path: Path,
    repo_name: str,
    since: Optional[datetime] = None,
    until: Optional[datetime] = None,
    branch: Optional[str] = None
) -> Generator[Tuple[CommitInfo, List[str]], None, None]:
    """
    Parse git log to get commit information and list of changed files.

    Yields tuples of (CommitInfo, list of changed file paths).
    """
    args = [
        "log",
        "--pretty=format:%H|%ai|%an|%s",
        "--name-only"
    ]

    if since:
        args.append(f"--since={since.strftime('%Y-%m-%d')}")
    if until:
        args.append(f"--until={until.strftime('%Y-%m-%d')}")
    if branch:
        args.append(branch)

    output = run_git_command(repo_path, args)

    current_commit = None
    current_files: List[str] = []

    for line in output.split('\n'):
        line = line.strip()
        if not line:
            continue

        if '|' in line and len(line.split('|')) >= 4:
            if current_commit:
                yield current_commit, current_files

            parts = line.split('|', 3)
            commit_hash = parts[0]
            date_str = parts[1]
            author = parts[2]
            message = parts[3] if len(parts) > 3 else ""

            try:
                date = datetime.fromisoformat(date_str.replace(' ', 'T').rsplit(' ', 1)[0])
            except ValueError:
                date_match = re.match(r'(\d{4}-\d{2}-\d{2})', date_str)
                if date_match:
                    date = datetime.strptime(date_match.group(1), '%Y-%m-%d')
                else:
                    date = datetime.now()

            current_commit = CommitInfo(
                hash=commit_hash,
                date=date,
                message=message,
                author=author,
                repo_name=repo_name
            )
            current_files = []
        else:
            if current_commit:
                current_files.append(line)

    if current_commit:
        yield current_commit, current_files


def parse_diff_stats(
    repo_path: Path,
    commit_hash: str,
    filepath: str
) -> Tuple[int, int, List[LineRange]]:
    """
    Parse diff statistics for a specific file in a commit.

    Returns (lines_added, lines_deleted, list of modified line ranges).
    """
    lines_added = 0
    lines_deleted = 0
    line_ranges: List[LineRange] = []

    try:
        args = ["show", "--numstat", "--format=", commit_hash, "--", filepath]
        numstat = run_git_command(repo_path, args).strip()

        for line in numstat.split('\n'):
            if line.strip():
                parts = line.split('\t')
                if len(parts) >= 2:
                    try:
                        lines_added = int(parts[0]) if parts[0] != '-' else 0
                        lines_deleted = int(parts[1]) if parts[1] != '-' else 0
                    except ValueError:
                        pass
                    break

        args = ["show", "--format=", "-U0", commit_hash, "--", filepath]
        diff_output = run_git_command(repo_path, args)

        hunk_pattern = re.compile(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@')

        for match in hunk_pattern.finditer(diff_output):
            old_start = int(match.group(1))
            new_start = int(match.group(3))
            new_count = int(match.group(4)) if match.group(4) else 1

            if new_count > 0:
                line_ranges.append(LineRange(
                    start=new_start,
                    end=new_start + new_count - 1
                ))
            elif old_start > 0:
                line_ranges.append(LineRange(
                    start=old_start,
                    end=old_start
                ))

    except RuntimeError:
        pass

    return lines_added, lines_deleted, line_ranges


def analyze_repository(
    repo_path: Path,
    repo_name: str,
    since: Optional[datetime] = None,
    until: Optional[datetime] = None,
    branch: Optional[str] = None,
    file_pattern: Optional[str] = None
) -> Generator[FileChange, None, None]:
    """
    Analyze a git repository and yield file changes.

    Args:
        repo_path: Path to the repository
        repo_name: Name identifier for the repository
        since: Only include commits after this date
        until: Only include commits before this date
        branch: Branch to analyze (default: current)
        file_pattern: Glob pattern to filter files (e.g., "src/**/*.rs")

    Yields:
        FileChange objects for each file modified in each commit
    """
    if not repo_path.exists():
        raise ValueError(f"Repository path does not exist: {repo_path}")

    if not (repo_path / ".git").exists():
        raise ValueError(f"Not a git repository: {repo_path}")

    for commit, files in parse_git_log(repo_path, repo_name, since, until, branch):
        for filepath in files:
            if not filepath:
                continue

            if file_pattern and not fnmatch(filepath, file_pattern):
                continue

            lines_added, lines_deleted, line_ranges = parse_diff_stats(
                repo_path, commit.hash, filepath
            )

            if not line_ranges and (lines_added > 0 or lines_deleted > 0):
                line_ranges = [LineRange(start=1, end=max(1, lines_added))]

            yield FileChange(
                filepath=filepath,
                lines_added=lines_added,
                lines_deleted=lines_deleted,
                line_ranges_modified=line_ranges,
                commit=commit
            )


def get_repo_info(repo_path: Path) -> dict:
    """Get basic information about a repository."""
    try:
        branch = run_git_command(repo_path, ["rev-parse", "--abbrev-ref", "HEAD"]).strip()
        commit_count = int(run_git_command(repo_path, ["rev-list", "--count", "HEAD"]).strip())
        remote_url = ""
        try:
            remote_url = run_git_command(repo_path, ["remote", "get-url", "origin"]).strip()
        except RuntimeError:
            pass

        return {
            "path": str(repo_path),
            "branch": branch,
            "commit_count": commit_count,
            "remote_url": remote_url
        }
    except RuntimeError as e:
        return {
            "path": str(repo_path),
            "error": str(e)
        }


def count_repo_lines(repo_path: Path) -> dict:
    """
    Count total lines of code in a repository.

    Returns dict with:
        - total_lines: Total lines across all tracked files
        - total_files: Number of tracked files
        - lines_by_extension: Dict mapping file extensions to line counts
    """
    result = {
        "total_lines": 0,
        "total_files": 0,
        "lines_by_extension": {}
    }

    try:
        # Get list of all tracked files
        files_output = run_git_command(repo_path, ["ls-files"])
        files = [f.strip() for f in files_output.split('\n') if f.strip()]

        for filepath in files:
            full_path = repo_path / filepath
            if not full_path.exists() or not full_path.is_file():
                continue

            # Skip binary files
            try:
                with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
                    lines = sum(1 for _ in f)
            except (IOError, OSError):
                continue

            result["total_files"] += 1
            result["total_lines"] += lines

            # Track by extension
            ext = Path(filepath).suffix.lower() or "(no ext)"
            if ext not in result["lines_by_extension"]:
                result["lines_by_extension"][ext] = {"lines": 0, "files": 0}
            result["lines_by_extension"][ext]["lines"] += lines
            result["lines_by_extension"][ext]["files"] += 1

    except RuntimeError:
        pass

    return result
