import { useEffect, useState } from 'react'
import {
  ApiError,
  createProduct,
  deleteProduct,
  getProducts,
  updateProduct,
} from '../api'

const EMPTY_PRODUCT = {
  sku: '',
  name: '',
  stock: '',
  min_stock: '',
  unit_price: '',
}

function getErrorMessage(error) {
  if (error instanceof ApiError) {
    if (error.status === 401) return 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.'
    if (error.status === 403) return 'Bạn không có quyền thực hiện thao tác này.'
    if (error.status === 404) return 'Không tìm thấy sản phẩm.'
    if (error.status === 409) {
      return error.detail === 'SKU already exists'
        ? 'Mã SKU đã tồn tại.'
        : 'Không thể xóa sản phẩm đã có phiếu nhập, xuất hoặc đơn hàng.'
    }
    if (error.status === 422) return 'Thông tin sản phẩm không hợp lệ. Vui lòng kiểm tra lại.'
  }

  return error instanceof Error ? error.message : 'Đã xảy ra lỗi. Vui lòng thử lại.'
}

function matchesQuery(product, query) {
  const normalized = query.trim().toLocaleLowerCase()
  return (
    !normalized ||
    `${product.sku} ${product.name}`.toLocaleLowerCase().includes(normalized)
  )
}

