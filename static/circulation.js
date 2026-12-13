document.querySelector("#print")?.addEventListener("click", () => window.print());
const scan = document.querySelector("#scan");
if (scan) {
  const video = document.querySelector("#camera");
  const status = document.querySelector("#scan-status");
  const field = document.querySelector("#id_inventory");
  const label = scan.textContent;
  function stop() {
    video.srcObject?.getTracks().forEach(track => track.stop());
    video.srcObject = null;
    video.hidden = true;
    scan.textContent = label;
  }
  window.addEventListener("pagehide", stop);
  scan.addEventListener("click", async () => {
    if (video.srcObject) return stop();
    scan.disabled = true;
    try {
      const detector = new BarcodeDetector();
      video.srcObject = await navigator.mediaDevices.getUserMedia({video: {facingMode: "environment"}});
      video.hidden = false;
      await video.play();
      scan.disabled = false;
      scan.textContent = "Parar câmara";
      status.textContent = "";
      const stream = video.srcObject;
      while (stream === video.srcObject) {
        const [hit] = await detector.detect(video);
        if (hit && stream === video.srcObject) {
          stop();
          if (!hit.rawValue.trim() || hit.rawValue.length > field.maxLength) throw Error();
          field.value = hit.rawValue.trim();
          status.textContent = "Confirme o inventário antes da entrega.";
          field.focus();
          break;
        }
        await new Promise(resolve => setTimeout(resolve, 250));
      }
    } catch {
      stop();
      status.textContent = "Leitura indisponível. Use um leitor USB ou introduza o inventário.";
      field.focus();
    } finally { scan.disabled = false; }
  });
}
