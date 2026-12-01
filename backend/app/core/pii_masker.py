import re
from typing import Pattern


# Strong PII sanitizer per user requirements:
# - Customer names -> "the customer"
# - Remove account numbers, CIF/Customer IDs, mobile numbers, PAN/Aadhaar,
#   dates of birth, addresses, card numbers, and any long
#   digit sequences (>=4 digits). Do not retain partial identifiers.

_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_CIRCULAR_REFERENCE_PATTERN = re.compile(
    r"\bCircular\s+(?:No\.?|Number)\s*(?:[:#\-–—]\s*)?"
    r"[A-Za-z0-9][A-Za-z0-9/_-]*(?:\.[A-Za-z0-9/_-]+)*",
    re.IGNORECASE,
)

_REPLACEMENTS: list[tuple[Pattern, str]] = [
    # Replace labeled names with "the customer"
    (re.compile(r"\b(?:full name|customer name|name)[:\s]*([A-Za-z ,.'-]{1,200})\b", re.IGNORECASE), "the customer"),
    # Replace honorific-style names (e.g., "Mr John Doe") with "the customer"
    (re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Dr|Mx)\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b"), "the customer"),
]

# Patterns to remove entirely (replace with empty string)
_REMOVALS: list[Pattern] = [
    # PAN (India) format: 5 letters, 4 digits, 1 letter
    re.compile(r"\b[A-Za-z]{5}\d{4}[A-Za-z]\b"),
    # Aadhaar or 12-digit numeric IDs (allow spaces)
    re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"),
    re.compile(r"\b\d{12}\b"),
    # Card numbers (13-19 digits, possibly spaced or hyphenated)
    re.compile(r"\b(?:\d[ -]*?){13,19}\b"),
    # Account/customer ID labels followed by their value.
    re.compile(r"\b(?:account(?: number)?|acct|customer id|customerid|cust id)[:\s]*[0-9A-Za-z-]{4,40}\b", re.IGNORECASE),
    # CIFs are normally numeric; require a numeric value or an explicit
    # delimiter before an alphanumeric value so generic text like "CIF Using"
    # remains intact.
    re.compile(
        r"\bcif(?:\s*[:#]\s*[A-Za-z0-9-]{4,40}|\s+(?:(?:no\.?|number)\s*[:#]?\s*)?\d{4,})\b",
        re.IGNORECASE,
    ),
    # Phone numbers (permissive)
    re.compile(r"\+?\d[\d\s\-()]{6,}\d"),
    # Dates (common formats)
    re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b"),
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    # Date strings (numeric date formats removed above)
    # Labeled DOBs that contain an explicit date are removed below in a stricter pattern
]

# Patterns where we want to preserve the label but remove the value.
_REMOVALS_PRESERVE_LABEL: list[tuple[Pattern, str]] = [
    # Preserve DOB label but remove the value: keep 'date of birth' text
    # Preserve DOB label but remove the value only when it's an explicit date or numeric string
    (re.compile(r"\b((?:date of birth|dob|d\.o\.b\.?))[:\s]*((?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4})|(?:\d{4}-\d{2}-\d{2})|(?:\d{1,2}\s+[A-Za-z]+\s+\d{4}))", re.IGNORECASE), r"\1"),
]


def mask_pii(text: str) -> str:
    """Sanitize `text` by removing or replacing PII per policy.

    Returns only the sanitized text. Collapses extra whitespace and strips
    leading/trailing punctuation.
    """
    if not text:
        return text

    emails: list[str] = []
    circular_references: list[str] = []

    def preserve_email(match: re.Match[str]) -> str:
        emails.append(match.group(0))
        return f"EMAILADDRESSPRESERVEDTOKEN{len(emails) - 1}END"

    s = _EMAIL_PATTERN.sub(preserve_email, text)

    def preserve_circular_reference(match: re.Match[str]) -> str:
        circular_references.append(match.group(0))
        return f"CIRCULARREFERENCEPRESERVEDTOKEN{len(circular_references) - 1}END"

    s = _CIRCULAR_REFERENCE_PATTERN.sub(preserve_circular_reference, s)

    # Apply replacements first (e.g., convert labeled names to "the customer")
    for pattern, repl in _REPLACEMENTS:
        s = pattern.sub(repl, s)

    # Preserve labels but remove their values for certain patterns
    for pattern, repl in _REMOVALS_PRESERVE_LABEL:
        s = pattern.sub(repl, s)

    # Remove sensitive patterns entirely
    for pattern in _REMOVALS:
        s = pattern.sub("", s)

    # Remove any remaining long numeric sequences (4 or more digits)
    s = re.sub(r"\b\d{4,}\b", "", s)

    # Remove leftover lone digits groups that might indicate partial PII
    s = re.sub(r"\b\d{1,3}\b", "", s)

    # Normalize whitespace and punctuation
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\s+([,.;:?!])", r"\1", s)

    for index, email in enumerate(emails):
        s = s.replace(f"EMAILADDRESSPRESERVEDTOKEN{index}END", email)

    for index, circular_reference in enumerate(circular_references):
        s = s.replace(f"CIRCULARREFERENCEPRESERVEDTOKEN{index}END", circular_reference)

    return s