export default function Products() {
  const [products, setProducts] = useState([])
  const [query, setQuery] = useState('')
  const [error, setError] = useState('')
  const [formError, setFormError] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [isSaving, setIsSaving] = useState(false)
  const [isDeleting, setIsDeleting] = useState(false)
  const [formMode, setFormMode] = useState('')
  const [formValues, setFormValues] = useState(EMPTY_PRODUCT)
  const [productToDelete, setProductToDelete] = useState(null)
  const role = localStorage.getItem('authRole')
  const canDelete = role === 'QUAN_LY'

  useEffect(() => {
    let isCurrentRequest = true
    const timer = window.setTimeout(async () => {
      setIsLoading(true)
      setError('')

      try {
        const result = await getProducts(query)
        if (!Array.isArray(result)) {
          throw new Error('API returned an invalid products response')
        }
        if (isCurrentRequest) {
          setProducts(result)
        }
      } catch (requestError) {
        if (isCurrentRequest) {
          setError(getErrorMessage(requestError))
        }
      } finally {
        if (isCurrentRequest) {
          setIsLoading(false)
        }
      }
    }, 200)

    return () => {
      isCurrentRequest = false
      window.clearTimeout(timer)
    }
  }, [query])

  function openCreateForm() {
    setError('')
    setFormError('')
    setFormValues(EMPTY_PRODUCT)
    setFormMode('create')
  }

  function openEditForm(product) {
    setError('')
    setFormError('')
    setFormValues({
      sku: product.sku,
      name: product.name,
      stock: String(product.stock),
      min_stock: String(product.min_stock),
      unit_price: String(product.unit_price),
    })
    setFormMode('edit')
  }

  function closeForm() {
    if (!isSaving) {
      setFormMode('')
      setFormError('')
      setFormValues(EMPTY_PRODUCT)
    }
  }

  function updateFormField(event) {
    const { name, value } = event.target
    setFormValues((current) => ({ ...current, [name]: value }))
  }

  async function submitProduct(event) {
    event.preventDefault()
    if (isSaving) return

    setFormError('')
    setIsSaving(true)

    const productData = {
      name: formValues.name.trim(),
      min_stock: Number(formValues.min_stock),
      unit_price: Number(formValues.unit_price),
    }

    try {
      let savedProduct
      if (formMode === 'create') {
        savedProduct = await createProduct({
          sku: formValues.sku.trim(),
          ...productData,
          stock: Number(formValues.stock),
        })
        if (matchesQuery(savedProduct, query)) {
          setProducts((current) =>
            [...current, savedProduct].sort((first, second) =>
              first.sku.localeCompare(second.sku),
            ),
          )
        }
      } else {
        savedProduct = await updateProduct(formValues.sku, productData)
        setProducts((current) =>
          current
            .map((product) =>
              product.sku === savedProduct.sku ? savedProduct : product,
            )
            .filter((product) => matchesQuery(product, query)),
        )
      }

      setFormMode('')
      setFormError('')
      setFormValues(EMPTY_PRODUCT)
    } catch (requestError) {
      setFormError(getErrorMessage(requestError))
    } finally {
      setIsSaving(false)
    }
  }

  async function confirmDelete() {
    if (!productToDelete || isDeleting) return

    setError('')
    setIsDeleting(true)
    try {
      await deleteProduct(productToDelete.sku)
      setProducts((current) =>
        current.filter((product) => product.sku !== productToDelete.sku),
      )
      setProductToDelete(null)
    } catch (requestError) {
      setError(getErrorMessage(requestError))
      setProductToDelete(null)
    } finally {
      setIsDeleting(false)
    }
  }

  return (
    <section className="products-page" data-testid="products-page">
      <header className="products-heading">
        <div>
          <p className="eyebrow">QUẢN LÝ KHO HÀNG</p>
          <h1>Danh mục sản phẩm</h1>
          <p>Theo dõi thông tin và mức tồn kho của sản phẩm.</p>
        </div>
        <button
          className="product-primary-button"
          data-testid="product-add"
          type="button"
          onClick={openCreateForm}
        >
          <span aria-hidden="true">+</span>
          Thêm sản phẩm
        </button>
      </header>

      <div className="products-panel">
        <div className="products-toolbar">
          <label className="products-search" htmlFor="product-search">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <circle cx="10.8" cy="10.8" r="6.8" />
              <path d="m16 16 4.5 4.5" />
            </svg>
            <input
              id="product-search"
              data-testid="product-search"
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Tìm theo SKU hoặc tên sản phẩm"
            />
          </label>
          <p className="products-count" data-testid="product-count">
            {isLoading ? 'Đang tải...' : `${products.length} sản phẩm`}
          </p>
        </div>

        {error && (
          <p className="products-error" data-testid="product-error" role="alert">
            <span aria-hidden="true">!</span>
            {error}
          </p>
        )}

        <div className="products-table-wrap">
          <table className="products-table" data-testid="product-table">
            <thead>
              <tr>
                <th scope="col">SKU</th>
                <th scope="col">Sản phẩm</th>
                <th scope="col">Tồn kho</th>
                <th scope="col">Tồn tối thiểu</th>
                <th scope="col">Đơn giá</th>
                <th scope="col">Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && products.length === 0 && (
                <tr>
                  <td className="products-empty" colSpan={6}>
                    Đang tải danh sách sản phẩm...
                  </td>
                </tr>
              )}
              {!isLoading && products.length === 0 && !error && (
                <tr>
                  <td className="products-empty" colSpan={6}>
                    Không tìm thấy sản phẩm phù hợp.
                  </td>
                </tr>
              )}
              {products.map((product) => (
                <tr key={product.sku}>
                  <td>
                    <span className="product-sku">{product.sku}</span>
                  </td>
                  <td className="product-name">{product.name}</td>
                  <td>
                    <span
                      className={
                        product.stock <= product.min_stock
                          ? 'product-stock product-stock-low'
                          : 'product-stock'
                      }
                    >
                      {product.stock}
                    </span>
                  </td>
                  <td>{product.min_stock}</td>
                  <td>{Number(product.unit_price).toLocaleString('vi-VN')} đ</td>
                  <td>
                    <div className="product-row-actions">
                      <button
                        className="product-edit-button"
                        data-testid={`product-edit-${product.sku}`}
                        type="button"
                        onClick={() => openEditForm(product)}
                      >
                        Sửa
                      </button>
                      {canDelete && (
                        <button
                          className="product-delete-button"
                          data-testid={`product-delete-${product.sku}`}
                          type="button"
                          onClick={() => {
                            setError('')
                            setProductToDelete(product)
                          }}
                        >
                          Xóa
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {formMode && (
        <div className="product-dialog-backdrop">
          <section
            className="product-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="product-dialog-title"
          >
            <div className="product-dialog-heading">
              <div>
                <p className="eyebrow">
                  {formMode === 'create' ? 'THÊM MỚI' : 'CẬP NHẬT THÔNG TIN'}
                </p>
                <h2 id="product-dialog-title">
                  {formMode === 'create' ? 'Thêm sản phẩm' : 'Sửa sản phẩm'}
                </h2>
              </div>
              <button
                className="product-dialog-close"
                data-testid="product-form-close"
                type="button"
                aria-label="Đóng biểu mẫu"
                onClick={closeForm}
                disabled={isSaving}
              >
                ×
              </button>
            </div>

            <form className="product-form" onSubmit={submitProduct}>
              <div className="product-form-field">
                <label htmlFor="product-sku">Mã SKU</label>
                <input
                  id="product-sku"
                  data-testid="product-sku"
                  name="sku"
                  value={formValues.sku}
                  onChange={updateFormField}
                  maxLength={30}
                  required
                  disabled={formMode === 'edit' || isSaving}
                  placeholder="Ví dụ: SKU-003"
                  autoComplete="off"
                />
              </div>
              <div className="product-form-field">
                <label htmlFor="product-name">Tên sản phẩm</label>
                <input
                  id="product-name"
                  data-testid="product-name"
                  name="name"
                  value={formValues.name}
                  onChange={updateFormField}
                  maxLength={100}
                  required
                  disabled={isSaving}
                  placeholder="Nhập tên sản phẩm"
                />
              </div>
              {formMode === 'create' && (
                <div className="product-form-field">
                  <label htmlFor="product-stock">Số lượng tồn</label>
                  <input
                    id="product-stock"
                    data-testid="product-stock"
                    name="stock"
                    type="number"
                    min="0"
                    step="1"
                    value={formValues.stock}
                    onChange={updateFormField}
                    required
                    disabled={isSaving}
                  />
                </div>
              )}
              <div className="product-form-field">
                <label htmlFor="product-min-stock">Tồn tối thiểu</label>
                <input
                  id="product-min-stock"
                  data-testid="product-min-stock"
                  name="min_stock"
                  type="number"
                  min="0"
                  step="1"
                  value={formValues.min_stock}
                  onChange={updateFormField}
                  required
                  disabled={isSaving}
                />
              </div>
              <div className="product-form-field">
                <label htmlFor="product-unit-price">Đơn giá (VNĐ)</label>
                <input
                  id="product-unit-price"
                  data-testid="product-unit-price"
                  name="unit_price"
                  type="number"
                  min="1"
                  step="1"
                  value={formValues.unit_price}
                  onChange={updateFormField}
                  required
                  disabled={isSaving}
                />
              </div>

              {formError && (
                <p className="products-error" data-testid="product-form-error" role="alert">
                  <span aria-hidden="true">!</span>
                  {formError}
                </p>
              )}

              <div className="product-form-actions">
                <button
                  className="product-secondary-button"
                  data-testid="product-form-cancel"
                  type="button"
                  onClick={closeForm}
                  disabled={isSaving}
                >
                  Hủy
                </button>
                <button
                  className="product-primary-button"
                  data-testid="product-form-submit"
                  type="submit"
                  disabled={isSaving}
                >
                  {isSaving
                    ? 'Đang lưu...'
                    : formMode === 'create'
                      ? 'Tạo sản phẩm'
                      : 'Lưu thay đổi'}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}

      {productToDelete && (
        <div className="product-dialog-backdrop">
          <section
            className="product-dialog product-delete-dialog"
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="product-delete-title"
            aria-describedby="product-delete-description"
          >
            <div className="product-dialog-heading">
              <div>
                <p className="eyebrow">XÁC NHẬN THAO TÁC</p>
                <h2 id="product-delete-title">Xóa sản phẩm?</h2>
              </div>
            </div>
            <p id="product-delete-description">
              Bạn có chắc muốn xóa <strong>{productToDelete.name}</strong> (
              {productToDelete.sku})? Sản phẩm đã có phiếu nhập hoặc xuất sẽ không
              thể xóa.
            </p>
            <div className="product-form-actions">
              <button
                className="product-secondary-button"
                data-testid="product-delete-cancel"
                type="button"
                onClick={() => setProductToDelete(null)}
                disabled={isDeleting}
              >
                Hủy
              </button>
              <button
                className="product-delete-confirm"
                data-testid="product-delete-confirm"
                type="button"
                onClick={confirmDelete}
                disabled={isDeleting}
              >
                {isDeleting ? 'Đang xóa...' : 'Xóa sản phẩm'}
              </button>
            </div>
          </section>
        </div>
      )}
    </section>
  )
}
