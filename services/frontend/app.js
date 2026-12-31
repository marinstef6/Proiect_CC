const API_BASE = "/api";
const $ = (id) => document.getElementById(id);
const TOKEN_KEY = "popcorn-participant-v1";
const NICKNAME_KEY = "popcorn-nickname";

let participantId = null;
let currentRoomCode = null;
let roomState = null;
let generation = 0;
let busy = false;
let refreshing = false;
let requestNumber = 0;
let storageAvailable = true;

// Identificator unic pentru browser
function getParticipantId() {
  let saved;

  try {
    saved = localStorage.getItem(TOKEN_KEY);
  } catch {
    storageAvailable = false;
  }

  if (/^[a-f0-9]{64}$/.test(saved || "")) return saved;

  const bytes = new Uint8Array(32);
  crypto.getRandomValues(bytes);

  const token = Array.from(
    bytes,
    b => b.toString(16).padStart(2, "0")
  ).join("");

  try {
    localStorage.setItem(TOKEN_KEY, token);
  } catch {
    storageAvailable = false;
  }

  return token;
}

// Salvare nickname
function getNickname() {
  const name = $("participant-name").value.trim();

  if (!name || name.length > 40) {
    throw new Error(
      "Introdu un nickname de maximum 40 de caractere."
    );
  }

  try {
    localStorage.setItem(NICKNAME_KEY, name);
  } catch {}

  return name;
}

// Resetare formular film
function clearMovieForm() {
  for (const id of [
    "new-movie-title",
    "movie-genre",
    "movie-year",
    "movie-duration",
    "movie-poster"
  ]) {
    $(id).value = "";
  }
}

// Comunicare cu backend-ul
async function api(path, method = "GET", data = undefined) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 10000);

  try {
    const headers = {
      "X-Participant-ID": participantId
    };

    if (data !== undefined) {
      headers["Content-Type"] = "application/json";
    }

    const response = await fetch(API_BASE + path, {
      method,
      headers,
      cache: "no-store",
      signal: controller.signal,
      ...(data === undefined ? {} : {
        body: JSON.stringify(data)
      }),
    });

    let result;

    try {
      result = await response.json();
    } catch {
      result = null;
    }

    if (!response.ok) {
      const detail = result && typeof result.detail === "string"
        ? result.detail
        : null;

      throw new Error(
        detail || "Cererea nu a reușit (" + response.status + ")."
      );
    }

    if (!result) {
      throw new Error("Răspuns invalid de la server.");
    }

    return result;

  } catch (e) {
    if (e.name === "AbortError") {
      throw new Error(
        "Serverul răspunde prea lent. Încearcă din nou."
      );
    }

    throw e;

  } finally {
    clearTimeout(timer);
  }
}

// Informatii backend
async function loadInfo() {
  try {
    const data = await api("/info");

    $("version-badge").textContent =
      "Backend v" + data.version +
      " | Fault mode: " + data.fault_mode;

  } catch {
    $("version-badge").textContent =
      "Backend indisponibil temporar";
  }
}

// Actualizare link camera
function updateUrl(code) {
  const url = new URL(location.href);

  if (code) {
    url.searchParams.set("room", code);
  } else {
    url.searchParams.delete("room");
  }

  history.replaceState(null, "", url);
}

// Afisare camera
function showRoomView() {
  $("entry-section").classList.add("hidden");
  $("room-section").classList.remove("hidden");

  updateUrl(currentRoomCode);
}

// Parasire camera
function leaveRoom() {
  generation++;
  requestNumber++;

  currentRoomCode = null;
  roomState = null;
  busy = false;
  refreshing = false;

  $("room-section").classList.add("hidden");
  $("entry-section").classList.remove("hidden");

  $("room-error").textContent = "";
  $("room-message").textContent = "";
  $("entry-error").textContent = "";

  clearMovieForm();
  updateUrl(null);
  updateButtons();
}

