import { useState } from 'react'
import { ApiError, stockMovement } from '../api'

function getErrorMessage(error, type) {
  if (error instanceof ApiError) {
    if (error.status === 401) return 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.'
    if (error.status === 403) return 'Bạn không có quyền thực hiện thao tác này.'
    if (error.status === 404) return 'Không tìm thấy sản phẩm với mã SKU này.'
    if (error.status === 409 && type === 'out') {
      return 'Không thể xuất kho: số lượng yêu cầu vượt quá tồn kho hiện tại (lỗi 409).'
    }
    if (error.status === 422) return 'Số lượng phải là số nguyên lớn hơn 0.'
    if (error.status === 503) return 'Dịch vụ đang tạm thời gián đoạn. Vui lòng thử lại.'
  }

  return error instanceof Error
    ? error.message
    : 'Không thể ghi phiếu kho. Vui lòng thử lại.'
}

export default function Stock() {
  const [sku, setSku] = useState('')
  const [quantity, setQuantity] = useState('')
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    const type = event.nativeEvent.submitter?.value
    if (type === 'in' || type === 'out') {
      await submit(type)
    }
  }

  async function submit(type) {
    setError('')
    setResult(null)

    const normalizedSku = sku.trim()
    const parsedQuantity = Number(quantity)
    if (!normalizedSku) {
      setError('Vui lòng nhập mã SKU.')
      return
    }
    if (!Number.isInteger(parsedQuantity) || parsedQuantity <= 0) {
      setError('Số lượng phải là số nguyên lớn hơn 0.')
      return
    }
    if (isSubmitting) return

    setIsSubmitting(true)
    try {
      const data = await stockMovement(type, normalizedSku, parsedQuantity)
      if (
        !data ||
        typeof data.sku !== 'string' ||
        !Number.isInteger(data.stock) ||
        data.stock < 0
      ) {
        throw new Error('Dữ liệu phản hồi phiếu kho không hợp lệ.')
      }
      setResult({ type, data })
    } catch (exception) {
      setError(getErrorMessage(exception, type))
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <section className="products-page stock-page" data-testid="stock-page">
      <header className="products-heading">
        <div>
          <p className="eyebrow">QUẢN LÝ KHO HÀNG</p>
          <h1>Phiếu nhập / xuất</h1>
          <p>Ghi nhận biến động tồn kho cho từng sản phẩm.</p>
        </div>
      </header>

      <div className="products-panel stock-panel">
        <div className="stock-panel-heading">
          <div>
            <p className="eyebrow">TẠO PHIẾU MỚI</p>
            <h2>Thông tin giao dịch</h2>
            <p>Chọn sản phẩm và nhập số lượng cần điều chỉnh.</p>
          </div>
        </div>

        <form className="stock-form" onSubmit={handleSubmit}>
          <div className="stock-form-fields">
            <div className="product-form-field">
              <label htmlFor="stock-sku">Mã SKU</label>
              <input
                className="stock-input"
                id="stock-sku"
                data-testid="stock-sku"
                value={sku}
                onChange={(event) => {
                  setSku(event.target.value)
                  setError('')
                  setResult(null)
                }}
                maxLength={30}
                autoComplete="off"
                placeholder="Ví dụ: SKU-001"
                required
                disabled={isSubmitting}
              />
            </div>
            <div className="product-form-field">
              <label htmlFor="stock-quantity">Số lượng</label>
              <input
                className="stock-input"
                id="stock-quantity"
                data-testid="stock-quantity"
                type="number"
                min="1"
                step="1"
                value={quantity}
                onChange={(event) => {
                  setQuantity(event.target.value)
                  setError('')
                  setResult(null)
                }}
                placeholder="Nhập số lượng"
                required
                disabled={isSubmitting}
              />
            </div>
          </div>

          <div className="stock-actions">
            <button
              className="product-primary-button stock-submit-button"
              data-testid="stock-in-submit"
              type="submit"
              value="in"
              disabled={isSubmitting}
            >
              {isSubmitting ? 'Đang xử lý...' : 'Nhập kho'}
            </button>
            <button
              className="stock-out-button"
              data-testid="stock-out-submit"
              type="submit"
              value="out"
              disabled={isSubmitting}
            >
              {isSubmitting ? 'Đang xử lý...' : 'Xuất kho'}
            </button>
          </div>
        </form>

        {error && (
          <p
            className="stock-feedback stock-error"
            data-testid="stock-error"
            role="alert"
          >
            <span className="stock-feedback-icon" aria-hidden="true">!</span>
            {error}
          </p>
        )}
        {result && (
          <div
            className="stock-feedback stock-result"
            data-testid="stock-result"
            role="status"
          >
            <span className="stock-feedback-icon" aria-hidden="true">✓</span>
            <div>
              <strong>
                Đã ghi nhận phiếu {result.type === 'in' ? 'nhập' : 'xuất'} kho.
              </strong>
              <p>
                SKU <strong>{result.data.sku}</strong>
                <span aria-hidden="true"> · </span>
                Tồn kho mới:{' '}
                <strong>{result.data.stock.toLocaleString('vi-VN')}</strong>
              </p>
            </div>
          </div>
        )}
      </div>
    </section>
  )
}
