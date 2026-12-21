const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
export const APPROVAL_THRESHOLD =
  Number(import.meta.env.VITE_APPROVAL_THRESHOLD) || 10_000_000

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
const mockPurchaseOrders = []
let nextMockPurchaseOrderId = 1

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

export async function getPurchaseOrders(status = '') {
  const useMock = import.meta.env.VITE_USE_MOCK_API !== 'false'
  if (useMock) {
    return mockPurchaseOrders
      .filter((order) => !status || order.status === status)
      .map((order) => ({ ...order }))
      .sort((first, second) => second.id - first.id)
  }

  const suffix = status ? `?status=${encodeURIComponent(status)}` : ''
  return request(`/purchase-orders${suffix}`, {
    headers: authHeaders(),
  })
}

export async function createPurchaseOrder(sku, quantity) {
  const useMock = import.meta.env.VITE_USE_MOCK_API !== 'false'
  if (useMock) {
    if (!Number.isInteger(quantity) || quantity <= 0) {
      throw new ApiError(422, 'Invalid quantity')
    }
    const product = mockProducts.find((item) => item.sku === sku)
    if (!product) {
      throw new ApiError(404, 'Product not found')
    }

    const totalValue = quantity * product.unit_price
    const order = {
      id: nextMockPurchaseOrderId++,
      sku: product.sku,
      quantity,
      unit_price: product.unit_price,
      total_value: totalValue,
      status: totalValue >= APPROVAL_THRESHOLD ? 'CHO_DUYET' : 'DA_DUYET',
      created_by: localStorage.getItem('authUsername') || 'manager1',
      approved_by: null,
      created_at: new Date().toISOString(),
    }
    mockPurchaseOrders.push(order)
    return { ...order }
  }

  return request('/purchase-orders', {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({ sku, quantity }),
  })
}

export async function transitionPurchaseOrder(id, action) {
  if (!['approve', 'reject', 'receive'].includes(action)) {
    throw new Error('Unsupported purchase order action')
  }

  const useMock = import.meta.env.VITE_USE_MOCK_API !== 'false'
  if (useMock) {
    const order = mockPurchaseOrders.find((item) => item.id === id)
    if (!order) {
      throw new ApiError(404, 'Purchase order not found')
    }
    if (action === 'approve' || action === 'reject') {
      if (localStorage.getItem('authRole') !== 'QUAN_LY') {
        throw new ApiError(403, 'Only manager can approve or reject orders')
      }
      if (order.status !== 'CHO_DUYET') {
        throw new ApiError(409, 'Order is not awaiting approval')
      }
      order.status = action === 'approve' ? 'DA_DUYET' : 'TU_CHOI'
      order.approved_by = localStorage.getItem('authUsername') || 'manager1'
    } else {
      if (order.status !== 'DA_DUYET') {
        throw new ApiError(409, 'Order is not approved')
      }
      const product = mockProducts.find((item) => item.sku === order.sku)
      if (!product) {
        throw new ApiError(404, 'Product not found')
      }
      product.stock += order.quantity
      order.status = 'DA_NHAP'
    }
    return { ...order }
  }

  return request(`/purchase-orders/${id}/${action}`, {
    method: 'POST',
    headers: authHeaders(),
  })
}

function authHeaders() {
  const token = localStorage.getItem('authToken')
  return token ? { Authorization: `Bearer ${token}` } : {}
}
