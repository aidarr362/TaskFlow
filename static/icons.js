"use strict";
const iconPaths = {
  layers: '<path d="m12 3 9 5-9 5-9-5 9-5Zm-9 9 9 5 9-5m-18 4 9 5 9-5"/>',
  board: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16m6-16v16"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  code: '<path d="m8 6-6 6 6 6m8-12 6 6-6 6m-2-15-4 18"/>',
  external: '<path d="M13 5h6v6m0-6-8 8m6 0v5H6V7h5"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M12 3l2 2 3 .4.7 2.8 2.3 1.8v4l-2.3 1.8-.7 2.8-3 .4-2 2-2-2-3-.4-.7-2.8L4 14v-4l2.3-1.8L7 5.4l3-.4 2-2Z"/>',
  logout: '<path d="M10 4H5v16h5m-1-8h12m-4-4 4 4-4 4"/>',
  home: '<path d="m3 10 9-7 9 7v10H3V10Zm6 10v-6h6v6"/>',
  chevron: '<path d="m9 6 6 6-6 6"/>',
  search: '<circle cx="10.5" cy="10.5" r="6"/><path d="m15 15 5 5"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  filter: '<path d="M4 7h16M7 12h10m-7 5h4"/>',
  sort: '<path d="M8 4v16m-4-4 4 4 4-4m2-10h6m-6 5h4m-4 5h2"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  trash: '<path d="M4 7h16m-10 4v6m4-6v6M6 7l1 14h10l1-14M9 7V4h6v3"/>',
  calendar: '<rect x="4" y="6" width="16" height="15" rx="2"/><path d="M8 3v6m8-6v6M4 11h16"/>',
  dots: '<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
  clock: '<circle cx="12" cy="12" r="8"/><path d="M12 7v5l3 2"/>',
  done: '<circle cx="12" cy="12" r="8"/><path d="m8 12 3 3 5-6"/>',
  inbox: '<path d="M5 4h14l2 10v5H3v-5L5 4Zm-2 10h5l2 3h4l2-3h5"/>',
  arrow: '<path d="M4 12h15m-6-6 6 6-6 6"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21v-2a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v2"/>',
};
function icon(name) {
  return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (iconPaths[name] || "") + "</svg>";
}
document.querySelectorAll("[data-icon]").forEach(element => {
  element.innerHTML = icon(element.dataset.icon);
});
