// Manus-free: notification.ts era template do Manus Notification Service.
// Removido. Stub mantido pra não quebrar systemRouter.ts (que importa
// notifyOwner — no-op que sempre resolve com sucesso).
export async function notifyOwner(_input: { title: string; content: string }): Promise<{ success: true }> {
  return { success: true };
}
