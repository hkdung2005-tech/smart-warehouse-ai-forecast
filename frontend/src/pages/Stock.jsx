import { useState } from 'react'
import { stockMovement } from '../api'

export default function Stock() {
  const [sku, setSku] = useState('')
  const [quantity, setQuantity] = useState('')
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)

  async function submit(type) {
    setError('')
    setResult(null)

    try {
      const data = await stockMovement(type, sku, Number(quantity))
      setResult(data)
    } catch (exception) {
      setError(exception.data?.detail || 'Co loi khi ghi phieu kho')
    }
  }

  return (
    <section>
      <h1>Phieu nhap/xuat</h1>
      <label htmlFor="stock-sku">SKU</label>
      <input
        id="stock-sku"
        data-testid="stock-sku"
        value={sku}
        onChange={(event) => setSku(event.target.value)}
      />
      <label htmlFor="stock-quantity">So luong</label>
      <input
        id="stock-quantity"
        data-testid="stock-quantity"
        type="number"
        value={quantity}
        onChange={(event) => setQuantity(event.target.value)}
      />
      <div className="actions">
        <button
          data-testid="stock-in-submit"
          type="button"
          onClick={() => submit('in')}
        >
          Nhap kho
        </button>
        <button
          data-testid="stock-out-submit"
          type="button"
          onClick={() => submit('out')}
        >
          Xuat kho
        </button>
      </div>
      {error && <p data-testid="stock-error" role="alert">{error}</p>}
      {result && (
        <p data-testid="stock-result">
          {result.sku}: ton moi {result.stock}
        </p>
      )}
    </section>
  )
}
