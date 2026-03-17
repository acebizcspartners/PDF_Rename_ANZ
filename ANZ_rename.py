"""
ANZ_rename.py
-------------
Renames bank statement PDFs by reading Page 1.

Output format:  BANKNAME XXXX from DD.MM.YY to DD.MM.YY.pdf
Example:        ANZ 3217 from 17.12.19 to 16.01.20.pdf

PDF format detected (ANZ):
    ANZ BUSINESS ONE
    STATEMENT PERIOD: 17/12/19 to 16/01/20
    ACCOUNT NUMBER: 4564-8070-1652-3217

Requirements:
    pip install pdfplumber
"""

import os
import re
import pdfplumber

# ── Configuration ──────────────────────────────────────────────────────────────

PDF_DIR = r"D:\office_task\PDF_Rename_vikas\PDF"

# Bank name keywords — first match wins
BANK_PATTERNS = [
    (r'\bANZ\b',                        'ANZ'),
    (r'Commonwealth\s+Bank|CBA',        'CBA'),
    (r'\bNAB\b|National\s+Australia',   'NAB'),
    (r'\bWestpac\b',                    'Westpac'),
    (r'St\.?\s*George',                 'StGeorge'),
    (r'\bMacquarie\b',                  'Macquarie'),
    (r'Bendigo',                        'Bendigo'),
    (r'Bank\s+of\s+Melbourne',          'BankMelb'),
    (r'\bING\b',                        'ING'),
    (r'\bHSBC\b',                       'HSBC'),
    (r'\bCitibank\b',                   'Citi'),
    (r'\bSuncorp\b',                    'Suncorp'),
    (r'\bBOQ\b|Bank\s+of\s+Queensland', 'BOQ'),
]

# ── Helpers ────────────────────────────────────────────────────────────────────

def get_page1_text(pdf_path):
    with pdfplumber.open(pdf_path) as pdf:
        return pdf.pages[0].extract_text() or ""


def find_bank_name(text):
    for pattern, label in BANK_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return label
    return None


def find_last4_digits(text):
    # 1. ACCOUNT NUMBER: 4564-8070-1652-3217
    m = re.search(
        r'ACCOUNT\s+(?:NUMBER|NO)[:\s]+[\dX*]{0,4}[\s\-]?'
        r'[\dX*]{4}[\s\-]?[\dX*]{4}[\s\-]?(\d{4})',
        text, re.IGNORECASE
    )
    if m:
        return m.group(1)

    # 2. 16-digit pattern  4564-8070-1652-3217
    m = re.search(r'\b(?:\d{4}[\s\-]){3}(\d{4})\b', text)
    if m:
        return m.group(1)

    # 3. Any long digit run
    m = re.search(r'\b\d{6,}(\d{4})\b', text)
    if m:
        return m.group(1)

    return None


def find_statement_period(text):
    DATE = r'\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4}'

    # ANZ exact format: STATEMENT PERIOD: 17/12/19 to 16/01/20
    m = re.search(
        r'STATEMENT\s+PERIOD\s*[:\-]?\s*(' + DATE + r')\s+(?:to|TO|–|-)\s+(' + DATE + r')',
        text, re.IGNORECASE
    )
    if m:
        return m.group(1), m.group(2)

    # Written month
    WRITTEN = r'\d{1,2}\s+\w{3,9}\s+\d{2,4}'
    m = re.search(
        r'STATEMENT\s+PERIOD\s*[:\-]?\s*(' + WRITTEN + r')\s+(?:to|TO|–|-)\s+(' + WRITTEN + r')',
        text, re.IGNORECASE
    )
    if m:
        return m.group(1), m.group(2)

    return None, None


def normalise_date(date_str):
    MONTHS = {
        'jan':'01','feb':'02','mar':'03','apr':'04','may':'05','jun':'06',
        'jul':'07','aug':'08','sep':'09','oct':'10','nov':'11','dec':'12',
    }
    date_str = date_str.strip()

    m = re.match(r'(\d{1,2})\s+(\w{3,9})\s+(\d{2,4})', date_str)
    if m:
        d  = m.group(1).zfill(2)
        mm = MONTHS.get(m.group(2)[:3].lower(), '??')
        yy = m.group(3)[-2:]
        return f"{d}.{mm}.{yy}"

    m = re.match(r'(\d{1,2})[/\-\.](\d{1,2})[/\-\.](\d{2,4})', date_str)
    if m:
        d  = m.group(1).zfill(2)
        mm = m.group(2).zfill(2)
        yy = m.group(3)[-2:]
        return f"{d}.{mm}.{yy}"

    return re.sub(r'[/\-]', '.', date_str)


def safe_filename(name):
    return re.sub(r'[\\/:*?"<>|]', '_', name)


# ── Main ───────────────────────────────────────────────────────────────────────

def rename_pdfs(pdf_dir):
    files = [f for f in os.listdir(pdf_dir) if f.lower().endswith('.pdf')]
    if not files:
        print("No PDF files found.")
        return

    # Create NEW_pdf folder inside PDF_Rename_vikas folder
    new_dir = os.path.join(os.path.dirname(pdf_dir), "NEW_pdf")
    os.makedirs(new_dir, exist_ok=True)

    success = skipped = 0

    for filename in files:
        src = os.path.join(pdf_dir, filename)
        print(f"\nProcessing: {filename}")

        try:
            text = get_page1_text(src)
            bank  = find_bank_name(text)
            last4 = find_last4_digits(text)
            start, end = find_statement_period(text)

            missing = []
            if not bank:  missing.append("bank name")
            if not last4: missing.append("account last-4")
            if not start: missing.append("statement period")

            if missing:
                print(f"  WARNING  SKIPPED - could not find: {', '.join(missing)}")
                print(f"  First 500 chars of page 1:")
                print(f"  {text[:500]}")
                skipped += 1
                continue

            new_name = safe_filename(
                f"{bank} {last4} from {normalise_date(start)} to {normalise_date(end)}.pdf"
            )
            dst = os.path.join(new_dir, new_name)

            if os.path.exists(dst):
                print(f"  WARNING  SKIPPED - target already exists: {new_name}")
                skipped += 1
                continue

            os.rename(src, dst)
            print(f"  RENAMED & MOVED  --> NEW_pdf/{new_name}")
            success += 1

        except Exception as exc:
            print(f"  ERROR: {exc}")
            skipped += 1

    print(f"\n{'='*55}")
    print(f"Done -- {success} renamed & moved to NEW_pdf,  {skipped} skipped.")


# ── Entry ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    if not os.path.isdir(PDF_DIR):
        print(f"Directory not found:\n  {PDF_DIR}")
        print("PDF_DIR variable script ke top mein update karo.")
    else:
        rename_pdfs(PDF_DIR)
