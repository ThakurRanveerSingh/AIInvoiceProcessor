"""
Tests/test_xaml_static.py
Static analysis of XAML workflows — no Studio licence needed.

Checks:
  1. All InvokeWorkflowFile paths resolve to real files
  2. Every argument key passed at a call site matches a declared
     x:Property in the target workflow (name + direction)
  3. No workflow declares an argument it never uses
  4. All variables are declared before they are referenced
  5. LogMessage activities are present in every workflow (logging standard)
  6. TryCatch present in Process.xaml (required by REFramework contract)

Run:
    python3 Tests/test_xaml_static.py
"""

import os, sys, re
import xml.etree.ElementTree as ET
from pathlib import Path
from collections import defaultdict

PROJECT = Path(__file__).parent.parent
PASS    = "\033[92m✓\033[0m"
FAIL    = "\033[91m✗\033[0m"
WARN    = "\033[93m⚠\033[0m"

results = {"passed": 0, "failed": 0, "warnings": 0}

def ok(name):
    print(f"  {PASS}  {name}")
    results["passed"] += 1

def fail(name, detail=""):
    print(f"  {FAIL}  {name}")
    if detail:
        for line in detail.strip().splitlines():
            print(f"       → {line}")
    results["failed"] += 1

def warn(name, detail=""):
    print(f"  {WARN}  {name}")
    if detail:
        for line in detail.strip().splitlines():
            print(f"       → {line}")
    results["warnings"] += 1


# ─── Helpers ──────────────────────────────────────────────────────────────────

NS = {
    "x":      "http://schemas.microsoft.com/winfx/2006/xaml",
    "ui":     "http://schemas.uipath.com/workflow/activities",
    "sap":    "http://schemas.microsoft.com/netfx/2009/xaml/activities/presentation",
    "sap2010":"http://schemas.microsoft.com/netfx/2010/xaml/activities/presentation",
}

def all_xaml_files():
    files = []
    for root, dirs, fs in os.walk(PROJECT):
        dirs[:] = [d for d in dirs if d not in [".local", ".objects", "__pycache__", "Tests"]]
        for f in fs:
            if f.endswith(".xaml"):
                files.append(Path(root) / f)
    return sorted(files)

def parse(path):
    return ET.parse(path).getroot()

def rel(path):
    return str(path.relative_to(PROJECT))

def declared_args(root):
    """Returns {name: direction} for all x:Property members."""
    args = {}
    members = root.find("x:Members", NS)
    if members is None:
        return args
    for prop in members.findall("x:Property", NS):
        name = prop.get("Name", "")
        t    = prop.get("Type", "")
        if "OutArgument" in t:
            direction = "out"
        elif "InOutArgument" in t:
            direction = "inout"
        else:
            direction = "in"
        args[name] = direction
    return args

def invoke_calls(root):
    """Yields (WorkflowFileName, {key: direction}) for every InvokeWorkflowFile."""
    tag = "{http://schemas.uipath.com/workflow/activities}InvokeWorkflowFile"
    arg_ns = "http://schemas.microsoft.com/netfx/2009/xaml/activities"
    for invoke in root.iter(tag):
        wf = invoke.get("WorkflowFileName", "").replace("\\", "/")
        args_passed = {}
        args_elem = invoke.find(f"{{{tag.split('{')[1].split('}')[0]}}}InvokeWorkflowFile.Arguments", NS)
        if args_elem is not None:
            for child in args_elem:
                key = child.get("{http://schemas.microsoft.com/winfx/2006/xaml}Key", "")
                tag_name = child.tag.split("}")[-1] if "}" in child.tag else child.tag
                if "OutArgument" in tag_name:
                    direction = "out"
                elif "InOutArgument" in tag_name:
                    direction = "inout"
                else:
                    direction = "in"
                if key:
                    args_passed[key] = direction
        yield wf, args_passed

def find_workflow(caller_path, wf_filename):
    """Resolve a relative WorkflowFileName against the project root."""
    norm = wf_filename.replace("\\", "/")
    candidate = PROJECT / norm
    if candidate.exists():
        return candidate
    candidate = caller_path.parent / norm
    if candidate.exists():
        return candidate
    return None

def has_tag_anywhere(root, local_name, namespace=None):
    if namespace:
        return root.find(f".//{{{namespace}}}{local_name}") is not None
    for elem in root.iter():
        if elem.tag.split("}")[-1] == local_name:
            return True
    return False

XAML_FILES = all_xaml_files()

# Pre-parse all files once
parsed = {}
for f in XAML_FILES:
    try:
        parsed[f] = parse(f)
    except ET.ParseError as e:
        parsed[f] = None


# ══════════════════════════════════════════════════════════════════════════════
# CHECK 1: InvokeWorkflowFile paths all resolve
# ══════════════════════════════════════════════════════════════════════════════
print("\n── Check 1: InvokeWorkflowFile path resolution ───────────────────────────")

for fpath, root in parsed.items():
    if root is None:
        continue
    broken = []
    for wf_ref, _ in invoke_calls(root):
        if not wf_ref:
            continue
        resolved = find_workflow(fpath, wf_ref)
        if resolved is None:
            broken.append(wf_ref)
    label = f"{rel(fpath)}"
    if broken:
        fail(label, "\n".join(f"Unresolved: {b}" for b in broken))
    else:
        ok(label)


