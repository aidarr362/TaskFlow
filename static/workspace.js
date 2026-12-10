"use strict";
const workspaceMenu = document.querySelector(".workspace-shell .mobile-menu");
const workspaceSidebar = document.getElementById("sidebar");
const openMenuLabel = workspaceMenu.getAttribute("aria-label");

function toggleWorkspaceNavigation(open) {
  workspaceSidebar.classList.toggle("open", open);
  workspaceMenu.setAttribute("aria-expanded", String(open));
  workspaceMenu.setAttribute("aria-label", open ? workspaceMenu.dataset.closeLabel : openMenuLabel);
}

workspaceMenu.addEventListener("click", () => {
  toggleWorkspaceNavigation(!workspaceSidebar.classList.contains("open"));
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape") toggleWorkspaceNavigation(false);
});
