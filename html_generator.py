"""HTML dashboard generator with embedded Chart.js."""
import json
from datetime import datetime
from typing import Dict, List
from data_model import ChurnAnalysis


CHART_JS_CDN = "https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"


def _format_number(n: int) -> str:
    """Format a number with commas for readability."""
    return f"{n:,}"


def _generate_repo_stats_html(analysis: ChurnAnalysis) -> str:
    """Generate HTML for repository statistics cards."""
    cards = []
    total_lines = sum(s.total_lines for s in analysis.repo_stats.values())

    for repo_name in analysis.repos:
        stats = analysis.repo_stats.get(repo_name)
        if not stats:
            continue

        # Determine CSS class for coloring
        css_class = ""
        if "macos" in repo_name.lower():
            css_class = "macos"
        elif "linux" in repo_name.lower():
            css_class = "linux"
        elif "windows" in repo_name.lower():
            css_class = "windows"

        # Get top extensions by line count
        top_exts = sorted(
            stats.lines_by_extension.items(),
            key=lambda x: x[1]["lines"],
            reverse=True
        )[:3]
        top_exts_str = ", ".join(f"{ext} ({_format_number(data['lines'])})" for ext, data in top_exts)

        card = f'''
        <div class="repo-stat-card {css_class}">
            <h4>{repo_name}</h4>
            <div class="stat-row">
                <span class="stat-label">Total Lines</span>
                <span class="stat-value">{_format_number(stats.total_lines)}</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">Total Files</span>
                <span class="stat-value">{_format_number(stats.total_files)}</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">Commits</span>
                <span class="stat-value">{_format_number(stats.commit_count)}</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">Branch</span>
                <span class="stat-value">{stats.branch}</span>
            </div>
            <div class="stat-row">
                <span class="stat-label">Top Extensions</span>
                <span class="stat-value" style="font-size: 0.8em;">{top_exts_str}</span>
            </div>
        </div>'''
        cards.append(card)

    return f'''
    <div class="section">
        <h2>Repository Statistics</h2>
        <p style="color: var(--text-secondary); margin-bottom: 15px;">Total across all repos: {_format_number(total_lines)} lines</p>
        <div class="repo-stats-grid">
            {''.join(cards)}
        </div>
    </div>'''


