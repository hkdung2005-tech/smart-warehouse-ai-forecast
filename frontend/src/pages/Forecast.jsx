import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ApiError,
  createForecast,
  getForecast,
  getProducts,
  uploadSalesCsv,
} from '../api'

const STATUS_LABELS = {
  pending: 'đang chờ',
  processing: 'đang xử lý',
  retrying: 'đang thử lại',
  completed: 'hoàn tất',
  failed: 'thất bại',
}

const POLL_INTERVAL_MS = 2000
const POLL_TIMEOUT_MS = 60000

function getUploadErrorMessage(error) {
  if (error instanceof ApiError) {
    if (error.status === 403) {
      return 'Chỉ Quản lý được tải dữ liệu.'
    }
    if (error.status === 422) {
      if (Array.isArray(error.rows) && error.rows.length > 0) {
        return `Các dòng lỗi: ${error.rows.join(', ')}. Cả file không được lưu.`
      }
      return error.detail || 'Dữ liệu file CSV không hợp lệ.'
    }
    return error.detail || 'Tải dữ liệu thất bại.'
  }

  return error instanceof Error ? error.message : 'Không thể tải file lên. Vui lòng thử lại.'
}

function getForecastErrorMessage(error) {
  if (error instanceof ApiError) {
    if (error.status === 404) return 'Không tìm thấy sản phẩm.'
    if (error.status === 422) return 'Chưa đủ dữ liệu bán hàng (cần ít nhất 4 tuần).'
    if (error.status === 403) return 'Chỉ Quản lý được dự báo.'
    if (error.status === 503) return 'Hệ thống đang bận, thử lại sau.'
    return error.detail || 'Không thể tạo yêu cầu dự báo.'
  }

  return error instanceof Error ? error.message : 'Không thể tạo yêu cầu dự báo. Vui lòng thử lại.'
}

function getStatusBadgeClass(status) {
  if (status === 'completed') return 'forecast-badge-completed'
  if (status === 'failed') return 'forecast-badge-failed'
  if (status === 'pending' || status === 'processing' || status === 'retrying') {
    return 'forecast-badge-pending'
  }
  return 'forecast-badge-idle'
}

