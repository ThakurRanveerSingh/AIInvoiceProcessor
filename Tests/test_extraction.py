"""
Tests/test_extraction.py
Tests the extraction regex patterns and validation rules from Config.xlsx.

These are direct equivalents of what ExtractInvoiceData.xaml and
ValidateInvoiceData.xaml do at runtime — same patterns, same logic.

Run:
    python3 Tests/test_extraction.py
or with pytest:
    pytest Tests/test_extraction.py -v
"""

import re
import sys
import openpyxl
import os
from decimal import Decimal, InvalidOperation
from datetime import datetime

# ─── Load patterns from Config.xlsx (same source as the robot uses) ───────────
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "Config", "Config.xlsx")

def load_config():
    wb = openpyxl.load_workbook(CONFIG_PATH)
    ws = wb["Settings"]
    config = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        if row[0]:
            config[row[0]] = row[1] if row[1] is not None else ""
    return config

CONFIG = load_config()

# ─── Mirrors ExtractInvoiceData.xaml ─────────────────────────────────────────
def extract_field(pdf_text: str, pattern_key: str) -> str:
    pattern = CONFIG.get(pattern_key, "")
    if not pattern:
        return ""
    m = re.search(pattern, pdf_text, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return ""

def extract_total_amount(pdf_text: str) -> Decimal:
    raw = extract_field(pdf_text, "Regex_TotalAmount").replace(",", "")
    try:
        return Decimal(raw) if raw else Decimal("0")
    except InvalidOperation:
        return Decimal("0")

def extract_invoice(pdf_text: str) -> dict:
    return {
        "InvoiceNumber": extract_field(pdf_text, "Regex_InvoiceNumber"),
        "VendorName":    extract_field(pdf_text, "Regex_VendorName"),
        "InvoiceDate":   extract_field(pdf_text, "Regex_InvoiceDate"),
        "TotalAmount":   extract_total_amount(pdf_text),
    }

# ─── Mirrors ValidateInvoiceData.xaml ────────────────────────────────────────
DATE_FORMATS = [
    "%m/%d/%Y", "%m/%d/%y",      # 05/19/2025, 05/19/25
    "%d/%m/%Y", "%d-%m-%Y",      # European: 19/05/2025
    "%Y-%m-%d",                  # ISO: 2025-05-19
    "%B %d, %Y", "%B %d %Y",    # January 15, 2025
    "%b %d, %Y", "%b %d %Y",    # Jan 15, 2025
    "%d %B %Y",                  # 15 January 2025
]

def _parse_date(date_str: str) -> bool:
    """Mirrors VB.NET DateTime.TryParse — tries multiple formats."""
    if not date_str or not date_str.strip():
        return False
    for fmt in DATE_FORMATS:
        try:
            datetime.strptime(date_str.strip(), fmt)
            return True
        except ValueError:
            continue
    return False

def validate_invoice(data: dict) -> tuple[bool, list[str]]:
    errors = []
    if not data["InvoiceNumber"].strip():
        errors.append("InvoiceNumber is missing")
    if not data["VendorName"].strip():
        errors.append("VendorName is missing")
    if not _parse_date(data["InvoiceDate"]):
        errors.append(f"InvoiceDate '{data['InvoiceDate']}' is not a valid date")
    if data["TotalAmount"] <= 0:
        errors.append(f"TotalAmount must be > 0 (got {data['TotalAmount']})")
    return len(errors) == 0, errors


# ─── Test runner ─────────────────────────────────────────────────────────────
PASS = "\033[92m✓\033[0m"
FAIL = "\033[91m✗\033[0m"
results = {"passed": 0, "failed": 0}

def run_test(name: str, fn):
    try:
        fn()
        print(f"  {PASS}  {name}")
        results["passed"] += 1
    except AssertionError as e:
        print(f"  {FAIL}  {name}")
        print(f"       → {e}")
        results["failed"] += 1


# ═══════════════════════════════════════════════════════════════════════════════
# EXTRACTION TESTS
# ═══════════════════════════════════════════════════════════════════════════════

SAMPLE_INVOICE_STANDARD = """
INVOICE

Vendor: ACME Corp
123 Business Street, New York, NY 10001

Invoice Number: INV-2025-001
Invoice Date: 05/19/2025
Bill To: XYZ Ltd

Description          Amount
-----------------------------
Consulting Services  $4,500.00
Software License     $1,200.00
-----------------------------
Total Due: $5,700.00

Payment terms: Net 30
"""

SAMPLE_INVOICE_ALT_FORMAT = """
From: Global Supplies Inc

Invoice No: GS-9876
Date: January 15, 2025

Services Rendered: $12,500.00
Tax (8%): $1,000.00
Grand Total: $13,500.00
"""

SAMPLE_INVOICE_MISSING_FIELDS = """
Some document without proper structured fields.
Random text here.
Amount: not a number
"""

SAMPLE_INVOICE_ZERO_AMOUNT = """
Vendor: Zero Corp
Invoice No: ZERO-001
Invoice Date: 03/01/2025
Total Due: $0.00
"""

print("\n── Extraction Tests ─────────────────────────────────────────────────────")

def test_extract_invoice_number_standard():
    d = extract_invoice(SAMPLE_INVOICE_STANDARD)
    assert d["InvoiceNumber"] == "INV-2025-001", f"Got: '{d['InvoiceNumber']}'"

def test_extract_vendor_name_standard():
    d = extract_invoice(SAMPLE_INVOICE_STANDARD)
    assert "ACME" in d["VendorName"] or d["VendorName"] != "", f"Got: '{d['VendorName']}'"

def test_extract_invoice_date_standard():
    d = extract_invoice(SAMPLE_INVOICE_STANDARD)
    assert d["InvoiceDate"] == "05/19/2025", f"Got: '{d['InvoiceDate']}'"

def test_extract_total_amount_standard():
    d = extract_invoice(SAMPLE_INVOICE_STANDARD)
    assert d["TotalAmount"] == Decimal("5700.00"), f"Got: {d['TotalAmount']}"

def test_extract_invoice_number_alt():
    d = extract_invoice(SAMPLE_INVOICE_ALT_FORMAT)
    assert "GS-9876" in d["InvoiceNumber"], f"Got: '{d['InvoiceNumber']}'"

def test_extract_total_grand_total():
    d = extract_invoice(SAMPLE_INVOICE_ALT_FORMAT)
    assert d["TotalAmount"] == Decimal("13500.00"), f"Got: {d['TotalAmount']}"

def test_extract_missing_all_fields():
    d = extract_invoice(SAMPLE_INVOICE_MISSING_FIELDS)
    assert d["InvoiceNumber"] == ""
    assert d["TotalAmount"] == Decimal("0")

def test_extract_amount_strips_commas():
    text = "Total Due: $1,234,567.89"
    d = extract_invoice(text)
    assert d["TotalAmount"] == Decimal("1234567.89"), f"Got: {d['TotalAmount']}"

for fn in [
    test_extract_invoice_number_standard,
    test_extract_vendor_name_standard,
    test_extract_invoice_date_standard,
    test_extract_total_amount_standard,
    test_extract_invoice_number_alt,
    test_extract_total_grand_total,
    test_extract_missing_all_fields,
    test_extract_amount_strips_commas,
]:
    run_test(fn.__name__.replace("test_", "").replace("_", " "), fn)


# ═══════════════════════════════════════════════════════════════════════════════
# VALIDATION TESTS (mirrors ValidateInvoiceData.xaml rules)
# ═══════════════════════════════════════════════════════════════════════════════
print("\n── Validation Tests ─────────────────────────────────────────────────────")

VALID_INVOICE = {
    "InvoiceNumber": "INV-2025-001",
    "VendorName":    "ACME Corp",
    "InvoiceDate":   "05/19/2025",
    "TotalAmount":   Decimal("5700.00"),
}

def test_valid_invoice_passes():
    ok, errors = validate_invoice(VALID_INVOICE)
    assert ok, f"Expected pass, got errors: {errors}"

def test_missing_invoice_number_fails():
    inv = {**VALID_INVOICE, "InvoiceNumber": ""}
    ok, errors = validate_invoice(inv)
    assert not ok
    assert any("InvoiceNumber" in e for e in errors)

def test_missing_vendor_name_fails():
    inv = {**VALID_INVOICE, "VendorName": "   "}
    ok, errors = validate_invoice(inv)
    assert not ok
    assert any("VendorName" in e for e in errors)

def test_invalid_date_fails():
    inv = {**VALID_INVOICE, "InvoiceDate": "not-a-date"}
    ok, errors = validate_invoice(inv)
    assert not ok
    assert any("InvoiceDate" in e for e in errors)

def test_zero_amount_fails():
    inv = {**VALID_INVOICE, "TotalAmount": Decimal("0")}
    ok, errors = validate_invoice(inv)
    assert not ok
    assert any("TotalAmount" in e for e in errors)

def test_negative_amount_fails():
    inv = {**VALID_INVOICE, "TotalAmount": Decimal("-100")}
    ok, errors = validate_invoice(inv)
    assert not ok

def test_multiple_missing_fields_all_reported():
    inv = {"InvoiceNumber": "", "VendorName": "", "InvoiceDate": "bad", "TotalAmount": Decimal("0")}
    ok, errors = validate_invoice(inv)
    assert not ok
    assert len(errors) == 4, f"Expected 4 errors, got {len(errors)}: {errors}"

def test_whitespace_only_invoice_number_fails():
    inv = {**VALID_INVOICE, "InvoiceNumber": "   "}
    ok, errors = validate_invoice(inv)
    assert not ok

for fn in [
    test_valid_invoice_passes,
    test_missing_invoice_number_fails,
    test_missing_vendor_name_fails,
    test_invalid_date_fails,
    test_zero_amount_fails,
    test_negative_amount_fails,
    test_multiple_missing_fields_all_reported,
    test_whitespace_only_invoice_number_fails,
]:
    run_test(fn.__name__.replace("test_", "").replace("_", " "), fn)


# ═══════════════════════════════════════════════════════════════════════════════
# END-TO-END FLOW TESTS (extract → validate pipeline)
# ═══════════════════════════════════════════════════════════════════════════════
print("\n── End-to-End Pipeline Tests ────────────────────────────────────────────")

def test_e2e_valid_invoice():
    data = extract_invoice(SAMPLE_INVOICE_STANDARD)
    ok, errors = validate_invoice(data)
    assert ok, f"E2E failed: {errors}"

def test_e2e_missing_fields_fails_validation():
    data = extract_invoice(SAMPLE_INVOICE_MISSING_FIELDS)
    ok, errors = validate_invoice(data)
    assert not ok

def test_e2e_zero_amount_fails_validation():
    data = extract_invoice(SAMPLE_INVOICE_ZERO_AMOUNT)
    ok, errors = validate_invoice(data)
    assert not ok
    assert any("TotalAmount" in e for e in errors)

def test_e2e_alt_format_passes_validation():
    data = extract_invoice(SAMPLE_INVOICE_ALT_FORMAT)
    ok, errors = validate_invoice(data)
    assert ok, f"Alt format E2E failed: {errors}"

for fn in [
    test_e2e_valid_invoice,
    test_e2e_missing_fields_fails_validation,
    test_e2e_zero_amount_fails_validation,
    test_e2e_alt_format_passes_validation,
]:
    run_test(fn.__name__.replace("test_", "").replace("_", " "), fn)


# ─── Summary ──────────────────────────────────────────────────────────────────
total = results["passed"] + results["failed"]
print(f"\n{'─'*57}")
print(f"  {results['passed']}/{total} tests passed", end="")
if results["failed"]:
    print(f"  ({results['failed']} failed)")
    sys.exit(1)
else:
    print("  — all green")
