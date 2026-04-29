


export function waitForSocketOpen(ws: WebSocket): Promise<void> {
  return new Promise((resolve, reject) => {
    ws.onopen  = () => resolve();
    ws.onerror = (err) => reject(err);
  });
}