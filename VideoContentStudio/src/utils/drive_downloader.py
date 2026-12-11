from __future__ import annotations

import csv
import io
import os
import re
import time
import uuid
from pathlib import Path
from urllib.request import urlopen

import requests
import gspread
from google.oauth2.service_account import Credentials


GOOGLE_DRIVE_REGEX = re.compile(
    r"(?:https?://)?(?:drive\.google\.com/.*?/d/|drive\.google\.com/file/d/)([a-zA-Z0-9_-]+)"
)

GOOGLE_SHEET_REGEX = re.compile(
    r"(?:https?://)?docs\.google\.com/spreadsheets/d/([a-zA-Z0-9_-]+)"
)


def is_google_drive_url(url: str) -> bool:
    return bool(GOOGLE_DRIVE_REGEX.search(url))


def is_google_sheet_url(url: str) -> bool:
    return bool(GOOGLE_SHEET_REGEX.search(url))


def extract_file_id(url: str) -> str | None:
    m = GOOGLE_DRIVE_REGEX.search(url)
    return m.group(1) if m else None


def extract_sheet_id(url: str) -> str | None:
    m = GOOGLE_SHEET_REGEX.search(url)
    return m.group(1) if m else None


def _cleanup_stale_parts(output_dir: Path) -> None:
    for f in output_dir.glob("*.part"):
        try:
            f.unlink(missing_ok=True)
        except Exception:
            pass


def download_from_drive(url: str, output_dir: str | Path, max_retries: int = 2) -> Path:
    file_id = extract_file_id(url)
    if not file_id:
        raise ValueError(f"Could not extract file ID from URL: {url}")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    _cleanup_stale_parts(output_dir)

    ext = ".mp4"
    output_path = output_dir / f"{uuid.uuid4().hex}{ext}"

    session = requests.Session()
    last_error = None

    for attempt in range(1 + max_retries):
        try:
            warn_url = f"https://drive.google.com/uc?id={file_id}&export=download"
            resp = session.get(warn_url, timeout=60)

            inputs = {}
            for name, value in re.findall(
                r'<input[^>]*name="([^"]+)"[^>]*value="([^"]*)"', resp.text
            ):
                inputs[name] = value

            form_action = "https://drive.usercontent.google.com/download"
            dl_resp = session.get(form_action, params=inputs, stream=True, timeout=300)

            ct = dl_resp.headers.get("Content-Type", "")
            if "text/html" not in ct:
                with open(output_path, "wb") as f:
                    for chunk in dl_resp.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                if output_path.exists() and output_path.stat().st_size > 0:
                    return output_path

            last_error = RuntimeError(f"Unexpected response: {ct}")
        except Exception as e:
            last_error = e
            time.sleep(2)

    for p in output_dir.glob(f"{output_path.stem}*"):
        try:
            p.unlink(missing_ok=True)
        except Exception:
            pass

    raise RuntimeError(
        f"Download failed for file ID {file_id} after {1 + max_retries} attempt(s)"
    ) from last_error


def fetch_sheet_urls(sheet_url: str, column: str = "video_url") -> list[str]:
    sheet_id = extract_sheet_id(sheet_url)
    if not sheet_id:
        raise ValueError(f"Could not extract sheet ID from URL: {sheet_url}")

    csv_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid=0"
    response = urlopen(csv_url)
    content = response.read().decode("utf-8")

    reader = csv.DictReader(io.StringIO(content))
    urls = []
    for row in reader:
        url = row.get(column, "").strip()
        if url:
            urls.append(url)

    return urls


def get_gspread_client() -> gspread.Client:
    creds_path = os.environ.get("GOOGLE_SHEETS_CREDENTIALS", "")
    if not creds_path or not Path(creds_path).exists():
        raise RuntimeError(
            "GOOGLE_SHEETS_CREDENTIALS env var must point to a valid "
            "Google service account JSON key file"
        )
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
    ]
    creds = Credentials.from_service_account_file(creds_path, scopes=scopes)
    return gspread.authorize(creds)


def fetch_sheet_with_status(
    sheet_url: str,
    url_column: str = "video_url",
    status_column: str = "Status",
) -> list[dict]:
    sheet_id = extract_sheet_id(sheet_url)
    if not sheet_id:
        raise ValueError(f"Could not extract sheet ID from URL: {sheet_url}")

    client = get_gspread_client()
    sheet = client.open_by_key(sheet_id).sheet1
    all_rows = sheet.get_all_records()

    results = []
    for i, row in enumerate(all_rows):
        url = row.get(url_column, "").strip()
        if url:
            results.append({
                "url": url,
                "row_index": i + 2,
                "current_status": row.get(status_column, ""),
            })
    return results


def update_sheet_statuses(
    sheet_url: str,
    status_updates: list[dict],
    status_column: str = "Status",
) -> None:
    if not status_updates:
        return

    sheet_id = extract_sheet_id(sheet_url)
    if not sheet_id:
        raise ValueError(f"Could not extract sheet ID from URL: {sheet_url}")

    client = get_gspread_client()
    sheet = client.open_by_key(sheet_id).sheet1

    headers = sheet.row_values(1)
    normalized_headers = [h.strip() for h in headers]
    clean_status_col = status_column.strip()
    if clean_status_col not in normalized_headers:
        col_idx = len(headers) + 1
        sheet.update_cell(1, col_idx, status_column)
        headers.append(status_column)
        normalized_headers.append(clean_status_col)
    else:
        col_idx = normalized_headers.index(clean_status_col) + 1

    cell_list = []
    for update in status_updates:
        row = update.get("row_index")
        status = update.get("status", "")
        if row:
            cell_list.append(gspread.Cell(row, col_idx, status))

    if cell_list:
        sheet.update_cells(cell_list, value_input_option="USER_ENTERED")


def update_row_columns(
    sheet_url: str,
    row_updates: list[dict],
) -> None:
    """
    Update multiple columns for specific rows in a Google Sheet.

    row_updates: list of {
        "row_index": int,
        "columns": {"Column Name": "value", ...}
    }
    """
    if not row_updates:
        return

    sheet_id = extract_sheet_id(sheet_url)
    if not sheet_id:
        raise ValueError(f"Could not extract sheet ID from URL: {sheet_url}")

    client = get_gspread_client()
    sheet = client.open_by_key(sheet_id).sheet1
    headers = sheet.row_values(1)
    normalized_headers = [h.strip() for h in headers]

    cell_list = []
    for update in row_updates:
        row = update.get("row_index")
        columns = update.get("columns", {})
        if not row or not columns:
            continue
        for col_name, value in columns.items():
            clean_col = col_name.strip()
            if clean_col not in normalized_headers:
                col_idx = len(headers) + 1
                sheet.update_cell(1, col_idx, col_name)
                headers.append(col_name)
                normalized_headers.append(clean_col)
            else:
                col_idx = normalized_headers.index(clean_col) + 1
            cell_list.append(gspread.Cell(row, col_idx, str(value)))

    if cell_list:
        sheet.update_cells(cell_list, value_input_option="USER_ENTERED")
