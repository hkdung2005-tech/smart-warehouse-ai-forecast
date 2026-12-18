import { useEffect, useState } from 'react'
import { getProducts } from '../api'

export default function Products() {
  const [products, setProducts] = useState([])
  const [query, setQuery] = useState('')
  const role = localStorage.getItem('authRole')

  useEffect(() => {
    getProducts(query).then(setProducts).catch(console.error)
  }, [query])

  return (
    <section>
      <h1>San pham</h1>
      <input
        data-testid="product-search"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        placeholder="Tim theo SKU hoac ten"
      />
      {role === 'QUAN_LY' && (
        <button data-testid="product-add" type="button">
          Them san pham
        </button>
      )}
      <table data-testid="product-table">
        <thead>
          <tr>
            <th>SKU</th>
            <th>Ten</th>
            <th>Ton</th>
            <th>Ton toi thieu</th>
            <th>Don gia</th>
            {role === 'QUAN_LY' && <th>Thao tac</th>}
          </tr>
        </thead>
        <tbody>
          {products.map((product) => (
            <tr key={product.sku}>
              <td>{product.sku}</td>
              <td>{product.name}</td>
              <td>{product.stock}</td>
              <td>{product.min_stock}</td>
              <td>{product.unit_price}</td>
              {role === 'QUAN_LY' && (
                <td>
                  <button data-testid={`product-delete-${product.sku}`} type="button">
                    Xoa
                  </button>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}
