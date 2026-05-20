"""
Config/generate_config.py
Run once to create Config.xlsx from the canonical key list below.
Requires: pip install openpyxl

Usage:
    python Config/generate_config.py
"""
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
import os

OUTPUT_FILE = os.path.join(os.path.dirname(__file__), "Config.xlsx")

# ──────────────────────────────────────────────────────────────────────────────
# Sheet 1 — Settings
# Loaded into Config dict at runtime. Override-able by Orchestrator assets.
# Columns: Name | Value | Description
# ──────────────────────────────────────────────────────────────────────────────
SETTINGS = [
    # ─── Framework ───────────────────────────────────────────────────────────
    ("MaxRetryNumber",          "3",                        "Max system-exception retries before aborting the run"),
    ("ShouldMarkJobAsFaulted",  "True",                     "Abort the UiPath job on unrecoverable error"),
    # ─── Orchestrator Queue ──────────────────────────────────────────────────
    ("OrchestratorQueueName",   "AI_InvoiceProcessor_Queue","Orchestrator queue name for invoice items"),
    ("QueueItemTimeoutMs",      "30000",                    "Milliseconds to wait for a queue item (30s)"),
    # ─── File Paths (relative to project root) ───────────────────────────────
    ("InputFolder",             "Data\\Input",              "Folder containing input PDF invoices"),
    ("OutputFolder",            "Data\\Output",             "Folder for the generated InvoiceReport.xlsx"),
    ("ExceptionsFolder",        "Data\\Exceptions",         "Failed PDFs are moved here"),
    ("LogsFolder",              "Logs",                     "Robot log output folder"),
    ("ScreenshotsPath",         "Screenshots",              "Exception screenshot folder"),
    ("ReportFileName",          "InvoiceReport.xlsx",       "Output Excel report filename"),
    # ─── PDF Extraction Regex (group 1 = extracted value) ────────────────────
    ("Regex_InvoiceNumber",     r"Invoice\s*(?:#|No\.?|Number)\s*:\s*([A-Z0-9\-]+)",
                                                            "Regex to capture invoice number — colon and suffix are required to avoid matching the heading"),
    ("Regex_VendorName",        r"(?:From|Vendor|Supplier|Bill\s+From|Company)\s*:\s*([^\n]+)",
                                                            "Regex to capture labeled vendor name (From:/Vendor:/Supplier:/Bill From:/Company:)"),
    ("Regex_InvoiceDate",       r"(?:Invoice\s+Date|Invoice\s+Date\s*\(.*?\)|Date\s+of\s+Invoice|Date)\s*:\s*(\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{2,4}|\w+\s+\d{1,2},?\s+\d{4})",
                                                            "Regex to capture invoice date — colon required, supports MM/DD/YYYY and Month D YYYY formats"),
    ("Regex_TotalAmount",       r"(?:Total\s+(?:Amount\s+)?Due|Grand\s+Total|Total)\s*:?\s*[\$£€]?\s*([\d,]+\.?\d*)",
                                                            "Regex to capture total amount (group 1 is numeric value)"),
    # ─── PDF Read Retry ──────────────────────────────────────────────────────
    ("PDFReadRetries",          "3",                        "RetryScope retries for PDF read (file-lock / AV scan)"),
    ("PDFReadRetryDelayMs",     "2000",                     "Delay between PDF read retries (ms)"),
    # ─── Notifications (optional) ────────────────────────────────────────────
    ("SendEmailOnError",        "False",                    "Set True to email on system exception"),
    ("ErrorEmailRecipient",     "ops-team@company.com",     "Recipient for error notification emails"),
    ("TeamsWebhookUrl",         "",                         "Teams incoming webhook URL (leave blank to disable)"),
]

# ──────────────────────────────────────────────────────────────────────────────
# Sheet 2 — Constants
# Truly immutable values — never overridden by Orchestrator.
# ──────────────────────────────────────────────────────────────────────────────
CONSTANTS = [
    ("ProcessName",             "AIInvoiceProcessor",       "Robot process identifier for logging"),
    ("RobotVersion",            "1.0.0",                    "Project release version"),
    ("ReportSheetName",         "InvoiceReport",            "Excel sheet name for the output report"),
    ("ReportHeaders",           "InvoiceNumber,VendorName,InvoiceDate,TotalAmount,ProcessedAt,Status",
                                                            "Comma-separated column headers for the report"),
    ("DateFormat",              "yyyy-MM-dd",               "Standard date format for all output"),
    ("MaxInvoiceAgeDays",       "365",                      "Flag invoices older than this many days as suspicious"),
]

HEADER_FILL  = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
HEADER_FONT  = Font(color="FFFFFF", bold=True)
ALT_FILL     = PatternFill(start_color="D6E4F0", end_color="D6E4F0", fill_type="solid")
COL_WIDTHS   = [35, 70, 60]  # Name, Value, Description


def write_sheet(wb, title, rows):
    ws = wb.create_sheet(title)
    headers = ["Name", "Value", "Description"]
    ws.append(headers)
    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="left", vertical="center")

    for row_idx, (name, value, desc) in enumerate(rows, start=2):
        ws.append([name, value, desc])
        if row_idx % 2 == 0:
            for col in range(1, 4):
                ws.cell(row=row_idx, column=col).fill = ALT_FILL

    for col_idx, width in enumerate(COL_WIDTHS, 1):
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:C{len(rows) + 1}"
    return ws


def main():
    wb = openpyxl.Workbook()
    wb.remove(wb.active)  # remove default empty sheet
    write_sheet(wb, "Settings",  SETTINGS)
    write_sheet(wb, "Constants", CONSTANTS)
    wb.save(OUTPUT_FILE)
    print(f"Config.xlsx created at: {OUTPUT_FILE}")
    print(f"  Settings  : {len(SETTINGS)} keys")
    print(f"  Constants : {len(CONSTANTS)} keys")


if __name__ == "__main__":
    main()