export default function Forecast() {
  const navigate = useNavigate()

  const [selectedFile, setSelectedFile] = useState(null)
  const [isUploading, setIsUploading] = useState(false)
  const [uploadMessage, setUploadMessage] = useState(null)

  const [products, setProducts] = useState([])
  const [isLoadingProducts, setIsLoadingProducts] = useState(true)
  const [selectedSku, setSelectedSku] = useState('')
  const [isSubmittingForecast, setIsSubmittingForecast] = useState(false)

  const [forecastStatus, setForecastStatus] = useState('')
  const [forecastResult, setForecastResult] = useState(null)
  const [forecastError, setForecastError] = useState('')

  const pollTimerRef = useRef(null)
  const pollStartedAtRef = useRef(0)
  const activeJobIdRef = useRef(null)

  const handleUnauthorized = useCallback(() => {
    localStorage.removeItem('authToken')
    localStorage.removeItem('authRole')
    navigate('/login', { replace: true })
  }, [navigate])

  function clearPollTimer() {
    if (pollTimerRef.current !== null) {
      window.clearTimeout(pollTimerRef.current)
      pollTimerRef.current = null
    }
  }

  useEffect(() => {
    let isMounted = true

    async function loadProducts() {
      setIsLoadingProducts(true)
      try {
        const list = await getProducts('', { useMock: false })
        if (!isMounted) return
        const safeList = Array.isArray(list) ? list : []
        setProducts(safeList)
        if (safeList.length > 0) {
          setSelectedSku((current) => current || safeList[0].sku)
        }
      } catch (error) {
        if (!isMounted) return
        if (error instanceof ApiError && error.status === 401) {
          handleUnauthorized()
          return
        }
        setForecastError(
          error instanceof Error ? error.message : 'Không thể tải danh sách sản phẩm.',
        )
      } finally {
        if (isMounted) {
          setIsLoadingProducts(false)
        }
      }
    }

    loadProducts()

    return () => {
      isMounted = false
      activeJobIdRef.current = null
      clearPollTimer()
    }
  }, [handleUnauthorized])

  async function handleUploadSubmit(event) {
    event.preventDefault()
    if (isUploading) return

    if (!selectedFile) {
      setUploadMessage({ type: 'error', text: 'Vui lòng chọn file .csv.' })
      return
    }

    setIsUploading(true)
    setUploadMessage(null)
    try {
      const data = await uploadSalesCsv(selectedFile)
      const count = data?.rows_imported ?? 0
      setUploadMessage({ type: 'success', text: `Đã nhập ${count} dòng.` })
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        handleUnauthorized()
        return
      }
      setUploadMessage({ type: 'error', text: getUploadErrorMessage(error) })
    } finally {
      setIsUploading(false)
    }
  }

  async function pollForecastJob(jobId) {
    if (activeJobIdRef.current !== jobId) return

    if (Date.now() - pollStartedAtRef.current >= POLL_TIMEOUT_MS) {
      clearPollTimer()
      activeJobIdRef.current = null
      setForecastError('Hết thời gian chờ kết quả dự báo. Vui lòng thử lại.')
      return
    }

    try {
      const data = await getForecast(jobId)
      if (activeJobIdRef.current !== jobId) return

      const status = data?.status || 'pending'
      setForecastStatus(status)

      if (status === 'completed') {
        clearPollTimer()
        activeJobIdRef.current = null
        setForecastResult(data?.result || null)
        return
      }

      if (status === 'failed') {
        clearPollTimer()
        activeJobIdRef.current = null
        setForecastError(data?.error_message || 'Dự báo thất bại.')
        return
      }

      pollTimerRef.current = window.setTimeout(() => {
        pollForecastJob(jobId)
      }, POLL_INTERVAL_MS)
    } catch (error) {
      if (activeJobIdRef.current !== jobId) return
      if (error instanceof ApiError && error.status === 401) {
        clearPollTimer()
        activeJobIdRef.current = null
        handleUnauthorized()
        return
      }
      clearPollTimer()
      activeJobIdRef.current = null
      setForecastError(
        error instanceof Error ? error.message : 'Không thể kiểm tra trạng thái dự báo.',
      )
    }
  }

  async function handleForecastSubmit(event) {
    event.preventDefault()
    if (isSubmittingForecast || !selectedSku) return

    clearPollTimer()
    activeJobIdRef.current = null
    setForecastError('')
    setForecastResult(null)
    setForecastStatus('')
    setIsSubmittingForecast(true)

    try {
      const job = await createForecast(selectedSku)
      const jobId = job?.job_id
      if (!jobId) {
        throw new Error('Phản hồi dự báo không hợp lệ.')
      }

      setForecastStatus(job.status || 'pending')
      activeJobIdRef.current = jobId
      pollStartedAtRef.current = Date.now()
      pollTimerRef.current = window.setTimeout(() => {
        pollForecastJob(jobId)
      }, POLL_INTERVAL_MS)
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        handleUnauthorized()
        return
      }
      setForecastError(getForecastErrorMessage(error))
    } finally {
      setIsSubmittingForecast(false)
    }
  }

  return (
    <section className="products-page stock-page" data-testid="forecast-page">
      <header className="products-heading">
        <div>
          <p className="eyebrow">DỰ BÁO NHU CẦU</p>
          <h1>Dự báo tồn kho AI</h1>
          <p>Tải dữ liệu bán hàng và chạy dự báo nhập hàng cho từng sản phẩm.</p>
        </div>
      </header>

      <div className="forecast-layout">
        <div className="forecast-top-grid">
          <div className="products-panel stock-panel forecast-card">
            <div className="stock-panel-heading">
              <div>
                <h2>Dữ liệu bán hàng</h2>
                <p>Chọn file .csv gồm các cột sku, date, quantity để nhập dữ liệu.</p>
              </div>
            </div>

            <form className="stock-form" onSubmit={handleUploadSubmit}>
              <div className="stock-form-fields">
                <div className="product-form-field">
                  <span>File dữ liệu (.csv)</span>
                  <div className="forecast-file-picker">
                    <label
                      htmlFor="csv-file-input"
                      className={
                        isUploading
                          ? 'forecast-file-label forecast-file-label-disabled'
                          : 'forecast-file-label'
                      }
                    >
                      Chọn file .csv
                      <input
                        className="forecast-file-input-hidden"
                        id="csv-file-input"
                        data-testid="csv-file-input"
                        type="file"
                        accept=".csv"
                        disabled={isUploading}
                        onChange={(event) => {
                          const file = event.target.files?.[0] || null
                          setSelectedFile(file)
                          setUploadMessage(null)
                        }}
                      />
                    </label>
                    <span className="forecast-file-name">
                      {selectedFile ? selectedFile.name : 'Chưa chọn file'}
                    </span>
                  </div>
                </div>
              </div>

              <div className="stock-actions">
                <button
                  className="product-primary-button stock-submit-button"
                  data-testid="upload-button"
                  type="submit"
                  disabled={isUploading}
                >
                  {isUploading ? 'Đang tải lên...' : 'Tải lên'}
                </button>
              </div>
            </form>

            {uploadMessage && (
              <p
                className={
                  uploadMessage.type === 'error'
                    ? 'stock-feedback stock-error'
                    : 'stock-feedback stock-result'
                }
                data-testid="upload-message"
                role={uploadMessage.type === 'error' ? 'alert' : 'status'}
              >
                <span className="stock-feedback-icon" aria-hidden="true">
                  {uploadMessage.type === 'error' ? '!' : '✓'}
                </span>
                {uploadMessage.text}
              </p>
            )}
          </div>

          <div className="products-panel stock-panel forecast-card">
            <div className="stock-panel-heading">
              <div>
                <h2>Dự báo theo SKU</h2>
                <p>Chọn sản phẩm để tính nhu cầu tuần tới và số lượng đề xuất nhập.</p>
              </div>
            </div>

            <form className="stock-form" onSubmit={handleForecastSubmit}>
              <div className="stock-form-fields">
                <div className="product-form-field">
                  <label htmlFor="sku-select">Sản phẩm (SKU)</label>
                  <select
                    className="stock-input"
                    id="sku-select"
                    data-testid="sku-select"
                    value={selectedSku}
                    disabled={isLoadingProducts || isSubmittingForecast || products.length === 0}
                    onChange={(event) => {
                      setSelectedSku(event.target.value)
                      setForecastError('')
                    }}
                  >
                    {products.length === 0 ? (
                      <option value="">
                        {isLoadingProducts ? 'Đang tải sản phẩm...' : 'Không có sản phẩm'}
                      </option>
                    ) : (
                      products.map((product) => (
                        <option key={product.sku} value={product.sku}>
                          {`${product.sku} - ${product.name}`}
                        </option>
                      ))
                    )}
                  </select>
                </div>
              </div>

              <div className="stock-actions">
                <button
                  className="product-primary-button stock-submit-button"
                  data-testid="forecast-button"
                  type="submit"
                  disabled={isLoadingProducts || isSubmittingForecast || !selectedSku}
                >
                  {isSubmittingForecast ? 'Đang gửi...' : 'Dự báo'}
                </button>
              </div>
            </form>
          </div>
        </div>

        <div className="products-panel stock-panel">
          <div className="stock-panel-heading forecast-result-header">
            <div>
              <h2>Kết quả</h2>
              <p>Theo dõi tiến trình xử lý và đề xuất nhập hàng.</p>
            </div>

            <p className="forecast-status-row" data-testid="forecast-status" role="status">
              Trạng thái:
              <span className={`forecast-badge ${getStatusBadgeClass(forecastStatus)}`}>
                {forecastStatus ? STATUS_LABELS[forecastStatus] || forecastStatus : 'sẵn sàng'}
              </span>
            </p>
          </div>

          {forecastError && (
            <p
              className="stock-feedback stock-error"
              data-testid="forecast-error"
              role="alert"
            >
              <span className="stock-feedback-icon" aria-hidden="true">!</span>
              {forecastError}
            </p>
          )}

          {!forecastError && !forecastResult && (
            <p className="forecast-empty">
              Chưa có kết quả. Chọn SKU và bấm Dự báo.
            </p>
          )}

          {forecastResult && (
            <div className="forecast-result-body" data-testid="forecast-result" role="status">
              <p className="forecast-result-sku">
                Sản phẩm: <strong>{forecastResult.sku}</strong>
              </p>

              <div className="forecast-metrics-grid">
                <div className="forecast-metric-box">
                  <span className="forecast-metric-label">Dự báo tuần tới</span>
                  <strong className="forecast-metric-value">
                    {forecastResult.forecast_qty}
                  </strong>
                </div>
                <div className="forecast-metric-box">
                  <span className="forecast-metric-label">Đề xuất nhập</span>
                  <strong className="forecast-metric-value">
                    {forecastResult.suggested_qty}
                  </strong>
                </div>
              </div>

              <div className="forecast-explanation">
                <strong>Giải thích:</strong>{' '}
                {forecastResult.explanation ?? 'Không có diễn giải'}
              </div>
            </div>
          )}
        </div>
      </div>
    </section>
  )
}
