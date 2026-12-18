from datetime import date

import pytest

from core.sales_csv import SalesCsvError, parse_sales_csv

VALID_SKUS = {"SKU-001", "SKU-002"}


def test_valid_csv_returns_parsed_rows():
    csv_text = (
        "sku,date,quantity\n"
        "SKU-001,2026-12-01,10\n"
        "SKU-002,2026-12-02,0\n"
    )
    rows = parse_sales_csv(csv_text, VALID_SKUS)
    assert rows == [
        {"sku": "SKU-001", "date": date(2026, 12, 1), "quantity": 10},
        {"sku": "SKU-002", "date": date(2026, 12, 2), "quantity": 0},
    ]


def test_empty_csv_raises_error():
    with pytest.raises(SalesCsvError) as exc_info:
        parse_sales_csv("   \n  ", VALID_SKUS)
    assert exc_info.value.detail == "Empty CSV file"


def test_missing_required_column_raises_error():
    csv_text = "sku,date\nSKU-001,2026-12-01\n"
    with pytest.raises(SalesCsvError) as exc_info:
        parse_sales_csv(csv_text, VALID_SKUS)
    assert "quantity" in exc_info.value.detail


def test_unknown_sku_rejects_file_with_row_number():
    csv_text = (
        "sku,date,quantity\n"
        "SKU-999,2026-12-01,5\n"
    )
    with pytest.raises(SalesCsvError) as exc_info:
        parse_sales_csv(csv_text, VALID_SKUS)
    assert exc_info.value.detail == "Invalid rows"
    assert exc_info.value.rows == [2]


@pytest.mark.parametrize("bad_date", ["01-12-2026", "2026/12/01", "2026-1-5", "2026-02-30", "not-a-date"])
def test_invalid_date_format_rejects_file_with_row_number(bad_date):
    csv_text = (
        "sku,date,quantity\n"
        f"SKU-001,{bad_date},5\n"
    )
    with pytest.raises(SalesCsvError) as exc_info:
        parse_sales_csv(csv_text, VALID_SKUS)
    assert exc_info.value.detail == "Invalid rows"
    assert exc_info.value.rows == [2]


@pytest.mark.parametrize("bad_qty", ["-1", "1.5", "abc", ""])
def test_negative_or_non_integer_quantity_rejects_file(bad_qty):
    csv_text = (
        "sku,date,quantity\n"
        f"SKU-001,2026-12-01,{bad_qty}\n"
    )
    with pytest.raises(SalesCsvError) as exc_info:
        parse_sales_csv(csv_text, VALID_SKUS)
    assert exc_info.value.detail == "Invalid rows"
    assert exc_info.value.rows == [2]


def test_multiple_invalid_rows_returns_all_error_line_numbers():
    csv_text = (
        "sku,date,quantity\n"
        "SKU-001,2026-12-01,10\n"
        "SKU-UNKNOWN,2026-12-02,5\n"
        "SKU-002,2026-12-03,3\n"
        "SKU-001,2026/12/04,-2\n"
    )
    with pytest.raises(SalesCsvError) as exc_info:
        parse_sales_csv(csv_text, VALID_SKUS)
    assert exc_info.value.detail == "Invalid rows"
    assert exc_info.value.rows == [3, 5]


def test_blank_lines_between_rows_reports_actual_line_number():
    csv_text = (
        "sku,date,quantity\n"
        "SKU-001,2026-12-01,10\n"
        "\n"
        "SKU-999,2026-12-02,5\n"
    )
    with pytest.raises(SalesCsvError) as exc_info:
        parse_sales_csv(csv_text, VALID_SKUS)
    assert exc_info.value.detail == "Invalid rows"
    assert exc_info.value.rows == [4]


def test_csv_with_utf8_bom_is_valid():
    csv_text = (
        "\ufeffsku,date,quantity\n"
        "SKU-001,2026-12-01,10\n"
    )
    rows = parse_sales_csv(csv_text, VALID_SKUS)
    assert rows == [{"sku": "SKU-001", "date": date(2026, 12, 1), "quantity": 10}]
