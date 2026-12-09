for (const image of document.querySelectorAll("[data-research-cover]")) {
  const hideUnavailableCover = () => { image.hidden = true; };
  image.addEventListener("error", hideUnavailableCover, { once: true });
  if (image.complete && image.naturalWidth === 0) hideUnavailableCover();
}
