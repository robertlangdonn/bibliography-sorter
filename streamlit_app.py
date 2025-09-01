#!/usr/bin/env python3
"""
Streamlit application to sort bibliography entries by full date (MM/YYYY) and group by year.
Supports pasted HTML/plaintext and file uploads. Provides simple download with a preview.
"""

import re
import os
import json
from datetime import datetime
from collections import defaultdict

import streamlit as st
from bs4 import BeautifulSoup
from streamlit.components.v1 import html as st_html

# ------------------ Date utilities ------------------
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

# ------------------ Parsing functions ------------------

def extract_full_date_from_metadata(span_text: str):
    date_match = re.search(r'rft\\.date=(\d{4}(?:-\d{2}(?:-\d{2})?)?)', span_text or '')
    if not date_match:
        return None
    date_str = date_match.group(1)
    if len(date_str) == 4:
        return datetime(int(date_str), 12, 31)
    if len(date_str) == 7:
        year, month = date_str.split('-')
        return datetime(int(year), int(month), _end_of_month(int(year), int(month)))
    if len(date_str) == 10:
        year, month, day = date_str.split('-')
        return datetime(int(year), int(month), int(day))
    return None


def extract_full_date_from_text(text: str):
    """Fallback extraction from free text. Constrains years to 1900–2099 and validates month/day."""
    s = text or ''

    def _valid_year(y: int) -> bool:
        return 1900 <= y <= 2099

    def _valid_month(m: int) -> bool:
        return 1 <= m <= 12

    def _valid_day(y: int, m: int, d: int) -> bool:
        return 1 <= d <= _end_of_month(y, m)

    # (YYYY-MM-DD) or (YYYY-MM) or (YYYY)
    m = re.search(r'\(((?:19|20)\d{2})(?:[-/](\d{1,2})(?:[-/](\d{1,2}))?)?\)', s)
    if m:
        y = int(m.group(1))
        mo = int(m.group(2)) if m.group(2) else 12
        if not (_valid_year(y) and _valid_month(mo)):
            return None
        if m.group(3):
            d = int(m.group(3))
            if not _valid_day(y, mo, d):
                return None
            return datetime(y, mo, d)
        return datetime(y, mo, _end_of_month(y, mo))

    # MonthName YYYY
    m = re.search(r'\b([A-Za-z]{3,9})\.?\s+((?:19|20)\d{2})\b', s)
    if m:
        mon_key = m.group(1).lower()
        if mon_key in MONTHS:
            y = int(m.group(2))
            if not _valid_year(y):
                return None
            mo = MONTHS[mon_key]
            return datetime(y, mo, _end_of_month(y, mo))

    # YYYY-MM or YYYY/MM
    m = re.search(r'\b((?:19|20)\d{2})[-/](\d{1,2})(?:[-/](\d{1,2}))?\b', s)
    if m:
        y = int(m.group(1))
        mo = int(m.group(2))
        if not (_valid_year(y) and _valid_month(mo)):
            return None
        if m.group(3):
            d = int(m.group(3))
            if not _valid_day(y, mo, d):
                return None
            return datetime(y, mo, d)
        return datetime(y, mo, _end_of_month(y, mo))

    # Bare year
    m = re.search(r'\b((?:19|20)\d{2})\b', s)
    if m:
        y = int(m.group(1))
        if not _valid_year(y):
            return None
        return datetime(y, 12, 31)

    return None


def parse_bibliography_html(html_content: str):
    soup = BeautifulSoup(html_content, 'html.parser')
    entries = []
    csl_entries = soup.find_all('div', class_='csl-entry')
    for entry in csl_entries:
        entry_text = str(entry)
        z3988_span = entry.find_next_sibling('span', class_='Z3988')
        full_date = None
        if z3988_span:
            full_date = extract_full_date_from_metadata(z3988_span.get('title', ''))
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
    chunks = [c.strip() for c in re.split(r'\n\s*\n|\r\n\s*\r\n', text_content or '') if c.strip()]
    if len(chunks) <= 1:
        chunks = [line.strip() for line in (text_content or '').splitlines() if line.strip()]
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
    year_groups = defaultdict(list)
    for entry in entries:
        year_groups[entry['year']].append(entry)
    sorted_years = sorted(year_groups.keys(), reverse=True)
    for year in year_groups:
        year_groups[year].sort(key=lambda x: x['full_date'], reverse=True)
    return sorted_years, year_groups


def generate_organized_html(sorted_years, year_groups):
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
        html_parts.append(
            f'  <h2 style="margin-top: 2em; margin-bottom: 1em; color: #333; border-bottom: 2px solid #ccc; padding-bottom: 0.5em;">{year}</h2>'
        )
        for entry in year_groups[year]:
            html_parts.append(f'  {entry["html"]}')
            if entry['metadata']:
                html_parts.append(f'  {entry["metadata"]}')
    html_parts.extend(['</div>', '</body>', '</html>'])
    return '\n'.join(html_parts)

# ------------------ Streamlit UI (preview + actions) ------------------

st.set_page_config(page_title='Bibliography Sorter', layout='wide')

st.title('Bibliography Sorter')

pasted = st.text_area('Paste content (HTML or Plain Text)', height=200, placeholder='Paste your bibliography HTML/plaintext here...')
uploaded = st.file_uploader('Or upload file (.html, .txt)', type=['html', 'htm', 'txt'])

process = st.button('Process')

output_html = None
entry_count = None
year_range = None
message = None

if process:
    raw_text = ''

    if uploaded is not None:
        try:
            raw_text = uploaded.read().decode('utf-8', errors='ignore')
        except Exception as e:
            message = f'Failed to read uploaded file: {e}'

    if not raw_text and pasted.strip():
        raw_text = pasted

    if raw_text:
        is_html_like = ('<div' in raw_text and 'csl-entry' in raw_text) or ('<span' in raw_text and 'Z3988' in raw_text)
        if is_html_like:
            entries = parse_bibliography_html(raw_text)
        else:
            entries = parse_bibliography_html(raw_text) or parse_plaintext(raw_text)
        if entries:
            sorted_years, year_groups = organize_by_year_and_date(entries)
            output_html = generate_organized_html(sorted_years, year_groups)
            entry_count = len(entries)
            year_range = f"{min(sorted_years)} to {max(sorted_years)}" if sorted_years else 'N/A'
        else:
            message = 'No valid bibliography entries found with dates.'
    else:
        message = 'Please paste content or upload a file.'

if message:
    st.info(message)

if output_html:
    # Actions row
    st.download_button('Download HTML', data=output_html, file_name='bibliography-sorted.html', mime='text/html')

    st.subheader('Preview')
    st_html(output_html, height=600, scrolling=True)
