
const apiUrl = new URL(window.location.href);
apiUrl.port = import.meta.env.VITE_API_PORT || "8000";

export async function getChecklists(userId, signal) {
  const url = new URL("/checklists", apiUrl);
  url.searchParams.set("user_id", userId);

  const response = await fetch(url, { signal });

  if (!response.ok) {
    throw new Error("Не удалось загрузить чек-листы");
  }

  return response.json();
}

export async function setStepCompleted(userId, stepId, completed) {
  const url = new URL(`/checklists/steps/${stepId}`, apiUrl);
  url.searchParams.set("user_id", userId);

  const response = await fetch(url, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ completed }),
  });

  if (!response.ok) {
    throw new Error("Не удалось сохранить выполнение шага");
  }

  return response.json();
}
