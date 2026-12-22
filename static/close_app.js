// Close app (the user's request, 2026-12-22), on every page: the app stops its database
// container and exits; the launcher's window then closes by itself. A page can't close a tab
// it didn't open, so the page says the app is closed and leaves the tab to the player.
const button = document.getElementById("close-app");

function showClosed(text) {
  const box = document.createElement("main");
  box.className = "closed";
  const h = document.createElement("h1");
  h.textContent = "The app is closed";
  const p = document.createElement("p");
  p.textContent = text;
  box.append(h, p);
  document.body.replaceChildren(box);
  document.title = "chess_training · closed";
}

button?.addEventListener("click", async () => {
  if (!confirm("Close the app? This stops the app and its database.")) return;
  button.disabled = true;
  button.textContent = "Closing…";
  try {
    // The header is the server's guard against other websites (see /api/shutdown).
    const res = await fetch("/api/shutdown", { method: "POST", headers: { "X-Chess-Training": "close" } });
    const body = await res.json();
    if (!res.ok) throw new Error(body.detail ?? `HTTP ${res.status}`);
    showClosed(
      body.database_stopped
        ? "The app and its database have stopped. You can close this tab."
        : "The app has stopped, but the database is still running (docker compose stop failed). You can close this tab.",
    );
  } catch (err) {
    button.disabled = false;
    button.textContent = "Close app";
    alert(`Couldn't close the app: ${err.message}`);
  }
});