// Gestionarea butoanelor
function updateButtons() {
  $("create-button").disabled = busy;
  $("join-button").disabled = busy;

  const room = roomState?.room;

  if (!room) return;

  const active = !room.legacy && !room.voting_closed;

  $("add-movie-button").disabled = busy || !active;

  $("movie-form").querySelectorAll("input, select")
    .forEach(input => {
      input.disabled = busy || !active;
    });

  $("close-voting-button").disabled = busy || !active;

  $("new-round-button").disabled =
    busy || !room.voting_closed || !roomState.winner;

  $("refresh-button").disabled = busy || refreshing;

  document.querySelectorAll("[data-movie-action]")
    .forEach(button => {
      button.disabled =
        busy || button.dataset.blocked === "true";
    });
}

async function openRoom(code) {
  generation++;
  requestNumber++;

  currentRoomCode = code;
  roomState = null;

  $("room-error").textContent = "";
  $("room-message").textContent = "";

  const data = await api(
    "/rooms/" + encodeURIComponent(code)
  );

  roomState = data;

  renderRoom();
  showRoomView();
}

// Creare camera cu nickname
async function createRoom(event) {
  event.preventDefault();

  if (busy) return;

  const name = $("new-room-name").value.trim();

  if (!name) return;

  $("entry-error").textContent = "";

  busy = true;
  updateButtons();

  try {
    const nickname = getNickname();

    const room = await api("/rooms", "POST", {
      name,
      nickname
    });

    await openRoom(room.code);

    $("new-room-name").value = "";

  } catch (e) {
    currentRoomCode = null;
    $("entry-error").textContent = e.message;

  } finally {
    busy = false;
    updateButtons();
  }
}

// Intrare in camera
async function joinRoom(event) {
  event?.preventDefault();

  if (busy) return;

  const code = $("join-room-code").value
    .trim()
    .toUpperCase();

  if (!/^[A-Z0-9]{6}$/.test(code)) {
    $("entry-error").textContent =
      "Introdu un cod de șase caractere.";

    return;
  }

  $("entry-error").textContent = "";

  busy = true;
  updateButtons();

  try {
    const nickname = getNickname();

    await api(
      "/rooms/" + encodeURIComponent(code) + "/join",
      "POST",
      { nickname }
    );

    await openRoom(code);

  } catch (e) {
    currentRoomCode = null;
    $("entry-error").textContent = e.message;

  } finally {
    busy = false;
    updateButtons();
  }
}

// Lista participantilor si progresul votarii
function renderParticipants(data) {
  const participants = data.participants || [];
  const count = data.participant_count || 0;
  const voted = data.voted_count || 0;

  $("participants-panel").classList.toggle(
    "hidden",
    data.room.legacy
  );

  $("participant-progress-text").textContent =
    voted + " din " + count + " participanți au votat";

  $("participant-progress").max = count || 1;
  $("participant-progress").value = voted;

  const list = $("participants-list");
  list.replaceChildren();

  participants.forEach(person => {
    const li = document.createElement("li");

    li.className = "participant-item";

    const name = document.createElement("span");

    name.textContent =
      person.nickname +
      (person.is_me ? " (tu)" : "") +
      (person.is_host ? " · Gazdă" : "");

    const status = document.createElement("span");

    status.className =
      "badge" + (person.has_voted ? " status-open" : "");

    status.textContent = person.has_voted
      ? "A votat"
      : "În așteptare";

    li.append(name, status);
    list.append(li);
  });
}

// Afis film
function createPoster(movie) {
  const frame = document.createElement("div");

  frame.className = "poster";

  const fallback = document.createElement("span");

  fallback.textContent = "🎬";
  fallback.className = "poster-fallback";

  frame.append(fallback);

  if (movie.poster_url) {
    try {
      const url = new URL(movie.poster_url);

      if (url.protocol === "https:") {
        const img = document.createElement("img");

        img.alt = "Afiș pentru " + movie.title;
        img.loading = "lazy";
        img.referrerPolicy = "no-referrer";

        img.addEventListener("load", () => {
          fallback.hidden = true;
        });

        img.addEventListener("error", () => {
          img.remove();
          fallback.hidden = false;
        });

        img.src = url.href;

        frame.append(img);
      }

    } catch {}
  }

  return frame;
}

