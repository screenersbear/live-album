/* Starts the window's frame (frame.js) with a way to ask the engine, the same way the app's page does (api.js). */
(() => {
  const token = new URLSearchParams(location.search).get("t") || "";
  async function api(path) {
    const response = await fetch(path, { headers: { "X-Token": token } });
    if (!response.ok) throw new Error(`The engine said ${response.status}`);
    return response.json();
  }
  window.LiveAlbumFrame.init({ api });
})();
