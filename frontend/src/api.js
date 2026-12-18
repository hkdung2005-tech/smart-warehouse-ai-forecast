const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

export class ApiError extends Error {
  constructor(status, detail) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
  })

  const text = await response.text()
  let data = null
  if (text) {
    try {
      data = JSON.parse(text)
    } catch {
      throw new Error('API returned an invalid JSON response')
    }
  }

  if (!response.ok) {
    throw new ApiError(
      response.status,
      data?.detail || `Request failed with status ${response.status}`,
    )
  }

  return data
}

export async function login(username, password) {
  const useMock = import.meta.env.VITE_USE_MOCK_API !== 'false'

  if (useMock) {
    if (username === 'manager1' && password) {
      return { token: 'mock-jwt-token', role: 'QUAN_LY' }
    }
    if (username === 'staff1' && password) {
      return { token: 'mock-jwt-token', role: 'NHAN_VIEN' }
    }
    if (username === 'locktest') {
      throw new ApiError(423, 'Account locked')
    }
    throw new ApiError(401, 'Invalid credentials')
  }

  const result = await request('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })

  if (
    typeof result?.token !== 'string' ||
    !['QUAN_LY', 'NHAN_VIEN'].includes(result.role)
  ) {
    throw new Error('API returned an invalid login response')
  }

  return result
}

export async function getProducts(query = '') {
  const useMock = import.meta.env.VITE_USE_MOCK_API !== 'false'
  if (useMock) {
    const products = [
      { sku: 'SKU-001', name: 'Gao ST25', stock: 10, min_stock: 5, unit_price: 25000 },
      { sku: 'SKU-002', name: 'Bot mi', stock: 3, min_stock: 5, unit_price: 18000 },
    ]
    const normalized = query.trim().toLowerCase()
    return normalized
      ? products.filter((product) =>
          `${product.sku} ${product.name}`.toLowerCase().includes(normalized),
        )
      : products
  }

  const suffix = query ? `?q=${encodeURIComponent(query)}` : ''
  return request(`/products${suffix}`, {
    headers: authHeaders(),
  })
}

export async function stockMovement(type, sku, quantity) {
  const useMock = import.meta.env.VITE_USE_MOCK_API !== 'false'
  if (useMock) {
    if (quantity <= 0) {
      throw new ApiError(422, 'Quantity must be greater than 0')
    }
    if (type === 'out' && quantity > 10) {
      throw new ApiError(409, 'Insufficient stock')
    }
    return { sku, stock: type === 'in' ? 10 + quantity : 10 - quantity }
  }

  return request(`/stock/${type}`, {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({ sku, quantity }),
  })
}

export async function deleteProduct(sku) {
  const useMock = import.meta.env.VITE_USE_MOCK_API !== 'false'
  if (useMock) {
    return null
  }

  return request(`/products/${encodeURIComponent(sku)}`, {
    method: 'DELETE',
    headers: authHeaders(),
  })
}

function authHeaders() {
  const token = localStorage.getItem('authToken')
  return token ? { Authorization: `Bearer ${token}` } : {}
}