// Afisare camera, filme, voturi si rezultate
function renderRoom() {
  const data = roomState;
  const room = data.room;
  const closed = room.voting_closed;
  const active = !room.legacy && !closed;

  renderParticipants(data);

  $("room-title").textContent = room.name;
  $("room-code-display").textContent = room.code;

  $("role-badge").textContent = room.legacy
    ? "Arhivă"
    : data.is_host
      ? "Gazdă"
      : "Participant";

  $("round-display").textContent =
    "Runda " + room.round_number;

  $("voting-status").textContent = room.legacy
    ? "Doar consultare"
    : closed
      ? "Votare închisă"
      : "Votare deschisă";

  $("voting-status").classList.toggle(
    "status-open", active
  );

  $("legacy-note").classList.toggle(
    "hidden", !room.legacy
  );

  $("movie-form").classList.toggle(
    "hidden", !active
  );

  $("host-controls").classList.toggle(
    "hidden", !data.is_host || room.legacy
  );

  $("close-voting-button").classList.toggle(
    "hidden", closed
  );

  $("new-round-button").classList.toggle(
    "hidden", !closed
  );

  // Castigator
  $("winner-box").classList.toggle(
    "hidden", !data.winner
  );

  if (data.winner) {
    $("winner-label").textContent = closed
      ? "🏆 Câștigătorul rundei:"
      : "🏆 Lider provizoriu:";

    $("winner-title").textContent = data.winner.title;
    $("winner-votes").textContent = data.winner.votes;
  }

  // Gestionare egalitati
  const tied = data.tie_candidates || [];

  $("tie-box").classList.toggle(
    "hidden", tied.length < 2
  );

  if (tied.length > 1) {
    const films = tied.map(m => m.title).join(", ");

    $("tie-box").textContent = closed
      ? "Egalitate: " + films + ". " +
        (
          data.is_host
            ? "Alege câștigătorul dintre filmele aflate la egalitate."
            : "Gazda va alege câștigătorul."
        )
      : "Egalitate provizorie: " + films + ".";
  }

  const total = data.movies.reduce(
    (sum, m) => sum + m.votes, 0
  );

  $("vote-hint").textContent = room.legacy
    ? "Voturi din versiunea anterioară: " + total
    : closed
      ? "Voturi finale: " + total
      : total + " voturi înregistrate. " +
        (
          data.my_vote == null
            ? "Alege un film; ai un singur vot în această rundă."
            : "Ai votat. Poți schimba votul alegând alt film."
        );

  const list = $("movies-list");

  list.replaceChildren();

  if (!data.movies.length) {
    const empty = document.createElement("li");

    empty.className = "muted";
    empty.textContent = "Niciun film propus încă.";

    list.append(empty);
  }

  // Generare card pentru fiecare film
  data.movies.forEach(movie => {
    const li = document.createElement("li");

    li.className = "movie-item";

    const selected = movie.id === data.my_vote;
    const finalWinner =
      closed && data.winner?.id === movie.id;

    if (selected) {
      li.classList.add("selected-movie");
    }

    if (finalWinner) {
      li.classList.add("winning-movie");
    }

    // Afis
    li.append(createPoster(movie));

    const info = document.createElement("div");
    info.className = "movie-info";

    const title = document.createElement("strong");
    title.textContent = movie.title;

    info.append(title);

    // Gen, an si durata
    const details = [
      movie.genre,
      movie.release_year,
      movie.duration_minutes
        ? movie.duration_minutes + " min"
        : null
    ].filter(Boolean);

    if (details.length) {
      const meta = document.createElement("span");

      meta.className = "movie-meta";
      meta.textContent = details.join(" · ");

      info.append(meta);
    }

    // Autorul propunerii
    const proposed = document.createElement("span");

    proposed.className = "movie-meta";

    proposed.textContent = movie.proposed_by_name
      ? "Propus de " + movie.proposed_by_name
      : "Autor neînregistrat";

    info.append(proposed);

    // Numar voturi
    const votes = document.createElement("span");

    votes.className = "movie-votes";

    votes.textContent =
      movie.votes + " voturi" +
      (selected ? " · Votul tău" : "");

    info.append(votes);

    // Bara de progres
    const progress = document.createElement("progress");

    progress.max = total || 1;
    progress.value = movie.votes;

    progress.setAttribute(
      "aria-label",
      "Proporția voturilor pentru " + movie.title
    );

    info.append(progress);
    li.append(info);

    const actions = document.createElement("div");

    actions.className = "movie-actions";

    // Buton votare
    if (
      active ||
      (
        closed &&
        tied.some(m => m.id === movie.id) &&
        data.is_host
      )
    ) {
      const button = document.createElement("button");

      button.type = "button";
      button.dataset.movieAction = "true";

      button.dataset.blocked =
        String(active && selected);

      button.textContent = active
        ? selected
          ? "✓ Votat"
          : data.my_vote == null
            ? "Votează"
            : "Schimbă votul"
        : "Alege câștigător";

      if (active && selected) {
        button.classList.add("secondary");
      }

      button.addEventListener("click", () => {
        if (active) {
          voteMovie(movie.id);
        } else {
          chooseWinner(movie.id);
        }
      });

      actions.append(button);
    }

    // Buton stergere film
    if (movie.can_delete) {
      const remove = document.createElement("button");

      remove.type = "button";
      remove.className = "danger-button";
      remove.dataset.movieAction = "true";
      remove.textContent = "Șterge";

      remove.addEventListener("click", () => {
        deleteMovie(movie.id);
      });

      actions.append(remove);
    }

    if (actions.children.length) {
      li.append(actions);
    }

    list.append(li);
  });

  updateButtons();
}

