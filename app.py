#!/usr/bin/env python3
"""
Flask web application to sort bibliography entries by date and group by year.
"""

from flask import Flask, render_template, request
import re
import os
from datetime import datetime
from collections import defaultdict
from bs4 import BeautifulSoup

app = Flask(__name__)

MONTHS = {
    'jan': 1, 'january': 1,
    'feb': 2, 'february': 2,
    'mar': 3, 'march': 3,
    'apr': 4, 'april': 4,
    'may': 5,
    'jun': 6, 'june': 6,
    'jul': 7, 'july': 7,
    'aug': 8, 'august': 8,
    'sep': 9, 'sept': 9, 'september': 9,
    'oct': 10, 'october': 10,
    'nov': 11, 'november': 11,
    'dec': 12, 'december': 12,
}


def _end_of_month(year: int, month: int) -> int:
    if month == 2:
        return 28
    if month in (4, 6, 9, 11):
        return 30
    return 31


def extract_full_date_from_metadata(span_text):
    """Extract full date from Z3988 metadata span and return a sortable date object."""
    date_match = re.search(r'rft\\.date=(\d{4}(?:-\d{2}(?:-\d{2})?)?)', span_text)
    if date_match:
        date_str = date_match.group(1)
        if len(date_str) == 4:  # Just year (YYYY)
            return datetime(int(date_str), 12, 31)
        elif len(date_str) == 7:  # Year-month (YYYY-MM)
            year, month = date_str.split('-')
            return datetime(int(year), int(month), _end_of_month(int(year), int(month)))
        elif len(date_str) == 10:  # Year-month-day (YYYY-MM-DD)
            year, month, day = date_str.split('-')
            return datetime(int(year), int(month), int(day))
    return None


def extract_full_date_from_text(text: str):
    """Fallback: Extract a date from plain text entry content.
    Supports: (YYYY), (YYYY-MM), (YYYY-MM-DD), Month YYYY, Mon YYYY, YYYY-MM, YYYY.
    Returns a datetime or None.
    """
    s = text or ''

    def _valid_year(y: int) -> bool:
        return 1900 <= y <= 2099

    def _valid_month(m: int) -> bool:
        return 1 <= m <= 12

    def _valid_day(y: int, m: int, d: int) -> bool:
        return 1 <= d <= _end_of_month(y, m)

    # 1) Parenthesized date patterns like (2025-03-13), (2025-03), (2025)
    m = re.search(r'\(((?:19|20)\d{2})(?:[-/](\d{1,2})(?:[-/](\d{1,2}))?)?\)', s)
    if m:
        year = int(m.group(1))
        month = int(m.group(2)) if m.group(2) else 12
        if not (_valid_year(year) and _valid_month(month)):
            return None
        if m.group(3):
            day = int(m.group(3))
            if not _valid_day(year, month, day):
                return None
            return datetime(year, month, day)
        return datetime(year, month, _end_of_month(year, month))

    # 2) Month name + year (e.g., March 2021, Mar 2021)
    m = re.search(r'\b([A-Za-z]{3,9})\.?\s+((?:19|20)\d{2})\b', s)
    if m:
        mon_key = m.group(1).lower()
        if mon_key in MONTHS:
            year = int(m.group(2))
            if not _valid_year(year):
                return None
            month = MONTHS[mon_key]
            return datetime(year, month, _end_of_month(year, month))

    # 3) ISO-like YYYY-MM or YYYY/MM
    m = re.search(r'\b((?:19|20)\d{2})[-/](\d{1,2})(?:[-/](\d{1,2}))?\b', s)
    if m:
        year = int(m.group(1))
        month = int(m.group(2))
        if not (_valid_year(year) and _valid_month(month)):
            return None
        if m.group(3):
            day = int(m.group(3))
            if not _valid_day(year, month, day):
                return None
            return datetime(year, month, day)
        return datetime(year, month, _end_of_month(year, month))

    # 4) Bare year
    m = re.search(r'\b((?:19|20)\d{2})\b', s)
    if m:
        year = int(m.group(1))
        if not _valid_year(year):
            return None
        return datetime(year, 12, 31)

    return None


def parse_bibliography_html(html_content):
    """Parse the bibliography HTML and extract entries with full dates from HTML (csl-entry + Z3988)."""
    soup = BeautifulSoup(html_content, 'html.parser')
    entries = []
    csl_entries = soup.find_all('div', class_='csl-entry')
    for entry in csl_entries:
        entry_text = str(entry)
        z3988_span = entry.find_next_sibling('span', class_='Z3988')
        full_date = None
        if z3988_span:
            full_date = extract_full_date_from_metadata(z3988_span.get('title', ''))
        # Fallback: extract from visible text if metadata missing or unparsable
        if not full_date:
            full_date = extract_full_date_from_text(entry.get_text(" ", strip=True))
        if full_date:
            entries.append({
                'html': entry_text,
                'metadata': str(z3988_span) if z3988_span else '',
                'full_date': full_date,
                'year': full_date.year
            })
    return entries


