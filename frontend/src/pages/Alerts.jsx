import { useEffect, useState } from 'react'
import { ApiError, getAlerts } from '../api'

function getErrorMessage(error) {
  if (error instanceof ApiError) {
    if (error.status === 401) return 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.'
    if (error.status === 403) return 'Bạn không có quyền xem cảnh báo.'
    if (error.status === 503) return 'Dịch vụ đang tạm thời gián đoạn. Vui lòng thử lại.'
  }
  return error instanceof Error ? error.message : 'Không thể tải cảnh báo tồn kho.'
}

export default function Alerts() {
  const [alerts, setAlerts] = useState([])
  const [error, setError] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let isCurrentRequest = true
    async function loadAlerts() {
      setIsLoading(true)
      setError('')
      try {
        const result = await getAlerts()
        if (!Array.isArray(result)) {
          throw new Error('API returned an invalid alerts response')
        }
        if (isCurrentRequest) setAlerts(result)
      } catch (requestError) {
        if (isCurrentRequest) setError(getErrorMessage(requestError))
      } finally {
        if (isCurrentRequest) setIsLoading(false)
      }
    }

    loadAlerts()
    return () => {
      isCurrentRequest = false
    }
  }, [refreshKey])

  return (
    <section className="products-page alerts-page" data-testid="alerts-page">
      <header className="products-heading">
        <div>
          <p className="eyebrow">THEO DÕI TỒN KHO</p>
          <h1>Cảnh báo tồn kho</h1>
          <p>Sản phẩm được cảnh báo khi tồn kho bằng hoặc thấp hơn mức tối thiểu.</p>
        </div>
        <button
          className="product-secondary-button"
          data-testid="alert-refresh"
          type="button"
          onClick={() => setRefreshKey((current) => current + 1)}
          disabled={isLoading}
        >
          {isLoading ? 'Đang tải...' : 'Làm mới'}
        </button>
      </header>

      <div className="alert-summary" data-testid="alert-summary">
        <span className="alert-summary-icon" aria-hidden="true">!</span>
        <div>
          <strong>{isLoading ? 'Đang kiểm tra tồn kho...' : `${alerts.length} sản phẩm cần chú ý`}</strong>
          <p>Danh sách được xác định theo ngưỡng tồn tối thiểu của từng sản phẩm.</p>
        </div>
      </div>

      {error && (
        <p className="products-error alert-error" data-testid="alert-error" role="alert">
          <span aria-hidden="true">!</span>
          {error}
        </p>
      )}

      <div className="products-panel alert-list-panel">
        <div className="products-toolbar">
          <div className="order-list-title">
            <h2>Sản phẩm cần bổ sung</h2>
            <p>{isLoading ? 'Đang tải...' : `${alerts.length} cảnh báo`}</p>
          </div>
        </div>
        <div className="products-table-wrap">
          <table className="products-table alert-table" data-testid="alert-table">
            <thead>
              <tr>
                <th scope="col">SKU</th>
                <th scope="col">Sản phẩm</th>
                <th scope="col">Tồn hiện tại</th>
                <th scope="col">Tồn tối thiểu</th>
                <th scope="col">Tình trạng</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr>
                  <td className="products-empty" colSpan={5}>Đang tải cảnh báo tồn kho...</td>
                </tr>
              )}
              {!isLoading && alerts.length === 0 && !error && (
                <tr>
                  <td className="products-empty" colSpan={5}>
                    Chưa có sản phẩm nào chạm ngưỡng cảnh báo.
                  </td>
                </tr>
              )}
              {!isLoading &&
                alerts.map((alert) => (
                  <tr key={alert.sku}>
                    <td><span className="product-sku">{alert.sku}</span></td>
                    <td className="product-name">{alert.name}</td>
                    <td>
                      <span className="alert-stock-value">
                        {Number(alert.stock).toLocaleString('vi-VN')}
                      </span>
                    </td>
                    <td>{Number(alert.min_stock).toLocaleString('vi-VN')}</td>
                    <td>
                      <span className="alert-status">
                        {alert.stock <= alert.min_stock ? 'Cần bổ sung' : 'Sắp chạm ngưỡng'}
                      </span>
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  )
}