// Actualizare automata a camerei
async function refreshRoom({
  silent = false,
  force = false
} = {}) {
  if (
    !currentRoomCode ||
    (!force && (refreshing || busy))
  ) return;

  const code = currentRoomCode;
  const seq = ++requestNumber;
  const turn = generation;

  refreshing = true;
  updateButtons();

  try {
    const data = await api(
      "/rooms/" + encodeURIComponent(code)
    );

    if (
      turn !== generation ||
      seq !== requestNumber
    ) return;

    if (
      JSON.stringify(data) !== JSON.stringify(roomState)
    ) {
      roomState = data;
      renderRoom();
    }

    $("poll-status").textContent =
      "● Actualizare la 3 sec.";

    return true;

  } catch (e) {
    if (
      turn !== generation ||
      seq !== requestNumber
    ) return;

    $("poll-status").textContent =
      "Actualizare temporar indisponibilă";

    if (!silent) {
      $("room-error").textContent = e.message;
    }

  } finally {
    if (
      turn === generation &&
      seq === requestNumber
    ) {
      refreshing = false;
      updateButtons();
    }
  }
}

// Executarea actiunilor asupra camerei
async function mutate(suffix, payload, success) {
  if (busy || !currentRoomCode || !roomState) {
    return false;
  }

  const turn = generation;
  const code = currentRoomCode;

  busy = true;
  requestNumber++;
  refreshing = false;

  $("room-error").textContent = "";
  $("room-message").textContent = "";

  updateButtons();

  try {
    await api(
      "/rooms/" + encodeURIComponent(code) + suffix,
      "POST",
      {
        ...payload,
        round_number: roomState.room.round_number
      }
    );

    if (turn !== generation) return false;

    await refreshRoom({
      force: true,
      silent: true
    });

    if (turn !== generation) return false;

    $("room-message").textContent = success;

    return true;

  } catch (e) {
    if (turn !== generation) return false;

    $("room-error").textContent = e.message;

    await refreshRoom({
      force: true,
      silent: true
    });

    return false;

  } finally {
    if (turn === generation) {
      busy = false;
      updateButtons();
    }
  }
}

