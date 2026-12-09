let t0 = null;
let t0Upload = null;

export function markUploadStart() {
  t0 = performance.now();
  return t0;
}

// T0 по ТЗ 7.1 — событие передачи последнего байта на клиенте
export function markUploaded() {
  t0Upload = performance.now();
  return t0Upload;
}

export function markFirstFrame() {
  const t1 = performance.now();
  const delta = t0Upload == null ? null : Math.round(t1 - t0Upload);
  return { t0: t0Upload, t1, delta };
}
