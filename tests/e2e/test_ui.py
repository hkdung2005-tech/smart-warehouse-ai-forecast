"""E2E giao diện (TC-E2E-01 đến 08). Cần hệ thống đang chạy và frontend ở http://localhost:5173."""
import os
import re
import uuid

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
expect = sync_api.expect

BASE = os.getenv("E2E_BASE_URL", "http://localhost:5173")
SHOTS = "docs/test-evidence/e2e"
PASSWORDS = {"manager1": "Manager@123", "staff1": "Staff@123"}


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        instance = p.chromium.launch()
        yield instance
        instance.close()


@pytest.fixture
def page(browser, request):
    context = browser.new_context(viewport={"width": 1280, "height": 800}, base_url=BASE)
    tab = context.new_page()
    tab.set_default_timeout(15000)
    yield tab
    os.makedirs(SHOTS, exist_ok=True)
    tab.screenshot(path=f"{SHOTS}/{request.node.name}.png", full_page=True)
    context.close()


def submit_login(page, username, password):
    page.goto("/login")
    page.get_by_test_id("login-username").fill(username)
    page.get_by_test_id("login-password").fill(password)
    page.get_by_test_id("login-submit").click()


def login(page, username="manager1"):
    submit_login(page, username, PASSWORDS[username])
    expect(page).to_have_url(re.compile("/products$"))


def create_product(page, price=25000, stock=10):
    sku = "E2E-" + uuid.uuid4().hex[:8].upper()
    page.get_by_test_id("nav-products").click()
    page.get_by_test_id("product-add").click()
    fill_product(page, sku, price, stock)
    expect(page.get_by_test_id(f"product-edit-{sku}")).to_be_visible()
    return sku


def fill_product(page, sku, price=25000, stock=10):
    for field, value in [("sku", sku), ("name", "Hàng " + sku), ("stock", stock),
                         ("min-stock", 5), ("unit-price", price)]:
        page.get_by_test_id(f"product-{field}").fill(str(value))
    page.get_by_test_id("product-form-submit").click()


def upload_csv(page, text):
    page.get_by_test_id("nav-forecast").click()
    page.get_by_test_id("csv-file-input").set_input_files(
        files=[{"name": "sales.csv", "mimeType": "text/csv", "buffer": text.encode()}])
    page.get_by_test_id("upload-button").click()
    return page.get_by_test_id("upload-message")


def test_tc_e2e_01_manager_menu(page):
    login(page)
    expect(page.locator(".app-nav-links a")).to_have_count(6)


def test_tc_e2e_02_staff_menu_and_blocked_route(page):
    login(page, "staff1")
    expect(page.locator(".app-nav-links a")).to_have_count(4)
    page.goto("/audit")
    expect(page).to_have_url(re.compile("/products$"))


def test_tc_e2e_03_login_errors(page):
    submit_login(page, "manager-khong-ton-tai", "sai")
    expect(page.get_by_test_id("login-error")).to_contain_text("Invalid credentials")
    for _ in range(6):
        submit_login(page, "locktest", "sai-mat-khau")
        expect(page.get_by_test_id("login-error")).to_be_visible()
    expect(page.get_by_test_id("login-error")).to_contain_text("Account locked")


def test_tc_e2e_04_create_and_duplicate_sku(page):
    login(page)
    sku = create_product(page)
    page.get_by_test_id("product-add").click()
    fill_product(page, sku)
    expect(page.get_by_test_id("product-form-error")).to_contain_text("đã tồn tại")


def test_tc_e2e_05_only_manager_sees_delete(page):
    login(page)
    sku = create_product(page)
    expect(page.get_by_test_id(f"product-delete-{sku}")).to_be_visible()
    page.get_by_test_id("logout-button").click()
    login(page, "staff1")
    expect(page.get_by_test_id(f"product-edit-{sku}")).to_be_visible()
    expect(page.get_by_test_id(f"product-delete-{sku}")).to_have_count(0)


def test_tc_e2e_06_stock_out_over_limit(page):
    login(page)
    sku = create_product(page, stock=10)
    page.get_by_test_id("nav-stock").click()
    page.get_by_test_id("stock-sku").fill(sku)
    page.get_by_test_id("stock-quantity").fill("11")
    page.get_by_test_id("stock-out-submit").click()
    expect(page.get_by_test_id("stock-error")).to_contain_text("vượt quá tồn kho")
    page.get_by_test_id("nav-products").click()
    page.get_by_test_id("product-search").fill(sku)
    expect(page.get_by_test_id("product-table")).to_contain_text("10")


def test_tc_e2e_07_csv_with_bad_rows(page):
    login(page)
    sku = create_product(page)
    rows = [f"{sku},2026-11-23,10"] * 20
    rows[1] = f"{sku},sai-ngay,10"      # dòng 3 của file
    rows[15] = f"{sku},2026-11-23,-1"   # dòng 17 của file
    message = upload_csv(page, "sku,date,quantity\n" + "\n".join(rows) + "\n")
    expect(message).to_contain_text("3, 17")


def test_tc_e2e_08_forecast_to_receive(page):
    login(page)
    sku = create_product(page, price=10_000_000, stock=4)
    weeks = ["2026-11-23", "2026-11-30", "2026-12-07", "2026-12-14"]
    csv = "sku,date,quantity\n" + "".join(f"{sku},{day},100\n" for day in weeks)
    expect(upload_csv(page, csv)).to_contain_text("4 dòng")
    page.reload()
    page.get_by_test_id("sku-select").select_option(sku)
    page.get_by_test_id("forecast-button").click()
    expect(page.get_by_test_id("forecast-result")).to_contain_text("101", timeout=60000)

    page.get_by_test_id("nav-orders").click()
    page.get_by_test_id("order-sku").select_option(sku)
    page.get_by_test_id("order-quantity").fill("101")
    page.get_by_test_id("order-create-submit").click()
    expect(page.get_by_test_id("order-notice")).to_contain_text("Chờ duyệt")
    order_id = re.search(r"#(\d+)", page.get_by_test_id("order-notice").inner_text()).group(1)
    page.get_by_test_id(f"order-approve-{order_id}").click()
    page.get_by_test_id(f"order-receive-{order_id}").click()
    expect(page.get_by_test_id("order-notice")).to_contain_text("nhập kho")

    page.get_by_test_id("nav-products").click()
    page.get_by_test_id("product-search").fill(sku)
    expect(page.get_by_test_id("product-table")).to_contain_text("105")