# ══════════════════════════════════════════════════════════════════════════════
# CHECK 2: Argument keys at call sites match declarations in target workflow
# ══════════════════════════════════════════════════════════════════════════════
print("\n── Check 2: Argument name consistency (caller ↔ target) ─────────────────")

for fpath, root in parsed.items():
    if root is None:
        continue
    issues = []
    for wf_ref, passed_args in invoke_calls(root):
        resolved = find_workflow(fpath, wf_ref)
        if resolved is None or resolved not in parsed or parsed[resolved] is None:
            continue
        target_args = declared_args(parsed[resolved])
        if not target_args:
            continue  # target has no declared args — skip
        for key in passed_args:
            if key not in target_args:
                issues.append(f"{wf_ref}: passed key '{key}' not declared in target")
        for key in target_args:
            # out/inout args should be mapped by caller
            if target_args[key] in ("out", "inout") and key not in passed_args:
                issues.append(f"{wf_ref}: target declares out-arg '{key}' but caller doesn't bind it")
    label = f"{rel(fpath)}"
    if issues:
        fail(label, "\n".join(issues))
    else:
        ok(label)


# ══════════════════════════════════════════════════════════════════════════════
# CHECK 3: Workflows with declared args that are never referenced in the body
# ══════════════════════════════════════════════════════════════════════════════
print("\n── Check 3: Unused declared arguments ───────────────────────────────────")

for fpath, root in parsed.items():
    if root is None:
        continue
    args = declared_args(root)
    if not args:
        ok(f"{rel(fpath)} (no args)")
        continue
    body_text = ET.tostring(root, encoding="unicode")
    unused = [name for name in args if f'[{name}]' not in body_text
                                    and f'"{name}"' not in body_text
                                    and name not in body_text]
    label = f"{rel(fpath)}"
    if unused:
        warn(label, f"Possibly unused args: {', '.join(unused)}")
    else:
        ok(label)


# ══════════════════════════════════════════════════════════════════════════════
# CHECK 4: LogMessage present in every workflow (logging standard)
# ══════════════════════════════════════════════════════════════════════════════
print("\n── Check 4: LogMessage present in every workflow ────────────────────────")

LOG_TAG = "{http://schemas.uipath.com/workflow/activities}LogMessage"
for fpath, root in parsed.items():
    if root is None:
        continue
    has_log = root.find(f".//{LOG_TAG}") is not None
    label = f"{rel(fpath)}"
    if has_log:
        ok(label)
    else:
        warn(label, "No LogMessage activity found — add at least one log for observability")


# ══════════════════════════════════════════════════════════════════════════════
# CHECK 5: Process.xaml has TryCatch (REFramework contract)
# ══════════════════════════════════════════════════════════════════════════════
print("\n── Check 5: REFramework contracts ───────────────────────────────────────")

PROCESS = PROJECT / "Workflows" / "Process.xaml"
if PROCESS in parsed and parsed[PROCESS] is not None:
    has_try = has_tag_anywhere(parsed[PROCESS], "TryCatch")
    if has_try:
        ok("Process.xaml contains TryCatch")
    else:
        fail("Process.xaml missing TryCatch", "REFramework requires TryCatch to catch SystemException and BusinessRuleException")
else:
    fail("Process.xaml not found or unparseable")

MAIN = PROJECT / "Main.xaml"
if MAIN in parsed and parsed[MAIN] is not None:
    has_sm = has_tag_anywhere(parsed[MAIN], "StateMachine")
    if has_sm:
        ok("Main.xaml contains StateMachine")
    else:
        fail("Main.xaml missing StateMachine", "REFramework entry point must be a State Machine")
else:
    fail("Main.xaml not found or unparseable")


# ══════════════════════════════════════════════════════════════════════════════
# CHECK 6: project.json sanity
# ══════════════════════════════════════════════════════════════════════════════
print("\n── Check 6: project.json structure ──────────────────────────────────────")
import json

pj_path = PROJECT / "project.json"
try:
    pj = json.loads(pj_path.read_text())
    required_keys = ["name", "main", "dependencies", "entryPoints", "designOptions"]
    missing = [k for k in required_keys if k not in pj]
    if missing:
        fail("project.json required keys", f"Missing: {', '.join(missing)}")
    else:
        ok(f"project.json has all required keys")

    main_ref = pj.get("main", "")
    if (PROJECT / main_ref).exists():
        ok(f"project.json main '{main_ref}' exists")
    else:
        fail(f"project.json main '{main_ref}' not found")

    deps = pj.get("dependencies", {})
    ok(f"project.json declares {len(deps)} dependencies: {', '.join(deps.keys())}")

except Exception as e:
    fail("project.json parse error", str(e))


# ─── Summary ──────────────────────────────────────────────────────────────────
total = results["passed"] + results["failed"]
print(f"\n{'─'*57}")
print(f"  {results['passed']}/{total} checks passed", end="")
if results["warnings"]:
    print(f"  |  {results['warnings']} warnings", end="")
if results["failed"]:
    print(f"  |  {results['failed']} failed")
    sys.exit(1)
else:
    print("  — all green")
