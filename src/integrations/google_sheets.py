"""
Google Sheets Sync & Content Tracker
Appends outlier scores, video URLs, and velocity metrics to Google Sheets.
Includes automatic local CSV fallback if Google credentials are not yet configured.
"""

import csv
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv

load_dotenv()

HEADERS = [
    "Video ID",
    "Title",
    "URL",
    "Published Date",
    "Views",
    "Likes",
    "Comments",
    "Outlier Score",
    "Performance Tier",
    "Like-To-View %",
    "Comment-To-View %",
    "Hook Framework",
    "Sync Timestamp"
]


class GoogleSheetsTracker:
    """Manages the Content Tracker Google Sheet with offline fallback support."""

    def __init__(
        self,
        sheet_id: Optional[str] = None,
        credentials_path: Optional[str] = None,
        fallback_csv_path: Optional[str] = None,
        tab_name: str = "Sheet1"
    ):
        self.sheet_id = sheet_id or os.getenv("GOOGLE_SHEET_ID")
        self.credentials_path = credentials_path or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        self.tab_name = tab_name
        self.fallback_csv_path = Path(
            fallback_csv_path or f"./data/output/sheets/{tab_name.lower() if tab_name != 'Sheet1' else 'content_tracker'}.csv"
        )
        self._service = None

    def _is_configured(self) -> bool:
        """Check if Google Sheets API credentials and Sheet ID are valid and present."""
        if not self.sheet_id or self.sheet_id.startswith("your_"):
            return False
        if not self.credentials_path or not os.path.exists(self.credentials_path):
            return False
        return True

    @property
    def service(self):
        """Lazily initialize Google Sheets API service using service account."""
        if self._service is None:
            if not self._is_configured():
                return None
            try:
                from google.oauth2 import service_account
                from googleapiclient.discovery import build

                scopes = ["https://www.googleapis.com/auth/spreadsheets"]
                creds = service_account.Credentials.from_service_account_file(
                    self.credentials_path, scopes=scopes
                )
                self._service = build("sheets", "v4", credentials=creds)
            except (ImportError, ModuleNotFoundError, Exception):
                self._service = None
                return None
        return self._service

    def _ensure_sheet_tab(self, tab_name: str) -> None:
        """Ensure the specified worksheet tab exists in the spreadsheet, creating it if needed."""
        sheet_meta = self.service.spreadsheets().get(spreadsheetId=self.sheet_id).execute()
        existing_tabs = [s["properties"]["title"] for s in sheet_meta.get("sheets", [])]
        if tab_name not in existing_tabs:
            add_sheet_body = {
                "requests": [
                    {
                        "addSheet": {
                            "properties": {
                                "title": tab_name
                            }
                        }
                    }
                ]
            }
            self.service.spreadsheets().batchUpdate(
                spreadsheetId=self.sheet_id,
                body=add_sheet_body
            ).execute()

    def _format_record_row(self, record: Dict[str, Any]) -> List[Any]:
        """Convert a record dict into a standard spreadsheet row."""
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        return [
            record.get("video_id", ""),
            record.get("title", ""),
            record.get("url", f"https://www.youtube.com/watch?v={record.get('video_id', '')}"),
            record.get("published_at", ""),
            record.get("view_count", 0),
            record.get("like_count", 0),
            record.get("comment_count", 0),
            record.get("outlier_score", 1.0),
            record.get("tier", "AVERAGE"),
            f"{record.get('like_to_view_pct', 0.0)}%",
            f"{record.get('comment_to_view_pct', 0.0)}%",
            record.get("primary_framework", "UNSPECIFIED"),
            now_str
        ]

    def append_record(self, record: Dict[str, Any], tab_name: Optional[str] = None) -> Dict[str, Any]:
        """Append an analyzed video record to Google Sheets or local fallback CSV."""
        return self.append_records([record], tab_name=tab_name)

    def append_records(
        self,
        records: List[Dict[str, Any]],
        tab_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """Append multiple analyzed video records to Google Sheets and local CSV fallback."""
        target_tab = tab_name or self.tab_name
        rows_values = [self._format_record_row(r) for r in records]

        # Check if live Google Sheets service is usable
        force_offline = os.getenv("OFFLINE_FALLBACK_MODE", "false").lower() == "true"
        gs_success = False
        updated_range = ""

        if not force_offline and self._is_configured() and self.service:
            try:
                # Ensure target tab exists
                self._ensure_sheet_tab(target_tab)

                sheet = self.service.spreadsheets()
                # Check if headers exist
                header_range = f"'{target_tab}'!A1:M1"
                read_res = sheet.values().get(
                    spreadsheetId=self.sheet_id,
                    range=header_range
                ).execute()

                if not read_res.get("values"):
                    # Insert headers
                    sheet.values().update(
                        spreadsheetId=self.sheet_id,
                        range=header_range,
                        valueInputOption="RAW",
                        body={"values": [HEADERS]}
                    ).execute()

                # Append data rows
                body = {"values": rows_values}
                res = sheet.values().append(
                    spreadsheetId=self.sheet_id,
                    range=f"'{target_tab}'!A:M",
                    valueInputOption="USER_ENTERED",
                    insertDataOption="INSERT_ROWS",
                    body=body
                ).execute()

                gs_success = True
                updated_range = res.get("updates", {}).get("updatedRange", "")
            except Exception as e:
                pass

        # Also write/append to local CSV mirror for complete offline resilience
        self.fallback_csv_path.parent.mkdir(parents=True, exist_ok=True)
        file_exists = self.fallback_csv_path.exists()

        with open(self.fallback_csv_path, mode="a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(HEADERS)
            for row in rows_values:
                writer.writerow(row)

        if gs_success:
            return {
                "destination": "GOOGLE_SHEETS",
                "sheet_id": self.sheet_id,
                "tab_name": target_tab,
                "updated_range": updated_range,
                "rows_appended": len(rows_values),
                "csv_mirror": str(self.fallback_csv_path.resolve()),
                "status": "SUCCESS"
            }

        return {
            "destination": "LOCAL_CSV_FALLBACK",
            "file_path": str(self.fallback_csv_path.resolve()),
            "rows_appended": len(rows_values),
            "status": "SAVED_LOCALLY",
            "note": "Saved to local CSV tracker."
        }

