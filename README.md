# Bibliography Sorter

A Streamlit web application to sort bibliography entries by date (MM/YYYY) in descending order and group them by year.

## Features

- **Full Date Sorting**: Organizes entries by complete date (MM/YYYY) in descending order
- **Year Grouping**: Groups entries by year with clear headers
- **Multiple Input Types**: Accepts HTML, plaintext, and file uploads (.html, .txt)
- **Download**: Save sorted bibliography as HTML file
- **Preview**: View formatted results in the app

## Run Locally

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Open the URL shown in the terminal (usually `http://localhost:8501`).

## Deploy on Streamlit Community Cloud

1. **Push to GitHub**: Create a GitHub repository and push this code
2. **Deploy**: Go to [share.streamlit.io](https://share.streamlit.io)
3. **Connect**: Link your GitHub account and select this repository
4. **Launch**: Streamlit will automatically detect `streamlit_app.py` and `requirements.txt`

## Deploy on Railway (Alternative)

1. Push this repo to GitHub
2. In Railway, create a new project → Deploy from GitHub
3. Railway uses the `Procfile`:
   ```
   web: streamlit run streamlit_app.py --server.port $PORT --server.address 0.0.0.0
   ```

## Input Formats

- **HTML with CSL entries**: Works best with `div.csl-entry` and optional `span.Z3988` (Zotero/CSL format)
- **Plain text**: Also works if each reference contains a date like:
  - `(2024-03-12)`, `(2024-03)`, `(2024)`
  - `March 2024`, `Mar 2024`
  - `2024-03-12`

## Date Parsing Rules

- Accepts years 1900–2099 only to avoid false positives (like DOI fragments)
- Validates month (1-12) and day ranges
- Uses Z3988 `rft.date` metadata if present; otherwise extracts from visible text
- Supports various formats: `YYYY`, `YYYY-MM`, `YYYY-MM-DD`

## Example Usage

1. Copy your bibliography HTML from your reference manager (Zotero, Mendeley, etc.)
2. Paste it into the text area or upload as a file
3. Click "Process" to sort by date
4. Use "Download HTML" to save the sorted bibliography
5. View the formatted preview below

## License

MIT