def generate_dashboard(analysis: ChurnAnalysis, output_path: str) -> None:
    """Generate the interactive HTML dashboard."""

    data_json = json.dumps(analysis.to_dict(), default=str)
    all_weeks = analysis.get_all_weeks()
    top_files = analysis.get_top_churn_files(50)
    repo_stats_html = _generate_repo_stats_html(analysis)

    heatmap_data = []
    for file_data in top_files:
        row = {
            "filepath": file_data.filepath,
            "churn_score": file_data.churn_score,
            "repos": list(file_data.repos_modified_in),
            "weeks": {}
        }
        for week in all_weeks:
            row["weeks"][week] = file_data.modifications_by_week.get(week, 0)
        heatmap_data.append(row)

    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Code Churn Analysis Dashboard</title>
    <script src="{CHART_JS_CDN}"></script>
    <style>
        :root {{
            --bg-primary: #1a1a2e;
            --bg-secondary: #16213e;
            --bg-card: #0f3460;
            --text-primary: #eee;
            --text-secondary: #aaa;
            --accent: #e94560;
            --accent-secondary: #0f3460;
            --border: #333;
            --repo-macos: #007AFF;
            --repo-linux: #FCC624;
            --repo-windows: #00A4EF;
        }}
        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            line-height: 1.6;
        }}
        .container {{
            max-width: 1600px;
            margin: 0 auto;
            padding: 20px;
        }}
        header {{
            text-align: center;
            padding: 30px 0;
            border-bottom: 1px solid var(--border);
            margin-bottom: 30px;
        }}
        header h1 {{
            font-size: 2.5em;
            margin-bottom: 10px;
            color: var(--accent);
        }}
        header p {{
            color: var(--text-secondary);
        }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        .stat-card {{
            background: var(--bg-card);
            padding: 20px;
            border-radius: 10px;
            text-align: center;
        }}
        .stat-card h3 {{
            font-size: 2em;
            color: var(--accent);
        }}
        .stat-card p {{
            color: var(--text-secondary);
            font-size: 0.9em;
        }}
        .section {{
            background: var(--bg-secondary);
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 30px;
        }}
        .section h2 {{
            margin-bottom: 20px;
            color: var(--text-primary);
            border-bottom: 2px solid var(--accent);
            padding-bottom: 10px;
        }}
        .filters {{
            display: flex;
            gap: 15px;
            flex-wrap: wrap;
            margin-bottom: 20px;
        }}
        .filter-group {{
            display: flex;
            flex-direction: column;
            gap: 5px;
        }}
        .filter-group label {{
            font-size: 0.85em;
            color: var(--text-secondary);
        }}
        .filter-group input, .filter-group select {{
            padding: 8px 12px;
            border: 1px solid var(--border);
            border-radius: 5px;
            background: var(--bg-primary);
            color: var(--text-primary);
        }}
        .heatmap-container {{
            overflow-x: auto;
        }}
        .heatmap {{
            display: grid;
            gap: 2px;
            min-width: 800px;
        }}
        .heatmap-row {{
            display: flex;
            gap: 2px;
            align-items: center;
        }}
        .heatmap-label {{
            width: 300px;
            min-width: 300px;
            padding: 5px 10px;
            font-size: 0.8em;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            cursor: pointer;
        }}
        .heatmap-label:hover {{
            color: var(--accent);
        }}
        .heatmap-cell {{
            width: 30px;
            height: 25px;
            border-radius: 3px;
            cursor: pointer;
            transition: transform 0.1s;
        }}
        .heatmap-cell:hover {{
            transform: scale(1.2);
            z-index: 10;
        }}
        .chart-container {{
            position: relative;
            height: 400px;
            margin-bottom: 20px;
        }}
        .hotspot-table {{
            width: 100%;
            border-collapse: collapse;
        }}
        .hotspot-table th, .hotspot-table td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid var(--border);
        }}
        .hotspot-table th {{
            background: var(--bg-card);
            cursor: pointer;
        }}
        .hotspot-table th:hover {{
            background: var(--accent-secondary);
        }}
        .hotspot-table tr:hover {{
            background: var(--bg-card);
        }}
        .repo-badge {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 10px;
            font-size: 0.75em;
            margin-right: 5px;
        }}
        .repo-macos {{ background: var(--repo-macos); }}
        .repo-linux {{ background: var(--repo-linux); color: #000; }}
        .repo-windows {{ background: var(--repo-windows); }}
        .sparkline {{
            display: inline-block;
            height: 20px;
            vertical-align: middle;
        }}
        .detail-panel {{
            display: none;
            background: var(--bg-card);
            border-radius: 10px;
            padding: 20px;
            margin-top: 20px;
        }}
        .detail-panel.active {{
            display: block;
        }}
        .detail-panel h3 {{
            margin-bottom: 15px;
            word-break: break-all;
        }}
        .cross-repo-grid {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 20px;
        }}
        .cross-repo-card {{
            background: var(--bg-primary);
            padding: 15px;
            border-radius: 8px;
        }}
        .cross-repo-card h4 {{
            margin-bottom: 10px;
            color: var(--text-secondary);
        }}
        .tooltip {{
            position: absolute;
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 5px;
            padding: 10px;
            font-size: 0.85em;
            z-index: 1000;
            pointer-events: none;
            max-width: 300px;
        }}
        .hidden {{ display: none; }}
        .repo-stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        .repo-stat-card {{
            background: var(--bg-card);
            padding: 20px;
            border-radius: 10px;
            border-left: 4px solid var(--accent);
        }}
        .repo-stat-card.macos {{ border-left-color: var(--repo-macos); }}
        .repo-stat-card.linux {{ border-left-color: var(--repo-linux); }}
        .repo-stat-card.windows {{ border-left-color: var(--repo-windows); }}
        .repo-stat-card h4 {{
            margin-bottom: 15px;
            font-size: 1.2em;
        }}
        .repo-stat-card .stat-row {{
            display: flex;
            justify-content: space-between;
            padding: 5px 0;
            border-bottom: 1px solid var(--border);
        }}
        .repo-stat-card .stat-row:last-child {{
            border-bottom: none;
        }}
        .repo-stat-card .stat-label {{
            color: var(--text-secondary);
        }}
        .repo-stat-card .stat-value {{
            font-weight: bold;
            color: var(--text-primary);
        }}
        @media (max-width: 768px) {{
            .cross-repo-grid {{ grid-template-columns: 1fr; }}
            .filters {{ flex-direction: column; }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>Code Churn Analysis</h1>
            <p>Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Repositories: {', '.join(analysis.repos)}</p>
        </header>

        <div class="stats-grid">
            <div class="stat-card">
                <h3 id="stat-files">{len(analysis.file_churn)}</h3>
                <p>Files Analyzed</p>
            </div>
            <div class="stat-card">
                <h3 id="stat-commits">{sum(len(d.commits) for d in analysis.file_churn.values())}</h3>
                <p>Total Commits</p>
            </div>
            <div class="stat-card">
                <h3 id="stat-crossrepo">{len(analysis.get_cross_repo_files())}</h3>
                <p>Cross-Repo Files</p>
            </div>
            <div class="stat-card">
                <h3 id="stat-repos">{len(analysis.repos)}</h3>
                <p>Repositories</p>
            </div>
        </div>

        {repo_stats_html}

        <div class="section">
            <h2>Filters</h2>
            <div class="filters">
                <div class="filter-group">
                    <label for="filter-repo">Repository</label>
                    <select id="filter-repo">
                        <option value="all">All Repositories</option>
                        {''.join(f'<option value="{repo}">{repo}</option>' for repo in analysis.repos)}
                    </select>
                </div>
                <div class="filter-group">
                    <label for="filter-path">File Path Pattern</label>
                    <input type="text" id="filter-path" placeholder="e.g., src/*.rs">
                </div>
                <div class="filter-group">
                    <label for="filter-min-churn">Min Churn Score</label>
                    <input type="number" id="filter-min-churn" value="0" min="0">
                </div>
            </div>
        </div>

        <div class="section">
            <h2>File Churn Heatmap</h2>
            <p style="color: var(--text-secondary); margin-bottom: 15px;">Click on a file to see detailed line range analysis</p>
            <div class="heatmap-container">
                <div class="heatmap" id="heatmap"></div>
            </div>
        </div>

        <div class="detail-panel" id="detail-panel">
            <h3 id="detail-filename"></h3>
            <div class="cross-repo-grid">
                <div class="cross-repo-card">
                    <h4>Line Range Activity</h4>
                    <div class="chart-container" style="height: 300px;">
                        <canvas id="line-range-chart"></canvas>
                    </div>
                </div>
                <div class="cross-repo-card">
                    <h4>Modification Timeline</h4>
                    <div class="chart-container" style="height: 300px;">
                        <canvas id="timeline-chart"></canvas>
                    </div>
                </div>
                <div class="cross-repo-card">
                    <h4>Repository Distribution</h4>
                    <div class="chart-container" style="height: 300px;">
                        <canvas id="repo-dist-chart"></canvas>
                    </div>
                </div>
            </div>
            <h4 style="margin-top: 20px;">Recent Commits</h4>
            <div id="commit-list" style="max-height: 200px; overflow-y: auto;"></div>
        </div>

        <div class="section">
            <h2>Hotspot Table</h2>
            <table class="hotspot-table" id="hotspot-table">
                <thead>
                    <tr>
                        <th data-sort="filepath">File Path</th>
                        <th data-sort="churn_score">Churn Score</th>
                        <th data-sort="total_modifications">Modifications</th>
                        <th data-sort="repos">Repos</th>
                        <th>Timeline</th>
                    </tr>
                </thead>
                <tbody id="hotspot-tbody"></tbody>
            </table>
        </div>

        <div class="section">
            <h2>Cross-Platform Comparison</h2>
            <p style="color: var(--text-secondary); margin-bottom: 15px;">Files modified across multiple repositories</p>
            <div class="chart-container" style="height: 500px;">
                <canvas id="cross-platform-chart"></canvas>
            </div>
        </div>
    </div>

    <div class="tooltip hidden" id="tooltip"></div>

    <script>
        const analysisData = {data_json};
        const heatmapData = {json.dumps(heatmap_data)};
        const allWeeks = {json.dumps(all_weeks)};

        const repoColors = {{
            'macos': 'rgba(0, 122, 255, 0.8)',
            'linux': 'rgba(252, 198, 36, 0.8)',
            'windows': 'rgba(0, 164, 239, 0.8)',
            'hiwave-macos': 'rgba(0, 122, 255, 0.8)',
            'hiwave-linux': 'rgba(252, 198, 36, 0.8)',
            'hiwave-windows': 'rgba(0, 164, 239, 0.8)'
        }};

        function getRepoColor(repo) {{
            return repoColors[repo] || 'rgba(233, 69, 96, 0.8)';
        }}

        function getHeatmapColor(value, max) {{
            if (value === 0) return 'rgba(255, 255, 255, 0.05)';
            const intensity = Math.min(value / max, 1);
            const r = Math.round(233 * intensity + 30 * (1 - intensity));
            const g = Math.round(69 * intensity + 30 * (1 - intensity));
            const b = Math.round(96 * intensity + 60 * (1 - intensity));
            return `rgba(${{r}}, ${{g}}, ${{b}}, ${{0.3 + intensity * 0.7}})`;
        }}

        let lineRangeChart = null;
        let timelineChart = null;
        let repoDistChart = null;
        let crossPlatformChart = null;

        function renderHeatmap() {{
            const container = document.getElementById('heatmap');
            container.innerHTML = '';

            const maxValue = Math.max(...heatmapData.flatMap(d => Object.values(d.weeks)));

            // Header row
            const headerRow = document.createElement('div');
            headerRow.className = 'heatmap-row';
            headerRow.innerHTML = '<div class="heatmap-label" style="font-weight: bold;">File</div>';
            allWeeks.forEach(week => {{
                const cell = document.createElement('div');
                cell.className = 'heatmap-cell';
                cell.style.background = 'transparent';
                cell.style.fontSize = '0.6em';
                cell.style.width = '30px';
                cell.style.transform = 'rotate(-45deg)';
                cell.textContent = week.split('-W')[1];
                headerRow.appendChild(cell);
            }});
            container.appendChild(headerRow);

            // Data rows
            heatmapData.forEach(file => {{
                const row = document.createElement('div');
                row.className = 'heatmap-row';

                const label = document.createElement('div');
                label.className = 'heatmap-label';
                label.textContent = file.filepath;
                label.title = file.filepath;
                label.onclick = () => showFileDetail(file.filepath);
                row.appendChild(label);

                allWeeks.forEach(week => {{
                    const value = file.weeks[week] || 0;
                    const cell = document.createElement('div');
                    cell.className = 'heatmap-cell';
                    cell.style.background = getHeatmapColor(value, maxValue);
                    cell.title = `${{week}}: ${{value}} modifications`;
                    cell.onclick = () => showFileDetail(file.filepath);
                    row.appendChild(cell);
                }});

                container.appendChild(row);
            }});
        }}

        function showFileDetail(filepath) {{
            const fileData = analysisData.file_churn[filepath];
            if (!fileData) return;

            document.getElementById('detail-panel').classList.add('active');
            document.getElementById('detail-filename').textContent = filepath;

            // Line range chart
            const ctx1 = document.getElementById('line-range-chart').getContext('2d');
            if (lineRangeChart) lineRangeChart.destroy();

            const ranges = Object.keys(fileData.line_range_touches).sort((a, b) => {{
                return parseInt(a.split('-')[0]) - parseInt(b.split('-')[0]);
            }});

            const datasets = analysisData.repos.map(repo => ({{
                label: repo,
                data: ranges.map(r => fileData.line_range_touches[r]?.[repo] || 0),
                backgroundColor: getRepoColor(repo)
            }}));

            lineRangeChart = new Chart(ctx1, {{
                type: 'bar',
                data: {{ labels: ranges, datasets }},
                options: {{
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {{
                        x: {{ stacked: true, grid: {{ color: 'rgba(255,255,255,0.1)' }} }},
                        y: {{ stacked: true, grid: {{ color: 'rgba(255,255,255,0.1)' }} }}
                    }},
                    plugins: {{ legend: {{ labels: {{ color: '#eee' }} }} }}
                }}
            }});

            // Timeline chart
            const ctx2 = document.getElementById('timeline-chart').getContext('2d');
            if (timelineChart) timelineChart.destroy();

            const weeklyData = {{}};
            analysisData.repos.forEach(repo => {{ weeklyData[repo] = {{}}; }});

            fileData.commits.forEach(commit => {{
                const week = commit.date.substring(0, 10);
                if (!weeklyData[commit.repo_name][week]) weeklyData[commit.repo_name][week] = 0;
                weeklyData[commit.repo_name][week]++;
            }});

            const allDates = [...new Set(fileData.modification_dates.map(d => d.substring(0, 10)))].sort();

            timelineChart = new Chart(ctx2, {{
                type: 'line',
                data: {{
                    labels: allDates,
                    datasets: analysisData.repos.map(repo => ({{
                        label: repo,
                        data: allDates.map(d => weeklyData[repo][d] || 0),
                        borderColor: getRepoColor(repo),
                        tension: 0.3,
                        fill: false
                    }}))
                }},
                options: {{
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {{
                        x: {{ grid: {{ color: 'rgba(255,255,255,0.1)' }} }},
                        y: {{ grid: {{ color: 'rgba(255,255,255,0.1)' }} }}
                    }},
                    plugins: {{ legend: {{ labels: {{ color: '#eee' }} }} }}
                }}
            }});

            // Repo distribution chart
            const ctx3 = document.getElementById('repo-dist-chart').getContext('2d');
            if (repoDistChart) repoDistChart.destroy();

            const repoCommitCounts = {{}};
            fileData.commits.forEach(c => {{
                repoCommitCounts[c.repo_name] = (repoCommitCounts[c.repo_name] || 0) + 1;
            }});

            repoDistChart = new Chart(ctx3, {{
                type: 'doughnut',
                data: {{
                    labels: Object.keys(repoCommitCounts),
                    datasets: [{{
                        data: Object.values(repoCommitCounts),
                        backgroundColor: Object.keys(repoCommitCounts).map(r => getRepoColor(r))
                    }}]
                }},
                options: {{
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {{ legend: {{ labels: {{ color: '#eee' }} }} }}
                }}
            }});

            // Commit list
            const commitList = document.getElementById('commit-list');
            commitList.innerHTML = fileData.commits.slice(0, 20).map(c => `
                <div style="padding: 8px; border-bottom: 1px solid var(--border);">
                    <span class="repo-badge repo-${{c.repo_name.replace('hiwave-', '')}}">${{c.repo_name}}</span>
                    <strong>${{c.hash.substring(0, 7)}}</strong> - ${{c.message.substring(0, 60)}}
                    <br><small style="color: var(--text-secondary);">${{c.date.substring(0, 10)}} by ${{c.author}}</small>
                </div>
            `).join('');

            document.getElementById('detail-panel').scrollIntoView({{ behavior: 'smooth' }});
        }}

        function renderHotspotTable() {{
            const tbody = document.getElementById('hotspot-tbody');
            const files = Object.values(analysisData.file_churn)
                .sort((a, b) => b.churn_score - a.churn_score)
                .slice(0, 50);

            tbody.innerHTML = files.map(f => `
                <tr onclick="showFileDetail('${{f.filepath}}')" style="cursor: pointer;">
                    <td style="max-width: 400px; overflow: hidden; text-overflow: ellipsis;">${{f.filepath}}</td>
                    <td>${{f.churn_score.toFixed(0)}}</td>
                    <td>${{f.total_modifications}}</td>
                    <td>${{f.repos_modified_in.map(r => `<span class="repo-badge repo-${{r.replace('hiwave-', '')}}">${{r}}</span>`).join('')}}</td>
                    <td><canvas class="sparkline" data-values="${{JSON.stringify(Object.values(f.modifications_by_week))}}" width="100" height="20"></canvas></td>
                </tr>
            `).join('');

            // Render sparklines
            document.querySelectorAll('.sparkline').forEach(canvas => {{
                const ctx = canvas.getContext('2d');
                const values = JSON.parse(canvas.dataset.values);
                if (values.length === 0) return;

                const max = Math.max(...values, 1);
                const width = canvas.width;
                const height = canvas.height;
                const step = width / (values.length - 1 || 1);

                ctx.strokeStyle = 'rgba(233, 69, 96, 0.8)';
                ctx.lineWidth = 1.5;
                ctx.beginPath();
                values.forEach((v, i) => {{
                    const x = i * step;
                    const y = height - (v / max) * height;
                    if (i === 0) ctx.moveTo(x, y);
                    else ctx.lineTo(x, y);
                }});
                ctx.stroke();
            }});
        }}

        function renderCrossPlatformChart() {{
            const crossRepoFiles = Object.values(analysisData.file_churn)
                .filter(f => f.repos_modified_in.length > 1)
                .sort((a, b) => b.churn_score - a.churn_score)
                .slice(0, 15);

            const ctx = document.getElementById('cross-platform-chart').getContext('2d');

            crossPlatformChart = new Chart(ctx, {{
                type: 'bar',
                data: {{
                    labels: crossRepoFiles.map(f => f.filepath.split('/').pop()),
                    datasets: analysisData.repos.map(repo => ({{
                        label: repo,
                        data: crossRepoFiles.map(f => {{
                            const commits = f.commits.filter(c => c.repo_name === repo);
                            return commits.length;
                        }}),
                        backgroundColor: getRepoColor(repo)
                    }}))
                }},
                options: {{
                    responsive: true,
                    maintainAspectRatio: false,
                    indexAxis: 'y',
                    scales: {{
                        x: {{ stacked: true, grid: {{ color: 'rgba(255,255,255,0.1)' }} }},
                        y: {{ stacked: true, grid: {{ color: 'rgba(255,255,255,0.1)' }} }}
                    }},
                    plugins: {{
                        legend: {{ labels: {{ color: '#eee' }} }},
                        tooltip: {{
                            callbacks: {{
                                title: (items) => crossRepoFiles[items[0].dataIndex].filepath
                            }}
                        }}
                    }}
                }}
            }});
        }}

        // Filtering
        function applyFilters() {{
            const repo = document.getElementById('filter-repo').value;
            const pathPattern = document.getElementById('filter-path').value.toLowerCase();
            const minChurn = parseInt(document.getElementById('filter-min-churn').value) || 0;

            const rows = document.querySelectorAll('#hotspot-tbody tr');
            rows.forEach(row => {{
                const filepath = row.cells[0].textContent.toLowerCase();
                const churnScore = parseFloat(row.cells[1].textContent);
                const repos = row.cells[3].textContent.toLowerCase();

                let visible = true;
                if (repo !== 'all' && !repos.includes(repo)) visible = false;
                if (pathPattern && !filepath.includes(pathPattern)) visible = false;
                if (churnScore < minChurn) visible = false;

                row.style.display = visible ? '' : 'none';
            }});
        }}

        document.getElementById('filter-repo').addEventListener('change', applyFilters);
        document.getElementById('filter-path').addEventListener('input', applyFilters);
        document.getElementById('filter-min-churn').addEventListener('input', applyFilters);

        // Table sorting
        document.querySelectorAll('#hotspot-table th[data-sort]').forEach(th => {{
            th.addEventListener('click', () => {{
                const key = th.dataset.sort;
                const tbody = document.getElementById('hotspot-tbody');
                const rows = Array.from(tbody.querySelectorAll('tr'));

                rows.sort((a, b) => {{
                    let aVal, bVal;
                    switch(key) {{
                        case 'filepath':
                            aVal = a.cells[0].textContent;
                            bVal = b.cells[0].textContent;
                            return aVal.localeCompare(bVal);
                        case 'churn_score':
                            aVal = parseFloat(a.cells[1].textContent);
                            bVal = parseFloat(b.cells[1].textContent);
                            return bVal - aVal;
                        case 'total_modifications':
                            aVal = parseInt(a.cells[2].textContent);
                            bVal = parseInt(b.cells[2].textContent);
                            return bVal - aVal;
                        case 'repos':
                            aVal = a.cells[3].querySelectorAll('.repo-badge').length;
                            bVal = b.cells[3].querySelectorAll('.repo-badge').length;
                            return bVal - aVal;
                    }}
                }});

                rows.forEach(row => tbody.appendChild(row));
            }});
        }});

        // Initialize
        renderHeatmap();
        renderHotspotTable();
        renderCrossPlatformChart();
    </script>
</body>
</html>'''

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)
