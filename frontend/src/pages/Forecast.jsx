export default function Forecast() {
  return (
    <section>
      <h1>Du bao ton kho</h1>
      <label htmlFor="forecast-sku">SKU</label>
      <input id="forecast-sku" data-testid="forecast-sku" />
      <label htmlFor="forecast-file">File CSV</label>
      <input
        id="forecast-file"
        data-testid="forecast-csv-file"
        type="file"
        accept=".csv"
      />
      <button data-testid="forecast-submit" type="button">
        Chay du bao
      </button>
      <p data-testid="forecast-status">San sang</p>
    </section>
  )
}
