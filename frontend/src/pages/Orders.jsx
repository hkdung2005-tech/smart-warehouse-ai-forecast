import { useEffect, useMemo, useState } from 'react'
import {
  APPROVAL_THRESHOLD,
  ApiError,
  createPurchaseOrder,
  getProducts,
  getPurchaseOrders,
  transitionPurchaseOrder,
} from '../api'

const ORDER_STATUSES = [
  { value: '', label: 'Tất cả trạng thái' },
  { value: 'CHO_DUYET', label: 'Chờ duyệt' },
  { value: 'DA_DUYET', label: 'Đã duyệt' },
  { value: 'TU_CHOI', label: 'Từ chối' },
  { value: 'DA_NHAP', label: 'Đã nhập' },
]

const STATUS_LABELS = {
  CHO_DUYET: 'Chờ duyệt',
  DA_DUYET: 'Đã duyệt',
  TU_CHOI: 'Từ chối',
  DA_NHAP: 'Đã nhập',
}

function getErrorMessage(error) {
  if (error instanceof ApiError) {
    if (error.status === 401) return 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.'
    if (error.status === 403) return 'Bạn không có quyền thực hiện thao tác này.'
    if (error.status === 404) return 'Không tìm thấy sản phẩm hoặc đơn nhập.'
    if (error.status === 409) {
      return 'Đơn nhập đã thay đổi trạng thái hoặc không thể thực hiện thao tác này.'
    }
    if (error.status === 422) return 'Thông tin đơn nhập không hợp lệ. Vui lòng kiểm tra lại.'
    if (error.status === 503) return 'Dịch vụ đang tạm thời gián đoạn. Vui lòng thử lại.'
  }

  return error instanceof Error ? error.message : 'Đã xảy ra lỗi. Vui lòng thử lại.'
}

function formatCurrency(value) {
  return `${Number(value).toLocaleString('vi-VN')} đ`
}

function formatDate(value) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? '—'
    : date.toLocaleString('vi-VN', { dateStyle: 'short', timeStyle: 'short' })
}

