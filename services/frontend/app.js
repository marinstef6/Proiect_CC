const API_BASE = "/api";
let currentRoomCode = null;

async function loadInfo() {
  try {
    const res = await fetch(`${API_BASE}/info`);
    const data = await res.json();
    document.getElementById("version-badge").textContent =
      `Backend v${data.version} | Fault mode: ${data.fault_mode}`;
  } catch {
    document.getElementById("version-badge").textContent = "Backend indisponibil";
  }
}

async function createRoom() {
  const name = document.getElementById("new-room-name").value.trim();
  const errEl = document.getElementById("entry-error");
  errEl.textContent = "";
  if (!name) {
    errEl.textContent = "Introdu un nume pentru cameră.";
    return;
  }
  try {
    const res = await fetch(`${API_BASE}/rooms`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    });
    if (!res.ok) throw new Error("Eroare la crearea camerei.");
    const room = await res.json();
    currentRoomCode = room.code;
    showRoomView();
    await refreshRoom();
  } catch (e) {
    errEl.textContent = e.message;
  }
}

async function joinRoom() {
  const code = document.getElementById("join-room-code").value.trim().toUpperCase();
  const errEl = document.getElementById("entry-error");
  errEl.textContent = "";
  if (!code) {
    errEl.textContent = "Introdu codul camerei.";
    return;
  }
  currentRoomCode = code;
  const ok = await refreshRoom(true);
  if (ok) showRoomView();
}

function showRoomView() {
  document.getElementById("entry-section").classList.add("hidden");
  document.getElementById("room-section").classList.remove("hidden");
}

function leaveRoom() {
  currentRoomCode = null;
  document.getElementById("room-section").classList.add("hidden");
  document.getElementById("entry-section").classList.remove("hidden");
  document.getElementById("entry-error").textContent = "";
  document.getElementById("room-error").textContent = "";
}

async function refreshRoom(fromEntry = false) {
  const errEl = document.getElementById(fromEntry ? "entry-error" : "room-error");
  errEl.textContent = "";
  try {
    const res = await fetch(`${API_BASE}/rooms/${currentRoomCode}`);
    if (!res.ok) throw new Error("Camera nu a fost găsită.");
    const data = await res.json();

    document.getElementById("room-title").textContent = data.room.name;
    document.getElementById("room-code-display").textContent = data.room.code;

    const winnerBox = document.getElementById("winner-box");
    if (data.winner) {
      winnerBox.classList.remove("hidden");
      document.getElementById("winner-title").textContent = data.winner.title;
      document.getElementById("winner-votes").textContent = data.winner.votes;
    } else {
      winnerBox.classList.add("hidden");
    }

    const list = document.getElementById("movies-list");
    list.innerHTML = "";
    data.movies.forEach((m) => {
      const li = document.createElement("li");
      li.className = "movie-item";
      li.innerHTML = `
        <div class="movie-info">
          <strong>${m.title}</strong>
          <span class="movie-votes">${m.votes} voturi</span>
        </div>
        <button onclick="voteMovie(${m.id})">👍 Votează</button>
      `;
      list.appendChild(li);
    });
    return true;
  } catch (e) {
    errEl.textContent = e.message;
    return false;
  }
}

async function addMovie() {
  const titleInput = document.getElementById("new-movie-title");
  const title = titleInput.value.trim();
  const errEl = document.getElementById("room-error");
  errEl.textContent = "";
  if (!title) {
    errEl.textContent = "Introdu titlul unui film.";
    return;
  }
  try {
    const res = await fetch(`${API_BASE}/rooms/${currentRoomCode}/movies`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title }),
    });
    if (!res.ok) throw new Error("Nu s-a putut adăuga filmul.");
    titleInput.value = "";
    await refreshRoom();
  } catch (e) {
    errEl.textContent = e.message;
  }
}

async function voteMovie(movieId) {
  const errEl = document.getElementById("room-error");
  errEl.textContent = "";
  try {
    const res = await fetch(`${API_BASE}/rooms/${currentRoomCode}/movies/${movieId}/vote`, {
      method: "POST",
    });
    if (!res.ok) throw new Error("Eroare la înregistrarea votului.");
    await refreshRoom();
  } catch (e) {
    errEl.textContent = e.message;
  }
}

loadInfo();