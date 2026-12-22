const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

export class ApiError extends Error {
  constructor(status, detail) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

const mockProducts = [
  { sku: 'SKU-001', name: 'Gạo ST25', stock: 10, min_stock: 5, unit_price: 25000 },
  { sku: 'SKU-002', name: 'Bột mì', stock: 3, min_stock: 5, unit_price: 18000 },
]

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
    const normalized = query.trim().toLowerCase()
    return normalized
      ? mockProducts.filter((product) =>
          `${product.sku} ${product.name}`.toLowerCase().includes(normalized),
        )
      : [...mockProducts]
  }

  const suffix = query ? `?q=${encodeURIComponent(query)}` : ''
  return request(`/products${suffix}`, {
    headers: authHeaders(),
  })
}

export async function createProduct(product) {
  const useMock = import.meta.env.VITE_USE_MOCK_API !== 'false'
  if (useMock) {
    if (mockProducts.some((existing) => existing.sku === product.sku)) {
      throw new ApiError(409, 'SKU already exists')
    }
    if (
      !product.sku.trim() ||
      product.sku.length > 30 ||
      !product.name.trim() ||
      product.name.length > 100 ||
      !Number.isInteger(product.stock) ||
      product.stock < 0 ||
      !Number.isInteger(product.min_stock) ||
      product.min_stock < 0 ||
      !Number.isInteger(product.unit_price) ||
      product.unit_price <= 0
    ) {
      throw new ApiError(422, 'Invalid product data')
    }

    const createdProduct = { ...product }
    mockProducts.push(createdProduct)
    return { ...createdProduct }
  }

  return request('/products', {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify(product),
  })
}

export async function updateProduct(sku, product) {
  const useMock = import.meta.env.VITE_USE_MOCK_API !== 'false'
  if (useMock) {
    const index = mockProducts.findIndex((existing) => existing.sku === sku)
    if (index === -1) {
      throw new ApiError(404, 'Product not found')
    }
    if (
      !product.name.trim() ||
      product.name.length > 100 ||
      !Number.isInteger(product.min_stock) ||
      product.min_stock < 0 ||
      !Number.isInteger(product.unit_price) ||
      product.unit_price <= 0
    ) {
      throw new ApiError(422, 'Invalid product data')
    }

    mockProducts[index] = { ...mockProducts[index], ...product }
    return { ...mockProducts[index] }
  }

  return request(`/products/${encodeURIComponent(sku)}`, {
    method: 'PUT',
    headers: authHeaders(),
    body: JSON.stringify(product),
  })
}

export async function stockMovement(type, sku, quantity) {
  const useMock = import.meta.env.VITE_USE_MOCK_API !== 'false'
  if (useMock) {
    if (!Number.isInteger(quantity) || quantity <= 0) {
      throw new ApiError(422, 'Quantity must be greater than 0')
    }
    const product = mockProducts.find((item) => item.sku === sku)
    if (!product) {
      throw new ApiError(404, 'Product not found')
    }
    if (type === 'out' && quantity > product.stock) {
      throw new ApiError(409, 'Insufficient stock')
    }

    product.stock += type === 'in' ? quantity : -quantity
    return { sku: product.sku, stock: product.stock }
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
    const index = mockProducts.findIndex((product) => product.sku === sku)
    if (index === -1) {
      throw new ApiError(404, 'Product not found')
    }
    mockProducts.splice(index, 1)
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

export async function uploadSalesCsv(file) {
  const useMock = import.meta.env.VITE_USE_MOCK_API !== 'false'
  if (useMock) {
    if (!file || !file.name.toLowerCase().endsWith('.csv')) {
      throw new ApiError(422, 'File must be a .csv')
    }
    return { rows_imported: 120 }
  }

  const formData = new FormData()
  formData.append('file', file)

  const response = await fetch(`${API_BASE_URL}/sales/upload`, {
    method: 'POST',
    headers: authHeaders(),
    body: formData,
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
    const error = new ApiError(
      response.status,
      data?.detail || `Request failed with status ${response.status}`,
    )
    if (Array.isArray(data?.rows)) {
      error.rows = data.rows
    }
    throw error
  }

  return data
}

export async function createForecast(sku) {
  const useMock = import.meta.env.VITE_USE_MOCK_API !== 'false'
  if (useMock) {
    if (!mockProducts.some((product) => product.sku === sku)) {
      throw new ApiError(404, 'Product not found')
    }
    return { job_id: `mock-job-${sku}`, status: 'pending' }
  }

  return request('/forecasts', {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({ sku }),
  })
}

export async function getForecast(jobId) {
  const useMock = import.meta.env.VITE_USE_MOCK_API !== 'false'
  if (useMock) {
    const sku = jobId.replace(/^mock-job-/, '') || 'SKU-001'
    return {
      job_id: jobId,
      status: 'completed',
      result: {
        sku,
        forecast_qty: 24,
        suggested_qty: 19,
        explanation: 'Nhu cầu ổn định dựa trên 4 tuần gần nhất.',
      },
      error_message: null,
    }
  }

  return request(`/forecasts/${encodeURIComponent(jobId)}`, {
    headers: authHeaders(),
  })
}
