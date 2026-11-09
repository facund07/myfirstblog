// Усі запити до бекенду йдуть з підписаним initData від Telegram.
// Поза Telegram (лише для розробки, DEV_MODE=1 на сервері): ?dev=<id>&name=<імʼя>

const tg = window.Telegram?.WebApp;
const params = new URLSearchParams(location.search);

export function authHeader() {
  if (tg?.initData) return `tma ${tg.initData}`;
  const dev = params.get("dev");
  if (dev) return `dev ${dev}:${encodeURIComponent(params.get("name") || "Dev" + dev)}`;
  return "";
}

export const insideTelegram = () => Boolean(tg?.initData) || params.has("dev");

export async function call(path, body) {
  let res;
  try {
    res = await fetch(`/api/${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers: { Authorization: authHeader(), "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error("Немає звʼязку з сервером 😿");
  }
  const data = await res.json().catch(() => ({ error: "Щось пішло не так" }));
  if (!res.ok) throw new Error(data.error || "Щось пішло не так");
  return data;
}
