export default function Audit() {
  return (
    <section>
      <h1>Audit log</h1>
      <table data-testid="audit-log-table">
        <thead>
          <tr>
            <th>ID</th>
            <th>User</th>
            <th>Action</th>
            <th>Target</th>
            <th>Thoi gian</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td colSpan="5">Chua co du lieu</td>
          </tr>
        </tbody>
      </table>
    </section>
  )
}
