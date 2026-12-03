const lines = document.getElementById("lines");
const template = document.getElementById("line");

function updateTotal() {
  let total = 0;
  lines.querySelectorAll(".line").forEach(row => {
    const option = row.querySelector("select").selectedOptions[0];
    total += Number(option.dataset.price || 0) * Number(row.querySelector("input").value || 0);
  });
  total *= 1 - Number(document.getElementById("discount").value || 0) / 100;
  document.getElementById("total").textContent = total.toFixed(2);
}

function addLine() {
  const row = template.content.firstElementChild.cloneNode(true);
  row.querySelector("button").onclick = () => { row.remove(); updateTotal(); };
  lines.appendChild(row);
  return row;
}

document.getElementById("add").onclick = addLine;
document.getElementById("bill").addEventListener("input", updateTotal);
document.getElementById("scan").addEventListener("keydown", event => {
  if (event.key !== "Enter") return;
  event.preventDefault();
  const code = event.target.value.trim();
  const match = [...template.content.querySelectorAll("option")]
    .find(o => o.dataset.barcode && o.dataset.barcode === code);
  event.target.value = "";
  if (!match) { alert("No sellable product has barcode " + code); return; }
  const rows = [...lines.querySelectorAll(".line")];
  const same = rows.find(r => r.querySelector("select").value === match.value);
  if (same) {
    same.querySelector("input").value = Number(same.querySelector("input").value) + 1;
  } else {
    const empty = rows.find(r => !r.querySelector("select").value) || addLine();
    empty.querySelector("select").value = match.value;
  }
  updateTotal();
});
addLine();