export default function Orders() {
  const [orders, setOrders] = useState([])
  const [products, setProducts] = useState([])
  const [statusFilter, setStatusFilter] = useState('')
  const [sku, setSku] = useState('')
  const [quantity, setQuantity] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [isLoadingProducts, setIsLoadingProducts] = useState(true)
  const [isCreating, setIsCreating] = useState(false)
  const [processingOrderId, setProcessingOrderId] = useState(null)
  const role = localStorage.getItem('authRole')
  const isManager = role === 'QUAN_LY'

  const selectedProduct = useMemo(
    () => products.find((product) => product.sku === sku),
    [products, sku],
  )
  const parsedQuantity = Number(quantity)
  const estimatedTotal =
    selectedProduct && Number.isInteger(parsedQuantity) && parsedQuantity > 0
      ? selectedProduct.unit_price * parsedQuantity
      : 0

  useEffect(() => {
    let isCurrentRequest = true
    async function loadOrders() {
      setIsLoading(true)
      setError('')
      try {
        const result = await getPurchaseOrders(statusFilter)
        if (!Array.isArray(result)) {
          throw new Error('API returned an invalid purchase orders response')
        }
        if (isCurrentRequest) setOrders(result)
      } catch (requestError) {
        if (isCurrentRequest) setError(getErrorMessage(requestError))
      } finally {
        if (isCurrentRequest) setIsLoading(false)
      }
    }

    loadOrders()
    return () => {
      isCurrentRequest = false
    }
  }, [statusFilter])

  useEffect(() => {
    let isCurrentRequest = true
    async function loadProducts() {
      setIsLoadingProducts(true)
      try {
        const result = await getProducts()
        if (!Array.isArray(result)) {
          throw new Error('API returned an invalid products response')
        }
        if (isCurrentRequest) {
          setProducts(result)
          setSku((currentSku) => currentSku || result[0]?.sku || '')
        }
      } catch (requestError) {
        if (isCurrentRequest) setError(getErrorMessage(requestError))
      } finally {
        if (isCurrentRequest) setIsLoadingProducts(false)
      }
    }

    loadProducts()
    return () => {
      isCurrentRequest = false
    }
  }, [])

  async function submitOrder(event) {
    event.preventDefault()
    if (isCreating) return

    const parsed = Number(quantity)
    if (!sku || !Number.isInteger(parsed) || parsed <= 0) {
      setError('Vui lòng chọn sản phẩm và nhập số lượng nguyên lớn hơn 0.')
      setNotice('')
      return
    }

    setError('')
    setNotice('')
    setIsCreating(true)
    try {
      const createdOrder = await createPurchaseOrder(sku, parsed)
      if (
        !createdOrder ||
        !Number.isInteger(createdOrder.id) ||
        typeof createdOrder.status !== 'string'
      ) {
        throw new Error('API returned an invalid purchase order response')
      }
      if (!statusFilter || statusFilter === createdOrder.status) {
        setOrders((current) => [createdOrder, ...current])
      }
      setQuantity('')
      setNotice(
        `Đã tạo đề xuất #${createdOrder.id}. Trạng thái: ${STATUS_LABELS[createdOrder.status] || createdOrder.status}.`,
      )
    } catch (requestError) {
      setError(getErrorMessage(requestError))
    } finally {
      setIsCreating(false)
    }
  }

  async function handleTransition(order, action) {
    if (processingOrderId !== null) return
    setError('')
    setNotice('')
    setProcessingOrderId(order.id)
    try {
      const updatedOrder = await transitionPurchaseOrder(order.id, action)
      setOrders((current) => {
        if (statusFilter && updatedOrder.status !== statusFilter) {
          return current.filter((item) => item.id !== order.id)
        }
        return current.map((item) =>
          item.id === order.id ? { ...item, ...updatedOrder } : item,
        )
      })
      const actionLabel = {
        approve: 'đã được duyệt',
        reject: 'đã bị từ chối',
        receive: 'đã xác nhận nhập kho',
      }[action]
      setNotice(`Đơn nhập #${order.id} ${actionLabel}.`)
    } catch (requestError) {
      setError(getErrorMessage(requestError))
    } finally {
      setProcessingOrderId(null)
    }
  }

  return (
    <section className="products-page orders-page" data-testid="orders-page">
      <header className="products-heading">
        <div>
          <p className="eyebrow">QUẢN LÝ KHO HÀNG</p>
          <h1>Đề xuất và duyệt đơn</h1>
          <p>Tạo đề xuất nhập hàng, theo dõi phê duyệt và xác nhận hàng đã về.</p>
        </div>
      </header>

      <div className="products-panel order-create-panel">
        <div className="order-section-heading">
          <div>
            <p className="eyebrow">ĐỀ XUẤT NHẬP HÀNG</p>
            <h2>Tạo đơn nhập</h2>
            <p>Đơn đạt ngưỡng giá trị cấu hình sẽ cần Quản lý duyệt trước khi nhận hàng.</p>
          </div>
        </div>

        <form className="order-form" onSubmit={submitOrder}>
          <div className="order-form-grid">
            <div className="product-form-field">
              <label htmlFor="order-sku">Sản phẩm</label>
              <select
                id="order-sku"
                data-testid="order-sku"
                value={sku}
                onChange={(event) => setSku(event.target.value)}
                required
                disabled={isLoadingProducts || isCreating || products.length === 0}
              >
                {products.length === 0 && <option value="">Không có sản phẩm</option>}
                {products.map((product) => (
                  <option key={product.sku} value={product.sku}>
                    {product.sku} · {product.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="product-form-field">
              <label htmlFor="order-quantity">Số lượng cần nhập</label>
              <input
                id="order-quantity"
                data-testid="order-quantity"
                type="number"
                min="1"
                step="1"
                value={quantity}
                onChange={(event) => setQuantity(event.target.value)}
                placeholder="Nhập số lượng"
                required
                disabled={isCreating}
              />
            </div>
            <div className="order-total" data-testid="order-total">
              <span>Giá trị ước tính</span>
              <strong>{formatCurrency(estimatedTotal)}</strong>
              {estimatedTotal >= APPROVAL_THRESHOLD && (
                <small>Đơn cần Quản lý duyệt</small>
              )}
            </div>
          </div>
          <div className="order-form-actions">
            <button
              className="product-primary-button"
              data-testid="order-create-submit"
              type="submit"
              disabled={isCreating || isLoadingProducts || products.length === 0}
            >
              {isCreating ? 'Đang tạo...' : 'Tạo đề xuất'}
            </button>
          </div>
        </form>
      </div>

      {(error || notice) && (
        <p
          className={error ? 'products-error order-feedback' : 'order-notice'}
          data-testid={error ? 'order-error' : 'order-notice'}
          role={error ? 'alert' : 'status'}
        >
          <span aria-hidden="true">{error ? '!' : '✓'}</span>
          {error || notice}
        </p>
      )}

      <div className="products-panel order-list-panel">
        <div className="products-toolbar">
          <div className="order-list-title">
            <h2>Danh sách đơn nhập</h2>
            <p>{isLoading ? 'Đang tải...' : `${orders.length} đơn nhập`}</p>
          </div>
          <label className="order-status-filter" htmlFor="order-status-filter">
            <span>Lọc trạng thái</span>
            <select
              id="order-status-filter"
              data-testid="order-status-filter"
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
            >
              {ORDER_STATUSES.map((status) => (
                <option key={status.value || 'all'} value={status.value}>
                  {status.label}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="products-table-wrap">
          <table className="products-table order-table" data-testid="purchase-order-table">
            <thead>
              <tr>
                <th scope="col">Mã đơn</th>
                <th scope="col">SKU</th>
                <th scope="col">Số lượng</th>
                <th scope="col">Giá trị</th>
                <th scope="col">Người tạo</th>
                <th scope="col">Ngày tạo</th>
                <th scope="col">Trạng thái</th>
                <th scope="col">Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr>
                  <td className="products-empty" colSpan={8}>
                    Đang tải danh sách đơn nhập...
                  </td>
                </tr>
              )}
              {!isLoading && orders.length === 0 && !error && (
                <tr>
                  <td className="products-empty" colSpan={8}>
                    Chưa có đơn nhập phù hợp.
                  </td>
                </tr>
              )}
              {!isLoading &&
                orders.map((order) => {
                  const isProcessing = processingOrderId === order.id
                  return (
                    <tr key={order.id}>
                      <td><span className="order-id">#{order.id}</span></td>
                      <td><span className="product-sku">{order.sku}</span></td>
                      <td>{Number(order.quantity).toLocaleString('vi-VN')}</td>
                      <td>{formatCurrency(order.total_value)}</td>
                      <td>{order.created_by || '—'}</td>
                      <td>{formatDate(order.created_at)}</td>
                      <td>
                        <span className={`order-status order-status-${order.status}`}>
                          {STATUS_LABELS[order.status] || order.status}
                        </span>
                      </td>
                      <td>
                        <div className="order-row-actions">
                          {isManager && order.status === 'CHO_DUYET' && (
                            <>
                              <button
                                className="order-approve-button"
                                data-testid={`order-approve-${order.id}`}
                                type="button"
                                onClick={() => handleTransition(order, 'approve')}
                                disabled={isProcessing || processingOrderId !== null}
                              >
                                Duyệt
                              </button>
                              <button
                                className="order-reject-button"
                                data-testid={`order-reject-${order.id}`}
                                type="button"
                                onClick={() => handleTransition(order, 'reject')}
                                disabled={isProcessing || processingOrderId !== null}
                              >
                                Từ chối
                              </button>
                            </>
                          )}
                          {order.status === 'DA_DUYET' && (
                            <button
                              className="order-receive-button"
                              data-testid={`order-receive-${order.id}`}
                              type="button"
                              onClick={() => handleTransition(order, 'receive')}
                              disabled={isProcessing || processingOrderId !== null}
                            >
                              {isProcessing ? 'Đang xử lý...' : 'Xác nhận nhập'}
                            </button>
                          )}
                          {isProcessing && order.status === 'CHO_DUYET' && (
                            <span className="order-processing">Đang xử lý...</span>
                          )}
                          {!isManager && order.status === 'CHO_DUYET' && (
                            <span className="order-no-action">Chờ Quản lý duyệt</span>
                          )}
                        </div>
                      </td>
                    </tr>
                  )
                })}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  )
}
