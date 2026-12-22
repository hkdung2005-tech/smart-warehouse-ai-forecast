import { useEffect, useState } from 'react'
import { ApiError, getAuditLogs } from '../api'

const ACTION_LABELS = {
  ACCOUNT_LOCKED: 'Khóa tài khoản',
  ORDER_APPROVE: 'Duyệt đơn nhập',
  ORDER_CREATE: 'Tạo đơn nhập',
  ORDER_RECEIVE: 'Nhận hàng',
  ORDER_REJECT: 'Từ chối đơn nhập',
  PRODUCT_CREATE: 'Thêm sản phẩm',
  PRODUCT_DELETE: 'Xóa sản phẩm',
  PRODUCT_UPDATE: 'Cập nhật sản phẩm',
  STOCK_IN: 'Nhập kho',
  STOCK_OUT: 'Xuất kho',
}

function getErrorMessage(error) {
  if (error instanceof ApiError) {
    if (error.status === 401) return 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.'
    if (error.status === 403) return 'Chỉ Quản lý mới có quyền xem nhật ký thao tác.'
    if (error.status === 503) return 'Dịch vụ đang tạm thời gián đoạn. Vui lòng thử lại.'
  }
  return error instanceof Error ? error.message : 'Không thể tải nhật ký thao tác.'
}

function formatDate(value) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? '—'
    : date.toLocaleString('vi-VN', { dateStyle: 'medium', timeStyle: 'short' })
}

export default function Audit() {
  const [logs, setLogs] = useState([])
  const [error, setError] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let isCurrentRequest = true
    async function loadLogs() {
      setIsLoading(true)
      setError('')
      try {
        const result = await getAuditLogs()
        if (!Array.isArray(result)) {
          throw new Error('API returned an invalid audit logs response')
        }
        if (isCurrentRequest) setLogs(result)
      } catch (requestError) {
        if (isCurrentRequest) setError(getErrorMessage(requestError))
      } finally {
        if (isCurrentRequest) setIsLoading(false)
      }
    }

    loadLogs()
    return () => {
      isCurrentRequest = false
    }
  }, [refreshKey])

  return (
    <section className="products-page audit-page" data-testid="audit-page">
      <header className="products-heading">
        <div>
          <p className="eyebrow">KIỂM SOÁT HOẠT ĐỘNG</p>
          <h1>Nhật ký thao tác</h1>
          <p>Theo dõi các thay đổi quan trọng được thực hiện trong hệ thống.</p>
        </div>
        <button
          className="product-secondary-button"
          data-testid="audit-refresh"
          type="button"
          onClick={() => setRefreshKey((current) => current + 1)}
          disabled={isLoading}
        >
          {isLoading ? 'Đang tải...' : 'Làm mới'}
        </button>
      </header>

      {error && (
        <p className="products-error audit-error" data-testid="audit-error" role="alert">
          <span aria-hidden="true">!</span>
          {error}
        </p>
      )}

      <div className="products-panel audit-list-panel">
        <div className="products-toolbar">
          <div className="order-list-title">
            <h2>Lịch sử hoạt động</h2>
            <p>{isLoading ? 'Đang tải...' : `${logs.length} hoạt động`}</p>
          </div>
          <span className="audit-readonly-label">Chỉ xem</span>
        </div>
        <div className="products-table-wrap">
          <table className="products-table audit-table" data-testid="audit-log-table">
            <thead>
              <tr>
                <th scope="col">ID</th>
                <th scope="col">Người thực hiện</th>
                <th scope="col">Thao tác</th>
                <th scope="col">Đối tượng</th>
                <th scope="col">Thời gian</th>
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr>
                  <td className="products-empty" colSpan={5}>Đang tải nhật ký thao tác...</td>
                </tr>
              )}
              {!isLoading && logs.length === 0 && !error && (
                <tr>
                  <td className="products-empty" colSpan={5}>
                    Chưa có hoạt động nào được ghi nhận.
                  </td>
                </tr>
              )}
              {!isLoading &&
                logs.map((log) => (
                  <tr key={log.id}>
                    <td><span className="audit-id">#{log.id}</span></td>
                    <td className="audit-user">{log.user}</td>
                    <td>
                      <span className="audit-action">
                        {ACTION_LABELS[log.action] || log.action}
                      </span>
                    </td>
                    <td>{log.target || '—'}</td>
                    <td>{formatDate(log.created_at)}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  )
}
