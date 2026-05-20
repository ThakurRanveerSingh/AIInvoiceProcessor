# AIInvoiceProcessor

Production-grade UiPath REFramework automation that reads PDF invoices, extracts structured data, validates business rules, and writes results to Excel — all orchestrated via Orchestrator queues.

---

## What it does

1. **Dispatcher** scans `Data/Input/` for PDF invoices and adds each as an Orchestrator queue item
2. **Performer** dequeues items, extracts four fields from each PDF using configurable regex patterns, validates them, and appends passing invoices to `Data/Output/InvoiceReport.xlsx`
3. Failed invoices are moved to `Data/Exceptions/` and marked Failed in Orchestrator with a reason
4. Screenshots are captured on every exception and retry for easy diagnostics

---

## Project structure

```
AIInvoiceProcessor/
├── Main.xaml                        # REFramework State Machine entry point
├── Framework/                       # Infrastructure (init, close, screenshot)
├── Workflows/
│   ├── GetTransactionData.xaml      # Dequeue next item
│   ├── Process.xaml                 # Orchestrate one invoice end-to-end
│   ├── SetTransactionStatus.xaml    # Update Orchestrator item status
│   ├── Invoice/                     # Read → Extract → Validate → Write
│   └── Queue/                       # Dispatcher: scan Input/, enqueue PDFs
├── Utilities/                       # ExceptionHandler, LogHelper
├── Config/
│   ├── Config.xlsx                  # All tuneable settings (2 sheets)
│   └── generate_config.py           # Regenerate Config.xlsx from source
├── Data/
│   ├── Input/                       # Drop PDF invoices here
│   ├── Output/                      # InvoiceReport.xlsx written here
│   └── Exceptions/                  # Failed PDFs moved here
├── Tests/
│   ├── test_extraction.py           # Regex + validation logic tests (20 checks)
│   └── test_xaml_static.py          # XAML static analysis (85 checks)
└── DESIGN.md                        # Full architecture & deployment reference
```

---

## Prerequisites

| Requirement | Version |
|-------------|---------|
| UiPath Studio | 2023.10+ (Windows) |
| UiPath Orchestrator | Cloud or on-prem |
| `UiPath.PDF.Activities` | 3.15.0+ |
| `UiPath.Excel.Activities` | 2.21.2+ |
| `UiPath.System.Activities` | 24.10.2+ |
| Python 3 + `openpyxl` | For tests and Config generation |

---

## Quick start

### 1. Generate Config.xlsx
```bash
pip install openpyxl
python Config/generate_config.py
```

### 2. Configure Orchestrator
- Create a queue named `AI_InvoiceProcessor_Queue`
- Create Orchestrator assets for any settings you want to override per environment (see [DESIGN.md §4](DESIGN.md))

### 3. Run the Dispatcher
Open in UiPath Studio → run `Workflows/Queue/AddInvoicesToQueue.xaml`
or publish and trigger from Orchestrator.

### 4. Run the Performer
Run `Main.xaml` — it will process all queued items and write results to `Data/Output/InvoiceReport.xlsx`.

---

## Extracted fields

| Field | Extracted from | Validation rule |
|-------|---------------|-----------------|
| Invoice Number | Regex on PDF text | Not empty |
| Vendor Name | Regex on PDF text | Not empty |
| Invoice Date | Regex on PDF text | Parseable date |
| Total Amount | Regex on PDF text | > 0 |

All four regex patterns are stored in `Config.xlsx` → Settings sheet and can be updated without redeploying the robot.

---

## Exception handling

| Exception type | Robot action |
|---------------|-------------|
| Missing / invalid field | Mark queue item Failed, move PDF to `Exceptions/`, continue |
| Infrastructure error (file lock, timeout) | Screenshot + retry up to `MaxRetryNumber` times |
| Max retries exceeded | Screenshot + mark Failed + end run |
| Init failure | Fatal log + end run immediately |

---

## Running the tests

No UiPath Studio or licence required.

```bash
# Business logic — extraction regex and validation rules
python3 Tests/test_extraction.py

# XAML static analysis — workflow references, argument consistency, contracts
python3 Tests/test_xaml_static.py
```

Expected output: **105 / 105 checks passing**.

---

## Architecture decisions

See [DESIGN.md](DESIGN.md) for the full reference covering:
- REFramework state machine walkthrough
- Config.xlsx key reference (25 keys)
- Orchestrator queue schema
- Retry strategy (where and why)
- Human-in-the-loop integration points
- Orchestrator deployment guide (dispatcher/performer split, assets, monitoring)
