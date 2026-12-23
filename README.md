# HealthWise – Smart Community Health Analyzer

A modern, privacy-first community health survey, statistical analysis, and data visualization web platform built **100% with Python, Flask, SQLite, Pandas, Matplotlib, HTML5, and CSS3** (zero JavaScript).

## Project Structure

```text
maths project/
├── app.py                  # Flask routes, validation, CSV export & app entry point
├── database.py             # SQLite schema, parameterized queries & sample demo seeder
├── analysis.py             # Pandas analytics, CLT, SciPy hypothesis tests & Matplotlib charts
├── report_pdf.py           # FPDF2 multi-page Community Health PDF generator
├── requirements.txt        # Python dependencies
├── data/                   # SQLite database (healthwise.db) & generated PDF reports
├── static/
│   ├── css/style.css       # Glassmorphism blue/cyan/white CSS3 theme
│   ├── images/logo.svg     # Brand SVG icon
│   └── charts/             # Auto-generated Matplotlib PNG charts
└── templates/              # Pure HTML5 Jinja2 templates (No JavaScript)
    ├── base.html
    ├── index.html
    ├── survey.html
    ├── dashboard.html
    ├── statistics.html
    ├── report.html
    ├── tips.html
    ├── about.html
    ├── admin.html
    └── error.html
```

## How to Run in VS Code (Step-by-Step)

1. **Open the Project Folder in VS Code**
   - Open VS Code -> **File** -> **Open Folder...** -> select `c:\Users\hi\Desktop\maths project`.

2. **Open the Integrated Terminal**
   - Press ``Ctrl + ` `` (or **Terminal** -> **New Terminal**).

3. **Activate the Virtual Environment (`.venv`)**
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
   *(If PowerShell blocks script execution, run `.\.venv\Scripts\python.exe` directly in the steps below, or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.)*

4. **Install Required Libraries**
   ```powershell
   pip install -r requirements.txt
   ```
   *(Or without activating: `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`)*

5. **Run the Flask Server**
   ```powershell
   python app.py
   ```
   *(Or `.\.venv\Scripts\python.exe app.py`)*

6. **Open in Your Browser**
   - Visit **http://127.0.0.1:5000** in Chrome, Edge, or Firefox.

## Key Features

- **Anonymous Health Survey (`/survey`)**: Zero-PII form (no names, phones, emails, or diagnoses) with server-side validation.
- **Analytics Dashboard (`/dashboard`)**: Live KPIs, age-group comparisons, filters (All / Live Only / Sample Demo Only), and 5 Matplotlib charts that regenerate on every submission.
- **Statistical Analysis (`/statistics`)**: Mean, Median, Mode, Standard Deviation, Empirical & Conditional Probabilities, Central Limit Theorem sampling distribution demo, and Welch's two-sample *t*-tests with plain-English explanations.
- **Community Health Report (`/report` & `/report/download`)**: Multi-page downloadable PDF report with charts, stats, and community wellness recommendations.
- **Admin & Data Explorer (`/admin`)**: Search/filter responses, reset/remove the 42 clearly labelled sample demo rows, export CSV, or delete rows.
