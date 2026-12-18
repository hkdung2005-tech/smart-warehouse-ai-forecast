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
    navigate('/login')
  }

  return (
    <div className="app-shell">
      {token && (
        <nav className="app-nav" data-testid="app-nav">
          <NavLink data-testid="nav-products" to="/products">San pham</NavLink>
          <NavLink data-testid="nav-stock" to="/stock">Kho</NavLink>
          <NavLink data-testid="nav-orders" to="/orders">Don nhap</NavLink>
          {role === 'QUAN_LY' && (
            <>
              <NavLink data-testid="nav-forecast" to="/forecast">Du bao</NavLink>
              <NavLink data-testid="nav-alerts" to="/alerts">Canh bao</NavLink>
              <NavLink data-testid="nav-audit" to="/audit">Audit log</NavLink>
            </>
          )}
          {role === 'NHAN_VIEN' && (
            <NavLink data-testid="nav-alerts" to="/alerts">Canh bao</NavLink>
          )}
          <button data-testid="logout-button" type="button" onClick={logout}>
            Dang xuat
          </button>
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
