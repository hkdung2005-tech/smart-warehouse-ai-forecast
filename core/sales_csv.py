import csv
import io
from datetime import datetime

REQUIRED_COLUMNS = ("sku", "date", "quantity")


class SalesCsvError(Exception):
    """Raised when a sales CSV file fails validation."""

    def __init__(self, detail: str, rows: list[int] | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        self.rows = rows if rows is not None else []


def _is_valid_row(row: dict[str, str | None], valid_skus: set[str]) -> tuple[bool, dict]:
    """Validate one CSV row and return (is_valid, parsed_row)."""
    sku = (row.get("sku") or "").strip()
    raw_date = (row.get("date") or "").strip()
    raw_qty = (row.get("quantity") or "").strip()

    if not sku or sku not in valid_skus:
        return False, {}

    if len(raw_date) != 10:
        return False, {}
    try:
        parsed_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
    except ValueError:
        return False, {}

    try:
        quantity = int(raw_qty)
    except ValueError:
        return False, {}
    if quantity < 0:
        return False, {}

    return True, {"sku": sku, "date": parsed_date, "quantity": quantity}


def parse_sales_csv(csv_content: str, valid_skus: set[str]) -> list[dict]:
    """Parse and validate sales CSV content against valid SKUs.

    Returns a list of valid row dicts if the entire file is valid.
    Raises SalesCsvError if the file is empty, missing required columns,
    or contains any invalid rows (rejecting the entire file).
    """
    cleaned = (csv_content or "").lstrip("\ufeff")
    if not cleaned.strip():
        raise SalesCsvError("Empty CSV file")

    reader = csv.DictReader(io.StringIO(cleaned))
    if not reader.fieldnames:
        raise SalesCsvError("Empty CSV file")

    missing = [col for col in REQUIRED_COLUMNS if col not in reader.fieldnames]
    if missing:
        raise SalesCsvError(f"Missing required columns: {', '.join(missing)}")

    valid_rows: list[dict] = []
    invalid_row_numbers: list[int] = []

    for row in reader:
        ok, parsed = _is_valid_row(row, valid_skus)
        if ok:
            valid_rows.append(parsed)
        else:
            invalid_row_numbers.append(reader.line_num)

    if invalid_row_numbers:
        raise SalesCsvError("Invalid rows", rows=invalid_row_numbers)

    return valid_rows
