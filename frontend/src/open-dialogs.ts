/*
 * The WatchFor dialogs open right now (native <dialog>s shown with showModal). A new dashboard builds every card anew,
 * so the strategy waits while one is open (0.7.1 review: a section that appears closed the editor with it).
 */

const shown = new Set<HTMLDialogElement>();

/** Shows a dialog as a modal and keeps it in the list while it is open. */
export function showDialog(d: HTMLDialogElement | null | undefined): void {
  if (!d || d.open) return;
  d.showModal();
  shown.add(d);
}

/** Whether any WatchFor dialog is open (closed or removed ones are dropped from the list). */
export function anyDialogOpen(): boolean {
  for (const d of shown) if (!d.open || !d.isConnected) shown.delete(d);
  return shown.size > 0;
}
