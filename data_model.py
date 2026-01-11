"""Data models for code churn analysis."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Set
from collections import defaultdict
import json


@dataclass
class LineRange:
    """Represents a range of lines (bucket) in a file."""
    start: int
    end: int

    def __hash__(self) -> int:
        return hash((self.start, self.end))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, LineRange):
            return False
        return self.start == other.start and self.end == other.end

    def to_dict(self) -> Dict:
        return {"start": self.start, "end": self.end}


@dataclass
class CommitInfo:
    """Information about a single commit."""
    hash: str
    date: datetime
    message: str
    author: str
    repo_name: str

    def to_dict(self) -> Dict:
        return {
            "hash": self.hash,
            "date": self.date.isoformat(),
            "message": self.message,
            "author": self.author,
            "repo_name": self.repo_name
        }


@dataclass
class FileChange:
    """Represents changes to a file in a commit."""
    filepath: str
    lines_added: int
    lines_deleted: int
    line_ranges_modified: List[LineRange]
    commit: CommitInfo

    def to_dict(self) -> Dict:
        return {
            "filepath": self.filepath,
            "lines_added": self.lines_added,
            "lines_deleted": self.lines_deleted,
            "line_ranges_modified": [r.to_dict() for r in self.line_ranges_modified],
            "commit": self.commit.to_dict()
        }


@dataclass
class FileChurnData:
    """Aggregated churn data for a single file."""
    filepath: str
    total_modifications: int = 0
    total_lines_added: int = 0
    total_lines_deleted: int = 0
    repos_modified_in: Set[str] = field(default_factory=set)
    modifications_by_week: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    line_range_touches: Dict[str, Dict[str, int]] = field(default_factory=lambda: defaultdict(lambda: defaultdict(int)))
    commits: List[CommitInfo] = field(default_factory=list)
    modification_dates: List[datetime] = field(default_factory=list)

    def add_change(self, change: FileChange, bucket_size: int = 50) -> None:
        """Add a file change to this churn data."""
        self.total_modifications += 1
        self.total_lines_added += change.lines_added
        self.total_lines_deleted += change.lines_deleted
        self.repos_modified_in.add(change.commit.repo_name)

        week_key = change.commit.date.strftime("%Y-W%W")
        self.modifications_by_week[week_key] += 1

        for line_range in change.line_ranges_modified:
            bucket_start = (line_range.start // bucket_size) * bucket_size
            bucket_end = bucket_start + bucket_size
            bucket_key = f"{bucket_start}-{bucket_end}"
            self.line_range_touches[bucket_key][change.commit.repo_name] += 1

        self.commits.append(change.commit)
        self.modification_dates.append(change.commit.date)

    @property
    def churn_score(self) -> float:
        """Calculate churn score: touches * repos_affected."""
        return self.total_modifications * len(self.repos_modified_in)

    def to_dict(self) -> Dict:
        return {
            "filepath": self.filepath,
            "total_modifications": self.total_modifications,
            "total_lines_added": self.total_lines_added,
            "total_lines_deleted": self.total_lines_deleted,
            "repos_modified_in": list(self.repos_modified_in),
            "modifications_by_week": dict(self.modifications_by_week),
            "line_range_touches": {k: dict(v) for k, v in self.line_range_touches.items()},
            "commits": [c.to_dict() for c in self.commits],
            "modification_dates": [d.isoformat() for d in self.modification_dates],
            "churn_score": self.churn_score
        }


@dataclass
class RepoStats:
    """Statistics for a single repository."""
    name: str
    total_lines: int = 0
    total_files: int = 0
    commit_count: int = 0
    branch: str = ""
    lines_by_extension: Dict[str, Dict[str, int]] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "total_lines": self.total_lines,
            "total_files": self.total_files,
            "commit_count": self.commit_count,
            "branch": self.branch,
            "lines_by_extension": self.lines_by_extension
        }


@dataclass
class ChurnAnalysis:
    """Complete churn analysis results."""
    repos: List[str]
    date_range_start: Optional[datetime]
    date_range_end: Optional[datetime]
    bucket_size: int
    file_churn: Dict[str, FileChurnData] = field(default_factory=dict)
    repo_stats: Dict[str, RepoStats] = field(default_factory=dict)

    def add_file_change(self, change: FileChange) -> None:
        """Add a file change to the analysis."""
        if change.filepath not in self.file_churn:
            self.file_churn[change.filepath] = FileChurnData(filepath=change.filepath)
        self.file_churn[change.filepath].add_change(change, self.bucket_size)

    def get_top_churn_files(self, n: int = 10) -> List[FileChurnData]:
        """Get the top N files by churn score."""
        return sorted(
            self.file_churn.values(),
            key=lambda x: x.churn_score,
            reverse=True
        )[:n]

    def get_top_churn_line_ranges(self, n: int = 10) -> List[Dict]:
        """Get the top N line ranges by touch count."""
        all_ranges = []
        for filepath, data in self.file_churn.items():
            for range_key, repo_touches in data.line_range_touches.items():
                total_touches = sum(repo_touches.values())
                all_ranges.append({
                    "filepath": filepath,
                    "range": range_key,
                    "total_touches": total_touches,
                    "repo_touches": dict(repo_touches),
                    "repos_count": len(repo_touches)
                })
        return sorted(all_ranges, key=lambda x: x["total_touches"], reverse=True)[:n]

    def get_cross_repo_files(self) -> List[FileChurnData]:
        """Get files that exist in multiple repos with modifications."""
        return [
            data for data in self.file_churn.values()
            if len(data.repos_modified_in) > 1
        ]

    def get_all_weeks(self) -> List[str]:
        """Get all week keys across all files, sorted."""
        weeks = set()
        for data in self.file_churn.values():
            weeks.update(data.modifications_by_week.keys())
        return sorted(weeks)

    def to_dict(self) -> Dict:
        return {
            "repos": self.repos,
            "date_range_start": self.date_range_start.isoformat() if self.date_range_start else None,
            "date_range_end": self.date_range_end.isoformat() if self.date_range_end else None,
            "bucket_size": self.bucket_size,
            "file_churn": {k: v.to_dict() for k, v in self.file_churn.items()},
            "repo_stats": {k: v.to_dict() for k, v in self.repo_stats.items()},
            "summary": {
                "total_files": len(self.file_churn),
                "total_commits": sum(len(d.commits) for d in self.file_churn.values()),
                "cross_repo_files": len(self.get_cross_repo_files()),
                "total_lines_all_repos": sum(s.total_lines for s in self.repo_stats.values())
            }
        }

    def to_json(self, indent: int = 2) -> str:
        """Export analysis to JSON string."""
        return json.dumps(self.to_dict(), indent=indent, default=str)