def parse_plaintext(text_content: str):
    """Parse plaintext citations by splitting on blank lines or line breaks and extracting dates.
    Wrap each entry in a minimal csl-entry for output.
    """
    chunks = [c.strip() for c in re.split(r'\n\s*\n|\r\n\s*\r\n', text_content) if c.strip()]
    if len(chunks) <= 1:
        # try line-wise if no blank-line separation
        chunks = [line.strip() for line in text_content.splitlines() if line.strip()]

    entries = []
    for chunk in chunks:
        date = extract_full_date_from_text(chunk)
        if date:
            html_div = f'<div class="csl-entry">{chunk}</div>'
            entries.append({
                'html': html_div,
                'metadata': '',
                'full_date': date,
                'year': date.year
            })
    return entries


def organize_by_year_and_date(entries):
    """Organize entries by year and sort by full date in descending order within each year."""
    year_groups = defaultdict(list)
    for entry in entries:
        year_groups[entry['year']].append(entry)
    sorted_years = sorted(year_groups.keys(), reverse=True)
    for year in year_groups:
        year_groups[year].sort(key=lambda x: x['full_date'], reverse=True)
    return sorted_years, year_groups


def generate_organized_html(sorted_years, year_groups):
    """Generate the organized HTML structure."""
    html_parts = [
        '<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.1//EN" "http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd">',
        '<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="en">',
        '<head>',
        '<meta http-equiv="Content-Type" content="text/html; charset=utf-8"/>',
        '<title>Bibliography</title>',
        '</head>',
        '<body>',
        '<div class="csl-bib-body" style="line-height: 2; margin-left: 2em; text-indent:-2em;">'
    ]
    for year in sorted_years:
        html_parts.append(f'  <h2 style="margin-top: 2em; margin-bottom: 1em; color: #333; border-bottom: 2px solid #ccc; padding-bottom: 0.5em;">{year}</h2>')
        for entry in year_groups[year]:
            html_parts.append(f'  {entry["html"]}')
            if entry['metadata']:
                html_parts.append(f'  {entry["metadata"]}')
    html_parts.extend([
        '</div>',
        '</body>',
        '</html>'
    ])
    return '\n'.join(html_parts)


def load_input_from_request():
    """Load input content from POST request.
    Priority: uploaded file -> pasted content -> read if pasted looks like an existing local path.
    Returns text content (str) and a hint indicating source type.
    """
    # 1) File upload
    file = request.files.get('file')
    if file and getattr(file, 'filename', ''):
        try:
            content = file.read().decode('utf-8', errors='ignore')
            return content, 'uploaded_file'
        except Exception:
            pass

    # 2) Pasted text
    input_text = request.form.get('bibliography', '')
    if input_text.strip():
        # If it looks like a local path and exists, try reading
        path_candidate = input_text.strip()
        if os.path.exists(path_candidate) and os.path.isfile(path_candidate):
            try:
                with open(path_candidate, 'r', encoding='utf-8', errors='ignore') as f:
                    return f.read(), 'local_path'
            except Exception:
                # fallback to treat as raw text
                return input_text, 'pasted_text'
        return input_text, 'pasted_text'

    return '', 'empty'


@app.route('/', methods=['GET', 'POST'])
def index():
    output_html = None
    entry_count = None
    year_range = None
    message = None

    if request.method == 'POST':
        raw_text, source = load_input_from_request()
        if not raw_text.strip():
            message = "Please provide input via paste or file upload."
            return render_template('index.html', output_html=None, entry_count=None, year_range=None, message=message)

        # Decide parser route: HTML vs plaintext
        is_html_like = ('<div' in raw_text and 'csl-entry' in raw_text) or ('<span' in raw_text and 'Z3988' in raw_text)

        if is_html_like:
            entries = parse_bibliography_html(raw_text)
        else:
            # Try HTML parsing first anyway (in case it's HTML but without our markers)
            entries = parse_bibliography_html(raw_text)
            if not entries:
                entries = parse_plaintext(raw_text)

        if entries:
            sorted_years, year_groups = organize_by_year_and_date(entries)
            output_html = generate_organized_html(sorted_years, year_groups)
            entry_count = len(entries)
            year_range = f"{min(sorted_years)} to {max(sorted_years)}" if sorted_years else "N/A"
            if source == 'local_path':
                message = f"Loaded from local file path. Parsed {entry_count} entries."
            elif source == 'uploaded_file':
                message = f"Loaded uploaded file. Parsed {entry_count} entries."
        else:
            message = "No valid bibliography entries found with dates. Try uploading the HTML file or paste plain text with years (e.g., (2024) or March 2024)."

    return render_template('index.html', output_html=output_html, entry_count=entry_count, year_range=year_range, message=message)


if __name__ == '__main__':
    app.run(debug=True)
