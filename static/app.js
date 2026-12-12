const $ = (selector, root = document) => root.querySelector(selector);
const tokenKey = "intertech-player-token";
let token = localStorage.getItem(tokenKey) || "";
let nickname = "";
let selectedTalent = null;
let talents = [];
let names = null;
let namesRequest = 0;

async function api(url, options = {}) {
  const headers = { ...options.headers };
  if (token) headers["X-Player-Token"] = token;
  const response = await fetch(url, { ...options, headers });
  const data = await response.json();
  if (!response.ok) {
    const error = new Error(data.error || "Une erreur est survenue.");
    error.status = response.status;
    throw error;
  }
  return data;
}

function showToast(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.add("visible");
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => toast.classList.remove("visible"), 3500);
}

function errorIn(form, message) {
  $(".form-error", form).textContent = message;
}

function expirePlayer() {
  if (!token) return;
  token = "";
  nickname = "";
  localStorage.removeItem(tokenKey);
  if ($("#guess-dialog").open) $("#guess-dialog").close();
  if (!$("#join-dialog").open) $("#join-dialog").showModal();
  errorIn($("#join-form"), "Les joueurs ont été réinitialisés. Choisis à nouveau ton pseudo.");
  updatePlayer();
}

function normalizeName(value) {
  return value.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}

function renderNameSuggestions() {
  const list = $("#name-suggestions");
  const status = $("#name-suggestions-status");
  list.replaceChildren();
  if (names === null) return;
  const query = normalizeName($("#guess-name").value).trim();
  if (!query) {
    status.textContent = "";
    return;
  }
  const words = query.split(/\s+/);
  const matches = names.filter(name => {
    const normalized = normalizeName(name);
    return words.every(word => normalized.includes(word));
  }).slice(0, 8);
  matches.forEach(name => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = name;
    button.addEventListener("click", () => {
      $("#guess-name").value = name;
      list.replaceChildren();
      status.textContent = "";
      $("#guess-name").focus();
    });
    list.append(button);
  });
  status.textContent = matches.length ? "" : "Aucune suggestion. Tu peux saisir le nom librement.";
}

async function loadNames() {
  const requestId = ++namesRequest;
  names = null;
  $("#name-suggestions").replaceChildren();
  $("#name-suggestions-status").textContent = "Chargement des suggestions…";
  try {
    const loadedNames = await api("/api/names");
    if (requestId !== namesRequest || !$("#guess-dialog").open) return;
    names = loadedNames;
    renderNameSuggestions();
  } catch (error) {
    if (requestId === namesRequest && $("#guess-dialog").open) {
      $("#name-suggestions-status").textContent = `Suggestions indisponibles : ${error.message}. Tu peux saisir le nom librement.`;
    }
  }
}

function updatePlayer() {
  $("#join-button").textContent = nickname ? `Salut, ${nickname} ↗` : "Choisir mon pseudo ↗";
  const found = talents.filter(t => t.found).length;
  $("#progress-label").textContent = nickname
    ? `${found} / ${talents.length} talent${talents.length === 1 ? "" : "s"} trouvé${found === 1 ? "" : "s"}`
    : "Choisis un pseudo pour jouer";
}

function renderTalents() {
  const list = $("#talent-list");
  list.replaceChildren();
  $("#talent-count").textContent = String(talents.length).padStart(2, "0");
  if (!talents.length) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = "Les talents arrivent bientôt.";
    list.append(empty);
  }
  talents.forEach((talent, index) => {
    const card = document.createElement("button");
    card.type = "button";
    card.className = `talent-card${talent.found ? " found" : ""}`;
    const top = document.createElement("div");
    top.className = "talent-top";
    const number = document.createElement("span");
    number.textContent = `TALENT ${String(index + 1).padStart(2, "0")}`;
    const icon = document.createElement("span");
    icon.className = "talent-icon";
    icon.textContent = talent.found ? "✓" : "✳";
    top.append(number, icon);
    const description = document.createElement("p");
    description.textContent = `« ${talent.specialty} »`;
    const bottom = document.createElement("div");
    bottom.className = "talent-bottom";
    bottom.textContent = talent.found ? "TALENT TROUVÉ ✓" : "J'AI UNE IDÉE  ↗";
    card.append(top, description, bottom);
    card.addEventListener("click", () => {
      if (!token) {
        $("#join-dialog").showModal();
      } else if (talent.found) {
        showToast("Tu as déjà trouvé ce talent !");
      } else {
        selectedTalent = talent;
        $(".guess-specialty").textContent = `« ${talent.specialty} »`;
        $("#guess-form").reset();
        errorIn($("#guess-form"), "");
        $("#guess-dialog").showModal();
        loadNames();
      }
    });
    list.append(card);
  });
  updatePlayer();
}

async function refresh() {
  try {
    talents = await api("/api/talents");
  } catch (error) {
    if (error.status !== 401) throw error;
    expirePlayer();
    talents = await api("/api/talents");
  }
  renderTalents();
}

$("#join-button").addEventListener("click", () => {
  if (nickname) {
    $("#jeu").scrollIntoView({ behavior: "smooth" });
  } else {
    $("#join-dialog").showModal();
  }
});
document.querySelectorAll("[data-close]").forEach(button => button.addEventListener("click", () => button.closest("dialog").close()));
$("#guess-name").addEventListener("input", renderNameSuggestions);

$("#join-form").addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.currentTarget;
  errorIn(form, "");
  try {
    const result = await api("/api/players", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ nickname: $("#nickname").value })
    });
    token = result.token;
    nickname = result.nickname;
    localStorage.setItem(tokenKey, token);
    $("#join-dialog").close();
    await refresh();
    $("#jeu").scrollIntoView({ behavior: "smooth" });
    showToast(`Bienvenue dans le jeu, ${nickname} !`);
  } catch (error) {
    errorIn(form, error.message);
  }
});

$("#guess-form").addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.currentTarget;
  errorIn(form, "");
  try {
    const result = await api(`/api/talents/${selectedTalent.id}/guess`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: $("#guess-name").value })
    });
    if (!result.correct) {
      errorIn(form, "Ce n'est pas la bonne personne. Continue à chercher !");
      return;
    }
    $("#guess-dialog").close();
    await refresh();
    showToast(result.already_found ? "Talent déjà trouvé !" : "Bravo, un talent de trouvé ! +1 point");
  } catch (error) {
    if (error.status === 401) expirePlayer();
    else errorIn(form, error.message);
  }
});

async function start() {
  if (token) {
    try {
      nickname = (await api("/api/me")).nickname;
    } catch (error) {
      if (error.status === 401) {
        token = "";
        localStorage.removeItem(tokenKey);
      } else {
        showToast(error.message);
      }
    }
  }
  try {
    await refresh();
  } catch (error) {
    showToast(`Impossible de charger le jeu : ${error.message}`);
    $("#talent-list").textContent = "Impossible de charger les talents. Recharge la page.";
  }
  if (!token && !$("#join-dialog").open) $("#join-dialog").showModal();
}

start();
setInterval(() => refresh().catch(error => showToast(`Actualisation impossible : ${error.message}`)), 15000);
