// Turns a pasted link into { source, trackId }, or null if it isn't allowed.
// Only the ID is kept, so tracking parameters like ?si= are thrown away.
function parseLink(input) {
  let url;
  try {
    url = new URL(String(input).trim());
  } catch {
    return null;
  }
  if (url.protocol !== "https:" && url.protocol !== "http:") return null;

  const host = url.hostname.replace(/^(www|m|music)\./, "");
  const parts = url.pathname.split("/").filter(Boolean);
  let id;

  if (host === "youtu.be") id = parts[0];
  if (host === "youtube.com") {
    if (parts[0] === "watch") id = url.searchParams.get("v");
    if (parts[0] === "shorts") id = parts[1];
  }
  if (id && /^[\w-]{11}$/.test(id)) return { source: "youtube", trackId: id };

  if (host === "open.spotify.com") {
    if (parts[0]?.startsWith("intl-")) parts.shift();
    if (parts[0] === "track" && /^[A-Za-z0-9]{22}$/.test(parts[1] ?? "")) {
      return { source: "spotify", trackId: parts[1] };
    }
  }
  return null;
}

module.exports = { parseLink };
