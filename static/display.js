const $ = selector => document.querySelector(selector);

function showToast(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.add("visible");
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => toast.classList.remove("visible"), 3500);
}

async function api(url, options = {}) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Une erreur est survenue.");
  return data;
}

async function refreshLeaderboard() {
  const ranking = await api("/api/leaderboard");
  const list = $("#leaderboard-list");
  list.replaceChildren();
  if (!ranking.length) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = "Le classement attend ses premiers joueurs. Scanne le QR code pour participer !";
    list.append(empty);
  }
  ranking.forEach((entry, index) => {
    const row = document.createElement("div");
    row.className = "rank-row";
    const rank = document.createElement("span");
    rank.className = "rank";
    rank.textContent = String(index + 1).padStart(2, "0");
    const name = document.createElement("strong");
    name.textContent = entry.nickname;
    const score = document.createElement("span");
    score.className = "score";
    score.textContent = `${entry.score} pt${entry.score === 1 ? "" : "s"}`;
    row.append(rank, name, score);
    list.append(row);
  });
}

$("#admin-open").addEventListener("click", () => $("#admin-dialog").showModal());
document.querySelector("[data-close]").addEventListener("click", () => $("#admin-dialog").close());
$("#admin-form").addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const error = form.querySelector(".form-error");
  error.textContent = "";
  if (!confirm("Remplacer tous les talents et remettre tous les scores à zéro ? Cette action est irréversible.")) return;
  const body = new FormData();
  body.append("file", $("#csv-file").files[0]);
  try {
    const result = await api("/api/admin/import", {
      method: "POST", headers: { "X-Admin-Password": $("#admin-password").value }, body
    });
    form.reset();
    $("#admin-dialog").close();
    await refreshLeaderboard();
    showToast(`${result.imported} talents importés.`);
  } catch (failure) {
    error.textContent = failure.message;
  }
});

function update() {
  refreshLeaderboard().catch(error => {
    $("#leaderboard-list").textContent = `Impossible de charger le classement : ${error.message}`;
  });
}

update();
setInterval(update, 15000);
