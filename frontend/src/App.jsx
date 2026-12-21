import { NavLink, Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import './App.css'
import Login from './pages/Login'
import Products from './pages/Products'
import Stock from './pages/Stock'
import Orders from './pages/Orders'
import Alerts from './pages/Alerts'
import Audit from './pages/Audit'
import Forecast from './pages/Forecast'

function App() {
  const navigate = useNavigate()
  const token = localStorage.getItem('authToken')
  const role = localStorage.getItem('authRole')

  function logout() {
    localStorage.removeItem('authToken')
    localStorage.removeItem('authRole')
    localStorage.removeItem('authUsername')
    navigate('/login')
  }

  return (
    <div className="app-shell">
      {token && (
        <nav className="app-nav" data-testid="app-nav" aria-label="Điều hướng chính">
          <div className="app-nav-inner">
            <NavLink className="app-brand" data-testid="nav-brand" to="/products">
              <span className="app-brand-mark" aria-hidden="true">
                <svg viewBox="0 0 40 40" fill="none">
                  <path d="M5 13.5 20 5l15 8.5v13L20 35 5 26.5v-13Z" />
                  <path d="m5.5 13.5 14.5 8 14.5-8M20 22v12" />
                  <path d="m12 9.5 15 8.7v6.2" />
                </svg>
              </span>
              <span className="app-brand-name">
                <strong>SMART WAREHOUSE</strong>
                <small>INVENTORY INTELLIGENCE</small>
              </span>
            </NavLink>

            <div className="app-nav-links">
              <NavLink data-testid="nav-products" to="/products">Sản phẩm</NavLink>
              <NavLink data-testid="nav-stock" to="/stock">Kho</NavLink>
              <NavLink data-testid="nav-orders" to="/orders">Đơn nhập</NavLink>
              {role === 'QUAN_LY' && (
                <>
                  <NavLink data-testid="nav-forecast" to="/forecast">Dự báo</NavLink>
                  <NavLink data-testid="nav-alerts" to="/alerts">Cảnh báo</NavLink>
                  <NavLink data-testid="nav-audit" to="/audit">Nhật ký</NavLink>
                </>
              )}
              {role === 'NHAN_VIEN' && (
                <NavLink data-testid="nav-alerts" to="/alerts">Cảnh báo</NavLink>
              )}
            </div>

            <div className="app-nav-actions">
              <span className="app-role-label" data-testid="app-role-label">
                {role === 'QUAN_LY' ? 'Quản lý' : 'Nhân viên kho'}
              </span>
              <button data-testid="logout-button" type="button" onClick={logout}>
                Đăng xuất
              </button>
            </div>
          </div>
        </nav>
      )}
      <main className="app-content">
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/products" element={token ? <Products /> : <Navigate to="/login" replace />} />
          <Route path="/stock" element={token ? <Stock /> : <Navigate to="/login" replace />} />
          <Route
            path="/orders"
            element={token ? <Orders /> : <Navigate to="/login" replace />}
          />
          <Route
            path="/forecast"
            element={token && role === 'QUAN_LY' ? <Forecast /> : <Navigate to="/products" replace />}
          />
          <Route path="/alerts" element={token ? <Alerts /> : <Navigate to="/login" replace />} />
          <Route
            path="/audit"
            element={token && role === 'QUAN_LY' ? <Audit /> : <Navigate to="/products" replace />}
          />
          <Route path="*" element={<Navigate to={token ? '/products' : '/login'} replace />} />
        </Routes>
      </main>
    </div>
  )
}

export default App
