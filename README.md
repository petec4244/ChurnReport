# Code Churn Analysis Tool

A Git commit visualization tool that analyzes multiple related repositories and produces an interactive HTML dashboard showing code churn patterns.

## Purpose

This tool helps identify:
- Areas of architectural uncertainty
- Code that keeps getting reverted or modified
- Patterns that might indicate ongoing struggles with specific implementations
- Files that are frequently modified across multiple platform repositories

## Features

- **File Churn Heatmap**: Visual grid showing modification frequency over time
- **Line Range Activity**: Drill-down to see which specific line ranges are being modified
- **Cross-Platform Comparison**: Compare the same files across different repositories
- **Timeline Sparklines**: Quick visual of modification patterns
- **Hotspot Table**: Sortable list of high-churn areas ranked by churn score

## Installation

Python 3.10+ is required. No external dependencies needed.

```bash
cd churn-report
```

## Usage

### Basic Usage

Analyze the default HiWave repositories (located in sibling directories):

```bash
python analyze.py --output ./reports/
```

### Custom Repository Paths

```bash
python analyze.py \
  --macos ~/code/hiwave-macos \
  --linux ~/code/hiwave-linux \
  --windows ~/code/hiwave-windows \
  --output ./churn-reports/
```

### With Filters

```bash
# Filter by date range
python analyze.py \
  --since 2024-06-01 \
  --until 2024-12-31 \
  --output ./reports/

# Filter by file pattern
python analyze.py \
  --file-pattern "src/**/*.rs" \
  --output ./reports/

# Analyze a specific branch
python analyze.py \
  --branch main \
  --output ./reports/
```

### Watch Mode

Automatically regenerate reports at intervals:

```bash
# Regenerate every 30 minutes
python analyze.py --output ./reports/ --watch 30
```

### Verbose Output

```bash
python analyze.py --output ./reports/ --verbose
```

### List Output

Output specific file lists for further processing:

```bash
# Output high churn files with detailed info
python analyze.py --output ./reports/ --list-high-churn --list-detailed

# Output all available lists
python analyze.py --output ./reports/ --list-all --list-detailed

# Output specific lists with custom limit
python analyze.py --output ./reports/ \
  --list-cross-platform \
  --list-divergent \
  --list-limit 100 \
  --list-detailed
```

## Command Line Options

| Option | Description | Default |
|--------|-------------|---------|
| `--macos PATH` | Path to macOS repository | `../hiwave-macos` |
| `--linux PATH` | Path to Linux repository | `../hiwave-linux` |
| `--windows PATH` | Path to Windows repository | `../hiwave-windows` |
| `--output PATH` | Output directory for reports | `./reports` |
| `--since DATE` | Only include commits after this date (YYYY-MM-DD) | None |
| `--until DATE` | Only include commits before this date (YYYY-MM-DD) | None |
| `--file-pattern PATTERN` | Glob pattern to filter files | None |
| `--bucket-size N` | Line range bucket size in lines | 50 |
| `--branch NAME` | Branch to analyze | Current branch |
| `--watch MINUTES` | Watch mode interval | None |
| `--verbose, -v` | Enable verbose output | False |

### List Output Options

| Option | Description | Default |
|--------|-------------|---------|
| `--list-single-touch` | Output files modified only once (stable code) | False |
| `--list-high-churn` | Output files with highest churn scores | False |
| `--list-hotspots` | Output line ranges with most modifications | False |
| `--list-cross-platform` | Output files modified across multiple repos | False |
| `--list-divergent` | Output files with divergent modification patterns | False |
| `--list-all` | Output all available lists | False |
| `--list-limit N` | Maximum items per list (0 = unlimited) | 50 |
| `--list-detailed` | Include scores, repos in output | False |

## Output Files

The tool generates the following output files:

### Core Reports

1. **dashboard.html** - Interactive HTML dashboard with embedded visualizations
   - No external dependencies required
   - Uses Chart.js (loaded from CDN)
   - Fully interactive with filtering and drill-down

2. **churn_data.json** - Raw analysis data in JSON format
   - Complete file churn statistics
   - Line range touch counts by repository
   - Commit information

3. **report.md** - Markdown summary report
   - Top 10 highest-churn files
   - Top 10 highest-churn line ranges
   - Cross-repository file analysis
   - Recommendations

### Optional List Files (when using --list-* options)

| File | Description |
|------|-------------|
| `single_touch_files.txt` | Files modified only once |
| `high_churn_files.txt` | Files with highest churn scores |
| `line_range_hotspots.txt` | Most frequently modified line ranges |
| `cross_platform_files.txt` | Files modified across multiple repos |
| `divergent_files.txt` | Files with divergent modification patterns |

## Understanding Churn Score

The **churn score** is calculated as:

```
churn_score = total_modifications * repos_affected
```

This means files that are frequently modified across multiple repositories will have higher scores, helping identify code that may need architectural review.

## Automation

### GitHub Actions

The repository includes a GitHub Actions workflow that runs weekly and commits reports to the `churn-reports` branch. See `.github/workflows/churn-report.yml`.

### Git Hook

Add to `.git/hooks/post-commit`:

```bash
#!/bin/bash
cd /path/to/churn-report
python analyze.py --output ./reports/ --since "$(date -d '7 days ago' +%Y-%m-%d)"
```

### Cron Job

```bash
# Run every Sunday at midnight
0 0 * * 0 cd /path/to/churn-report && python analyze.py --output ./reports/
```

## Project Structure

```
churn-report/
├── analyze.py          # Main CLI entry point
├── data_model.py       # Data structures for churn analysis
├── git_parser.py       # Git repository parsing
├── html_generator.py   # HTML dashboard generation
├── report_generator.py # JSON and Markdown report generation
├── README.md           # This file
└── reports/            # Generated reports (gitignored except latest)
```

## License

MIT License