// Adaugare film cu detalii
async function addMovie(event) {
  event.preventDefault();

  const title = $("new-movie-title").value.trim();

  if (!title) return;

  const genre =
    $("movie-genre").value.trim() || null;

  const year =
    $("movie-year").value;

  const duration =
    $("movie-duration").value;

  const poster =
    $("movie-poster").value.trim() || null;

  const payload = {
    title,
    genre,
    release_year: year ? Number(year) : null,
    duration_minutes: duration ? Number(duration) : null,
    poster_url: poster
  };

  if (
    await mutate(
      "/movies",
      payload,
      "Film adăugat."
    )
  ) {
    clearMovieForm();
  }
}

// Stergere film
function deleteMovie(movieId) {
  if (confirm("Ștergi această propunere?")) {
    return mutate(
      "/movies/" + movieId + "/delete",
      {},
      "Filmul a fost șters."
    );
  }
}

// Votare sau schimbarea votului
function voteMovie(movieId) {
  return mutate(
    "/movies/" + movieId + "/vote",
    {},
    "Votul tău a fost salvat."
  );
}

// Inchidere votare
function closeVoting() {
  if (confirm("Închizi votarea pentru această rundă?")) {
    return mutate(
      "/close",
      {},
      "Votarea a fost închisă."
    );
  }
}

// Alegere castigator
function chooseWinner(movieId) {
  return mutate(
    "/winner",
    { movie_id: movieId },
    "Câștigătorul a fost ales."
  );
}

// Runda noua
function newRound() {
  if (
    confirm(
      "Începi o rundă nouă? Voturile vor fi resetate, iar filmele rămân."
    )
  ) {
    return mutate(
      "/new-round",
      {},
      "Rundă nouă. Puteți vota din nou!"
    );
  }
}

// Copiere text
async function copyText(value, message) {
  try {
    if (!navigator.clipboard) {
      throw new Error("Clipboard indisponibil");
    }

    await navigator.clipboard.writeText(value);

    $("room-message").textContent = message;

  } catch {
    window.prompt("Copiază manual:", value);
  }
}

// Distribuire camera
function shareRoom() {
  if (!currentRoomCode) return;

  const url = new URL(location.href);

  url.searchParams.set("room", currentRoomCode);
  url.hash = "";

  return copyText(
    url.href,
    "Link copiat. Trimite-l prietenilor care pot accesa aplicația."
  );
}

// Evenimente interfata
$("create-form").addEventListener("submit", createRoom);
$("join-form").addEventListener("submit", joinRoom);
$("movie-form").addEventListener("submit", addMovie);

$("leave-button").addEventListener("click", leaveRoom);

$("refresh-button").addEventListener(
  "click",
  () => refreshRoom()
);

$("copy-code").addEventListener(
  "click",
  () => copyText(currentRoomCode, "Cod copiat.")
);

$("copy-link").addEventListener("click", shareRoom);

$("close-voting-button").addEventListener(
  "click",
  closeVoting
);

$("new-round-button").addEventListener(
  "click",
  newRound
);

// Initializare aplicatie
try {
  participantId = getParticipantId();

  if (!storageAvailable) {
    $("entry-error").textContent =
      "Stocarea browserului este blocată; identitatea se poate pierde la reîncărcare.";
  }

  try {
    $("participant-name").value =
      localStorage.getItem(NICKNAME_KEY) || "";
  } catch {}

  loadInfo();

  setInterval(
    () => refreshRoom({ silent: true }),
    3000
  );

  setInterval(loadInfo, 15000);

  // Intrare prin link
  const invite = new URL(location.href)
    .searchParams.get("room");

  if (invite) {
    $("join-room-code").value = invite.toUpperCase();

    if ($("participant-name").value.trim()) {
      joinRoom();
    } else {
      $("participant-name").focus();
    }
  }

} catch {
  $("entry-error").textContent =
    "Browserul nu poate genera identificatorul participantului.";

  $("create-button").disabled = true;
  $("join-button").disabled = true;
}