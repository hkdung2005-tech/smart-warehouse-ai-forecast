import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { login } from '../api'

export default function Login() {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const navigate = useNavigate()

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')

    try {
      const result = await login(username, password)
      localStorage.setItem('authToken', result.token)
      localStorage.setItem('authRole', result.role)
      navigate('/products')
    } catch (exception) {
      if (exception.status === 423) {
        setError('Account locked')
      } else if (exception.status === 401) {
        setError('Invalid credentials')
      } else {
        setError(exception.data?.detail || 'Dang nhap that bai')
      }
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <h1>Dang nhap</h1>
        <form onSubmit={handleSubmit}>
          <label htmlFor="username">Tai khoan</label>
          <input
            id="username"
            data-testid="login-username"
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            autoComplete="username"
          />

          <label htmlFor="password">Mat khau</label>
          <input
            id="password"
            data-testid="login-password"
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="current-password"
          />

          {error && (
            <p className="form-error" data-testid="login-error" role="alert">
              {error}
            </p>
          )}

          <button data-testid="login-submit" type="submit">
            Dang nhap
          </button>
        </form>
      </section>
    </main>
  )
}
