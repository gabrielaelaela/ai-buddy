const apiUrl = new URL(window.location.href);
apiUrl.port = "8000";

export async function getChecklists(signal) {
  const response = await fetch(new URL("/checklists", apiUrl), { signal });
  if (!response.ok) throw new Error("Не удалось загрузить чек-листы");
  return response.json();
}

export async function setStepCompleted(stepId, completed) {
  const response = await fetch(new URL(`/checklists/steps/${stepId}`, apiUrl), {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ completed }),
  });
  if (!response.ok) throw new Error("Не удалось сохранить выполнение шага");
  return response.json();
}
