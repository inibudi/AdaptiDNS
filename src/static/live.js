const key = new URLSearchParams(location.search).get("view") || "dns";
const stream = new EventSource("/api/stream?view=" + encodeURIComponent(key));
const state = document.getElementById("state");
stream.onerror = () => state.textContent = "Sambungan terputus";
stream.onmessage = e => {
  const {rows, profiles, episodes} = JSON.parse(e.data);
  state.textContent = "Aktif · " + new Date().toISOString().slice(11,19);
  const counts = document.querySelectorAll("article span");
  counts[0].textContent = profiles;
  counts[1].textContent = episodes;
  const box = document.getElementById("records");
  if (!rows.length) {box.textContent = "Belum ada data.";return;}
  const table = document.createElement("table");
  const keys = Object.keys(rows[0]);
  function render(values, tag) {
    const tr = table.insertRow();
    for (const value of values) {
      const cell = document.createElement(tag);
      cell.textContent = value ?? "—";
      tr.appendChild(cell);
    }
  }
  render(keys,"th");
  for (const row of rows) render(keys.map(k=>row[k]),"td");
  box.replaceChildren(table);
};
