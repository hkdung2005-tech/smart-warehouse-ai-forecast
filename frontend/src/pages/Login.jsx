import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ApiError, login } from '../api'

export default function Login() {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const navigate = useNavigate()

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setIsSubmitting(true)

    try {
      const result = await login(username, password)
      localStorage.setItem('authToken', result.token)
      localStorage.setItem('authRole', result.role)
      localStorage.setItem('authUsername', username)
      navigate('/products')
    } catch (exception) {
      localStorage.removeItem('authToken')
      localStorage.removeItem('authRole')
      localStorage.removeItem('authUsername')
      if (exception instanceof ApiError && exception.status === 423) {
        setError('Account locked')
      } else if (exception instanceof ApiError && exception.status === 401) {
        setError('Invalid credentials')
      } else {
        setError(
          exception instanceof Error
            ? exception.message
            : 'Dang nhap that bai',
        )
      }
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <main className="auth-page">
      <div className="auth-layout">
        <aside className="auth-brand">
          <div className="brand-lockup">
            <div className="brand-mark" aria-hidden="true">
              <svg viewBox="0 0 40 40" fill="none">
                <path d="M5 13.5 20 5l15 8.5v13L20 35 5 26.5v-13Z" />
                <path d="m5.5 13.5 14.5 8 14.5-8M20 22v12" />
                <path d="m12 9.5 15 8.7v6.2" />
              </svg>
            </div>
            <div className="brand-name">
              <span>SMART WAREHOUSE</span>
              <small>INVENTORY INTELLIGENCE</small>
            </div>
          </div>

          <div className="brand-message">
            <p className="eyebrow">QUẢN LÝ KHO HÀNG THÔNG MINH</p>
            <h2>
              Nắm bắt tồn kho.
              <br />
              <span>Chủ động vận hành.</span>
            </h2>
            <p className="brand-description">
              Theo dõi hàng hóa, kiểm soát luồng nhập xuất và đưa ra quyết định
              chính xác trên cùng một nền tảng.
            </p>
          </div>

          <ul className="brand-benefits">
            <li>
              <span className="benefit-check" aria-hidden="true">✓</span>
              Theo dõi tồn kho tập trung
            </li>
            <li>
              <span className="benefit-check" aria-hidden="true">✓</span>
              Kiểm soát nhập xuất rõ ràng
            </li>
            <li>
              <span className="benefit-check" aria-hidden="true">✓</span>
              Hỗ trợ dự báo và lên kế hoạch
            </li>
          </ul>

          <div className="brand-footer">
            <span className="brand-footer-dot" />
            NỀN TẢNG QUẢN LÝ KHO
          </div>
        </aside>

        <section className="auth-card">
          <div className="auth-form-heading">
            <p className="eyebrow">CHÀO MỪNG TRỞ LẠI</p>
            <h1>Đăng nhập</h1>
            <p>Nhập thông tin tài khoản để tiếp tục vào hệ thống.</p>
          </div>

          <form onSubmit={handleSubmit}>
            <div className="auth-field">
              <label htmlFor="username">Tên đăng nhập</label>
              <div className="auth-input-wrap">
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <circle cx="12" cy="8" r="3.5" />
                  <path d="M4.5 20c.5-3.5 3.3-5.5 7.5-5.5s7 2 7.5 5.5" />
                </svg>
                <input
                  id="username"
                  data-testid="login-username"
                  required
                  value={username}
                  onChange={(event) => setUsername(event.target.value)}
                  autoComplete="username"
                  placeholder="Nhập tên đăng nhập"
                />
              </div>
            </div>

            <div className="auth-field">
              <label htmlFor="password">Mật khẩu</label>
              <div className="auth-input-wrap">
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <rect x="4.5" y="10" width="15" height="10" rx="2" />
                  <path d="M8 10V7a4 4 0 0 1 8 0v3M12 14v2.5" />
                </svg>
                <input
                  id="password"
                  data-testid="login-password"
                  type="password"
                  required
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  autoComplete="current-password"
                  placeholder="Nhập mật khẩu"
                />
              </div>
            </div>

            {error && (
              <p className="form-error" data-testid="login-error" role="alert">
                <span aria-hidden="true">!</span>
                {error}
              </p>
            )}

            <button
              className="auth-submit"
              data-testid="login-submit"
              type="submit"
              disabled={isSubmitting}
            >
              <span>{isSubmitting ? 'Đang xử lý...' : 'Đăng nhập'}</span>
              {!isSubmitting && (
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M5 12h14m-6-6 6 6-6 6" />
                </svg>
              )}
            </button>
          </form>

          <p className="auth-help">
            Cần hỗ trợ truy cập? <span>Liên hệ quản trị viên</span>
          </p>

          <div className="auth-security">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M12 3 19 6v5c0 4.5-2.8 8-7 10-4.2-2-7-5.5-7-10V6l7-3Z" />
              <path d="m9 12 2 2 4-4" />
            </svg>
            Kết nối an toàn · Smart Warehouse AI Forecast
          </div>
        </section>
      </div>
    </main>
  )
}
