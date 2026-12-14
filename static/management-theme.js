const themeStorageKey = document.currentScript.dataset.themeKey || "rovuma-admin-theme";
const defaultTheme = document.currentScript.dataset.defaultTheme || "dark";
const themeRoot = document.documentElement;

function applyManagementTheme(theme) {
  themeRoot.dataset.managementTheme = theme;
}

try {
  const savedTheme = localStorage.getItem(themeStorageKey);
  applyManagementTheme(["light", "dark"].includes(savedTheme) ? savedTheme : defaultTheme);
} catch {
  applyManagementTheme(defaultTheme);
}

window.addEventListener("DOMContentLoaded", () => {
  const toggle = document.getElementById("management-theme-toggle");
  const label = toggle.querySelector(".theme-label");

  function updateThemeButton() {
    const nextTheme = themeRoot.dataset.managementTheme === "light" ? "Escuro" : "Claro";
    const description = `Activar modo ${nextTheme.toLowerCase()}`;
    label.textContent = nextTheme;
    toggle.setAttribute("aria-label", description);
    toggle.title = description;
  }

  toggle.addEventListener("click", () => {
    const theme = themeRoot.dataset.managementTheme === "light" ? "dark" : "light";
    applyManagementTheme(theme);
    updateThemeButton();
    try {
      if (localStorage.getItem(themeStorageKey) !== "off") {
        localStorage.setItem(themeStorageKey, theme);
      }
    } catch {
      // Changing the current page still works when storage is disabled.
    }
  });
  updateThemeButton();
  toggle.hidden = false;
  document.getElementById("more-theme")?.addEventListener("click", () => toggle.click());

  const remember = document.getElementById("remember-theme");
  if (!remember) return;
  const status = document.getElementById("storage-status");
  try {
    remember.checked = localStorage.getItem(themeStorageKey) !== "off";
    remember.disabled = false;
    status.textContent = "As alterações são guardadas automaticamente neste navegador.";
  } catch {
    return;
  }
  remember.addEventListener("change", () => {
    try {
      localStorage.setItem(themeStorageKey, remember.checked ? themeRoot.dataset.managementTheme : "off");
      status.textContent = remember.checked ? "Tema guardado." : "Apenas a escolha de não guardar o tema será mantida.";
    } catch {
      remember.checked = !remember.checked;
      status.textContent = "Não foi possível guardar esta opção.";
    }
  });
});
