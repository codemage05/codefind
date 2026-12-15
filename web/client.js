async function request(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) throw new Error("Request failed");
  return response.json();
}

export function search(question) {
  return request("/api/search", {
    method: "POST",
    headers: {"Content-Type":"application/json"},
    body: JSON.stringify({question})
  });
}

export function readSymbol(id) {
  return request("/api/symbols/" + encodeURIComponent(id));
}
