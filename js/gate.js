const TARGET_HASH = "79a2215a94896ae760c28c75c1cd8d85d40bed21f220547d215070cea7fcad80";

async function sha256(text) {
  const encoder = new TextEncoder();
  const data = encoder.encode(text.trim());
  const hashBuffer = await crypto.subtle.digest("SHA-256", data);
  const hashArray = Array.from(new Uint8Array(hashBuffer));
  return hashArray.map(b => b.toString(16).padStart(2, "0")).join("");
}

function toggleGate() {
  const gate = document.getElementById("secretGate");
  if (gate) {
    gate.classList.toggle("open");
    const input = document.getElementById("passInput");
    if (gate.classList.contains("open") && input) input.focus();
  }
}

async function checkPassphrase(event) {
  if (event) event.preventDefault();
  const input = document.getElementById("passInput");
  const errorEl = document.getElementById("gateError");
  if (!input) return;

  const val = input.value;
  if (!val) {
    errorEl.textContent = "合言葉を入力してください。";
    return;
  }

  const hashed = await sha256(val);
  if (hashed === TARGET_HASH) {
    const dirName = "s_" + hashed.slice(0, 16);
    window.location.href = `./${dirName}/index.html`;
  } else {
    errorEl.textContent = "合言葉が違うようです。";
    input.value = "";
  }
}