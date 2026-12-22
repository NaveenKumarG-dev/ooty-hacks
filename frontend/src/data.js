const recordings = import.meta.glob(
  [
    "../../integration/phase6/examples/{model_ar35846_2019,firefighting_intervention}/{react,history,initial,prevent,contain}.json",
    "../../integration/phase6/inputs/{model_ar35846_2019,firefighting_intervention}.json",
  ],
  { query: "?url", import: "default", eager: true },
);
export const historical = "model_ar35846_2019";
export const samples = [historical, "firefighting_intervention"];
export const title = (s) =>
  s === historical
    ? "Arkansas · AR35846"
    : s.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
export const time = (s) =>
  new Date(s).toLocaleString("en-GB", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "UTC",
  }) + " UTC";
export const api = async (path, body, method) => {
  const token = sessionStorage.getItem("token");
  const response = await fetch("/api/v1/" + path, {
    method: method ?? (body ? "POST" : "GET"),
    headers: {
      ...(token ? { Authorization: "Bearer " + token } : {}),
      ...(body ? { "Content-Type": "application/json" } : {}),
    },
    body: JSON.stringify(body),
    keepalive: method === "DELETE",
    signal: AbortSignal.timeout(120000),
  });
  const data = await response.json().catch(() => null);
  if (!response.ok || !data)
    throw Error(
      data?.error?.message ||
        data?.detail ||
        "API unavailable (" + response.status + ")",
    );
  return data;
};
export function record(id, type) {
  const url =
    recordings[
      "../../integration/phase6/" +
        (type === "environment"
          ? "inputs/" + id
          : "examples/" + id + "/" + type) +
        ".json"
    ];
  if (!url) throw Error("No recording available for this scenario.");
  return fetch(url).then((r) => r.json());
}
export async function load(id, online) {
  const get = (type, path, body) =>
    online ? api(path, body) : record(id, type);
  const env = await get("environment", "scenarios/" + id + "/environment");
  const [forecast, risk] = await Promise.all([
    env.initial_fire_mask?.flat().some(Boolean)
      ? get("react", "react/forecast", { scenario_id: id })
      : null,
    get("prevent", "prevent/analyze", { scenario_id: id }),
  ]);
  return { env, forecast, risk };
}
export async function replay(id) {
  const [initial, history] = await Promise.all([
    record(id, "initial"),
    record(id, "history"),
  ]);
  const grid = initial.state.state_grid;
  return history.points.map((p) => {
    for (const [r, c, v] of p.delta?.changed_cells ?? []) grid[r][c] = v;
    return { ...p, state_grid: grid.map((row) => row.slice()) };
  });
}
