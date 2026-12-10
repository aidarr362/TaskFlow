"use strict";
const app = document.querySelector(".app-shell");
const $ = id => document.getElementById(id);
const userId = Number(app.dataset.user);
const manager = app.dataset.manager === "true";
const statuses = [
  {key: "todo", title: gettext("К выполнению"), stat: gettext("К выполнению"), icon: "inbox"},
  {key: "in_progress", title: gettext("В работе"), stat: gettext("В работе"), icon: "clock"},
  {key: "done", title: gettext("Готово"), stat: gettext("Готово"), icon: "done"},
];
const priorities = {high: gettext("Высокий"), medium: gettext("Средний"), low: gettext("Низкий")};
const dateParts = new Intl.DateTimeFormat("en", {
  timeZone: app.dataset.timeZone, year: "numeric", month: "2-digit", day: "2-digit",
});
const monthNames = [
  gettext("Январь"), gettext("Февраль"), gettext("Март"), gettext("Апрель"),
  gettext("Май"), gettext("Июнь"), gettext("Июль"), gettext("Август"),
  gettext("Сентябрь"), gettext("Октябрь"), gettext("Ноябрь"), gettext("Декабрь"),
];
const state = {
  projects: [], categories: [], tasks: [], invitations: [], project: null, editor: null,
  view: "board", mine: false, overdue: false, selectedDay: todayKey(),
};
const editor = $("editor");
const form = $("editor-form");
let noticeTimer;
let draggedTask;

function element(tag, className, label) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (label !== undefined) node.textContent = label;
  return node;
}

function symbol(name) {
  const node = element("span");
  node.innerHTML = icon(name);
  return node;
}

function actionButton(name, title, action) {
  const button = element("button", "icon-button");
  button.type = "button";
  button.setAttribute("aria-label", title);
  button.title = title;
  button.append(symbol(name));
  button.addEventListener("click", action);
  return button;
}

function showNotice(message) {
  clearTimeout(noticeTimer);
  $("notice").textContent = message;
  $("notice").hidden = false;
  noticeTimer = setTimeout(() => {$("notice").hidden = true;}, 4500);
}

function explainError(data) {
  if (typeof data === "string") return data;
  return Object.values(data).flatMap(value => explainError(value)).join(" ");
}

async function request(path, method = "GET", payload) {
  const response = await fetch(path, {
    method,
    cache: "no-store",
    headers: {
      Accept: "application/json",
      ...(payload ? {"Content-Type": "application/json"} : {}),
      ...(method === "GET" ? {} : {"X-CSRFToken": document.querySelector(".account [name=csrfmiddlewaretoken]").value}),
    },
    body: payload ? JSON.stringify(payload) : undefined,
  });
  if (response.status === 204) return null;
  const data = await response.json();
  if (!response.ok) throw new Error(explainError(data.errors || data));
  return data;
}

async function collection(path) {
  const items = [];
  while (path) {
    const page = await request(path);
    items.push(...page.results);
    path = page.next;
  }
  return items;
}

async function refreshBoard() {
  try {
    [state.projects, state.categories, state.tasks, state.invitations] = await Promise.all([
      collection("/api/projects/"), collection("/api/categories/"), collection("/api/tasks/"),
      collection("/api/invitations/"),
    ]);
    if (!state.projects.some(project => project.id === state.project)) state.project = null;
    $("board-message").hidden = true;
    render();
  } catch (error) {
    const message = $("board-message");
    message.textContent = gettext("Не удалось загрузить доску. ") + error.message;
    message.hidden = false;
  }
}

function setMenu(open) {
  const sidebar = $("sidebar");
  sidebar.classList.toggle("open", open);
  const menu = document.querySelector(".mobile-menu");
  menu.setAttribute("aria-expanded", String(open));
  menu.setAttribute("aria-label", open ? gettext("Закрыть навигацию") : gettext("Открыть навигацию"));
}

function chooseProject(id) {
  state.project = id;
  setMenu(false);
  render();
}

function canEdit(item) {
  return manager || item.owner === userId;
}

function projectById(id) {
  return state.projects.find(project => project.id === id);
}

function canUseProject(project) {
  return canEdit(project) || state.invitations.some(invite => (
    invite.project === project.id && invite.status === "accepted"
  ));
}

function canManageTask(task) {
  const project = projectById(task.project);
  return canEdit(task) || Boolean(project && canEdit(project));
}

function canChangeStatus(task) {
  return canManageTask(task) || task.assignee === userId;
}

function renderNav() {
  const project = state.projects.find(item => item.id === state.project);
  $("all-projects").classList.toggle("selected", !project);
  $("all-projects").setAttribute("aria-current", project ? "false" : "page");
  $("project-nav").replaceChildren(...state.projects.map(item => {
    const button = element("button", "nav-item" + (item.id === state.project ? " selected" : ""));
    button.type = "button";
    button.setAttribute("aria-current", item.id === state.project ? "page" : "false");
    button.append(element("span", "project-dot"), element("span", "nav-text", item.name));
    button.title = item.name;
    button.addEventListener("click", () => chooseProject(item.id));
    return button;
  }));
  $("hero-context").textContent = project ? gettext("ПРОЕКТ") : gettext("РАБОЧАЯ ОБЛАСТЬ");
  $("board-title").textContent = project?.name || gettext("Доска задач");
  $("breadcrumb-current").textContent = project?.name || gettext("Доска задач");
  $("board-description").textContent = project
    ? project.description
    : gettext("Планируйте работу и следите за прогрессом проектов.");
  $("project-settings").hidden = !project || !canEdit(project);
  $("project-team").hidden = !project || !canUseProject(project);
  const pendingCount = state.invitations.filter(invite => invite.status === "pending").length;
  $("invitation-count").textContent = pendingCount;
  $("invitation-count").hidden = pendingCount === 0;
}

function renderStats(tasks) {
  const total = {key: "total", stat: gettext("Всего задач"), icon: "layers"};
  $("stats").replaceChildren(...[total, ...statuses].map(status => {
    const tile = element("div", "stat");
    const iconBox = element("span", "stat-icon " + status.key);
    iconBox.append(symbol(status.icon));
    const info = element("div");
    const count = status === total ? tasks.length : tasks.filter(task => task.status === status.key).length;
    info.append(element("strong", "", count), element("small", "", status.stat));
    tile.append(iconBox, info);
    return tile;
  }));
}

function taskCard(task, today) {
  const button = element("button", "task-card");
  button.type = "button";
  button.dataset.taskId = task.id;
  button.draggable = canChangeStatus(task);
  button.addEventListener("click", () => openTask(task));
  button.addEventListener("dragstart", event => {
    draggedTask = task;
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", String(task.id));
  });
  button.addEventListener("dragend", () => {draggedTask = null;});
  const top = element("span", "card-top");
  if (task.category_detail) {
    top.append(element("span", "badge tag " + task.category_detail.color, task.category_detail.name));
  }
  top.append(element("span", "badge priority-" + task.priority, priorities[task.priority]), symbol("dots"));
  const bottom = element("span", "card-bottom");
  bottom.append(element("span", "card-project", task.project_name));
  if (task.due_date) {
    const overdue = isOverdue(task, today);
    const date = element("span", overdue ? "card-date overdue-date" : "card-date");
    if (overdue) date.title = gettext("Просрочено");
    const [, month, day] = task.due_date.split("-");
    date.append(symbol("calendar"), day + "." + month);
    bottom.append(date);
  }
  const person = task.assignee_name || task.owner_name;
  const avatar = element("span", "avatar", person.slice(0, 2).toUpperCase());
  const role = task.assignee_name ? gettext("Исполнитель: ") : gettext("Владелец: ");
  avatar.title = role + person;
  avatar.setAttribute("aria-label", role + person);
  bottom.append(avatar);
  button.append(top, element("strong", "card-title", task.title),
    element("span", "card-summary", task.description), bottom);
  return button;
}

function taskOrder(a, b) {
  switch ($("order-filter").value) {
    case "title": return a.title.localeCompare(b.title, document.documentElement.lang);
    case "due_date": return (a.due_date || "9999").localeCompare(b.due_date || "9999");
    case "created_at": return a.created_at.localeCompare(b.created_at) || a.id - b.id;
    default: return b.created_at.localeCompare(a.created_at) || b.id - a.id;
  }
}

function renderColumns(tasks, today) {
  $("columns").replaceChildren(...statuses.map(status => {
    const items = tasks.filter(task => task.status === status.key);
    const column = element("article", "column");
    column.dataset.status = status.key;
    const head = element("div", "column-head");
    head.append(element("span", "status-dot"), element("span", "", status.title),
      element("span", "column-count", items.length),
      actionButton("plus", gettext("Добавить задачу — ") + status.title, () => openTask(null, status.key)));
    const cards = element("div", "column-cards");
    cards.append(...items.map(task => taskCard(task, today)));
    if (!items.length) cards.append(element("div", "column-empty", gettext("Здесь пока нет задач")));
    column.append(head, cards);
    column.addEventListener("dragover", event => {
      if (!draggedTask) return;
      event.preventDefault();
      column.classList.add("drag-over");
    });
    column.addEventListener("dragleave", event => {
      if (!column.contains(event.relatedTarget)) column.classList.remove("drag-over");
    });
    column.addEventListener("drop", async event => {
      event.preventDefault();
      column.classList.remove("drag-over");
      if (!draggedTask || draggedTask.status === status.key) return;
      const task = draggedTask;
      draggedTask = null;
      try {
        await request("/api/tasks/" + task.id + "/", "PATCH", {status: status.key});
        await refreshBoard();
        showNotice(gettext("Статус обновлён"));
      } catch (error) {
        showNotice(error.message);
      }
    });
    return column;
  }));
}

function todayKey() {
  const fields = Object.fromEntries(dateParts.formatToParts(new Date()).map(part => [part.type, part.value]));
  return fields.year + "-" + fields.month + "-" + fields.day;
}

function isOverdue(task, today) {
  return Boolean(task.due_date && task.due_date < today && task.status !== "done");
}

function dateKey(date) {
  return date.toISOString().slice(0, 10);
}

function monthStart(key) {
  return new Date(key.slice(0, 7) + "-01T00:00:00Z");
}

function calendarDayLabel(key) {
  const [year, month, day] = key.split("-");
  return day + "." + month + "." + year;
}

function renderCalendar(tasks, today) {
  const byDay = new Map();
  for (const task of tasks) {
    if (!task.due_date) continue;
    if (!byDay.has(task.due_date)) byDay.set(task.due_date, []);
    byDay.get(task.due_date).push(task);
  }
  const month = monthStart(state.selectedDay);
  const monthNumber = month.getUTCMonth();
  $("calendar-month").textContent = monthNames[monthNumber] + " " + month.getUTCFullYear();

  const start = new Date(month);
  start.setUTCDate(1 - (month.getUTCDay() + 6) % 7);
  const cells = [];
  for (let index = 0; index < 42; index++) {
    const date = new Date(start);
    date.setUTCDate(start.getUTCDate() + index);
    const key = dateKey(date);
    const items = byDay.get(key) || [];
    const cell = element("button", "calendar-day");
    cell.type = "button";
    cell.dataset.date = key;
    cell.classList.toggle("outside-month", date.getUTCMonth() !== monthNumber);
    cell.classList.toggle("is-today", key === today);
    cell.setAttribute("aria-label", calendarDayLabel(key));
    cell.setAttribute("aria-pressed", String(key === state.selectedDay));
    if (key === today) cell.setAttribute("aria-current", "date");
    cell.append(element("span", "day-number", date.getUTCDate()));
    const previews = element("span", "day-previews");
    previews.setAttribute("aria-hidden", "true");
    for (const task of items.slice(0, 2)) {
      const preview = element("span", "day-preview " + task.status, task.title);
      if (isOverdue(task, today)) preview.classList.add("is-overdue");
      previews.append(preview);
    }
    if (items.length > 2) previews.append(element("span", "day-more", "+" + (items.length - 2)));
    cell.append(previews);
    cell.addEventListener("click", () => {
      state.selectedDay = key;
      render();
      $("calendar-days").querySelector('[data-date="' + key + '"]').focus();
    });
    cells.push(cell);
  }
  $("calendar-days").replaceChildren(...cells);

  $("calendar-day-title").textContent = calendarDayLabel(state.selectedDay);
  const daily = byDay.get(state.selectedDay) || [];
  $("calendar-agenda-tasks").replaceChildren(...daily.map(task => taskCard(task, today)));
  if (!daily.length) {
    $("calendar-agenda-tasks").append(element("p", "calendar-empty", gettext("На этот день задач нет")));
  }
  const project = state.projects.find(item => item.id === state.project);
  $("calendar-add").hidden = state.selectedDay < today || Boolean(project && !canUseProject(project));
}

function moveMonth(offset) {
  const month = monthStart(state.selectedDay);
  month.setUTCMonth(month.getUTCMonth() + offset);
  state.selectedDay = dateKey(month);
  render();
}

function renderProjectProgress(today) {
  $("project-progress").hidden = state.project === null;
  if (state.project === null) return;
  const tasks = state.tasks.filter(task => task.project === state.project);
  const complete = tasks.filter(task => task.status === "done").length;
  const percent = tasks.length ? Math.round(100 * complete / tasks.length) : 0;
  $("project-progress-percent").textContent = percent + "%";
  $("project-progress-meter").value = percent;
  $("project-progress-done").textContent = complete + "/" + tasks.length;
  $("project-progress-overdue").textContent = tasks.filter(task => isOverdue(task, today)).length;
}

function render() {
  renderNav();
  const today = todayKey();
  const query = $("search").value.trim().toLocaleLowerCase(document.documentElement.lang);
  const priority = $("priority-filter").value;
  const tasks = state.tasks.filter(task => (
    (!state.project || task.project === state.project) &&
    (!state.mine || task.owner === userId || task.assignee === userId) &&
    (!state.overdue || isOverdue(task, today)) &&
    (!priority || task.priority === priority) &&
    (task.title + " " + task.description).toLocaleLowerCase(document.documentElement.lang).includes(query)
  )).sort(taskOrder);
  const calendarVisible = state.view === "calendar";
  $("mine-filter").setAttribute("aria-pressed", String(state.mine));
  $("overdue-filter").setAttribute("aria-pressed", String(state.overdue));
  $("board-view").setAttribute("aria-pressed", String(!calendarVisible));
  $("calendar-view").setAttribute("aria-pressed", String(calendarVisible));
  $("columns").hidden = calendarVisible;
  $("calendar").hidden = !calendarVisible;
  renderStats(tasks);
  renderProjectProgress(today);
  if (calendarVisible) renderCalendar(tasks, today);
  else renderColumns(tasks, today);
}

function field(name, title, value, options = {}) {
  const label = element("label");
  const caption = element("span", "", title);
  caption.id = "field-label-" + name;
  const input = element(options.choices ? "select" : options.multiline ? "textarea" : "input");
  input.name = name;
  input.setAttribute("aria-labelledby", caption.id);
  if (options.choices) {
    for (const [key, text] of options.choices) {
      const option = element("option", "", text);
      option.value = key;
      input.append(option);
    }
  } else if (options.multiline) {
    input.rows = 3;
  } else {
    input.type = options.type || "text";
  }
  if (options.max) input.maxLength = options.max;
  if (options.min) input.minLength = options.min;
  input.required = Boolean(options.required);
  input.value = value ?? "";
  label.append(caption, input);
  return label;
}

function grid(...fields) {
  const row = element("div", "form-grid");
  row.append(...fields);
  return row;
}

function openEditor(kind, item, title, fields) {
  const editable = !item || (kind === "tasks" ? canManageTask(item) : canEdit(item));
  const statusOnly = Boolean(item && kind === "tasks" && !editable && canChangeStatus(item));
  state.editor = {kind, item, statusOnly};
  $("editor-title").textContent = title;
  $("editor-fields").replaceChildren(...fields);
  $("editor-fields").querySelectorAll("input, textarea, select").forEach(input => {
    input.disabled = !editable && !(statusOnly && input.name === "status");
  });
  $("editor-error").hidden = true;
  $("editor-extras").replaceChildren();
  $("editor-extras").hidden = true;
  $("delete-item").hidden = !item || !editable;
  $("save-item").hidden = !editable && !statusOnly;
  editor.showModal();
}

function openProject(project = null) {
  openEditor("projects", project, project ? gettext("Настройки проекта") : gettext("Новый проект"), [
    field("name", gettext("Название"), project?.name, {min: 3, max: 100, required: true}),
    field("description", gettext("Описание"), project?.description, {multiline: true, max: 1000}),
  ]);
}

function openTask(task = null, status = "todo", dueDate = null) {
  const projects = state.projects.filter(project => project.id === task?.project || canUseProject(project));
  if (!task && !projects.length) {
    showNotice(gettext("Создайте проект, чтобы добавить первую задачу"));
    openProject();
    return;
  }
  const title = task ? (canChangeStatus(task) ? gettext("Редактирование задачи") : gettext("Просмотр задачи")) : gettext("Новая задача");
  const projectId = task?.project || projects.find(project => project.id === state.project)?.id || projects[0]?.id;
  openEditor("tasks", task, title, [
    field("title", gettext("Название"), task?.title, {min: 3, max: 120, required: true}),
    field("description", gettext("Описание"), task?.description, {multiline: true, max: 1000}),
    grid(
      field("project", gettext("Проект"), projectId, {choices: projects.map(project => [project.id, project.name]), required: true}),
      field("category", gettext("Категория"), task?.category, {choices: [["", gettext("Без категории")], ...state.categories.map(category => [category.id, category.name])]}),
    ),
    grid(
      field("status", gettext("Статус"), task?.status || status, {choices: statuses.map(item => [item.key, item.title])}),
      field("priority", gettext("Приоритет"), task?.priority || "medium", {choices: Object.entries(priorities)}),
    ),
    field("due_date", gettext("Срок"), task ? task.due_date : dueDate, {type: "date"}),
  ]);
  const session = state.editor;
  if (!task || canManageTask(task)) {
    const projectSelect = form.elements.project;
    projectSelect.addEventListener("change", () => loadAssignees(session));
    loadAssignees(session);
  }
  const project = projectById(task?.project);
  if (task && (canChangeStatus(task) || (project && canUseProject(project)))) {
    loadDiscussion(session);
  }
}

function editorError(error) {
  $("editor-error").textContent = error.message;
  $("editor-error").hidden = false;
}

function activeEditor(session) {
  return editor.open && state.editor === session;
}

async function loadAssignees(session) {
  const project = projectById(Number(form.elements.project.value));
  $("editor-fields").querySelector("[data-assignee-field]")?.remove();
  if (!project || !canEdit(project)) return;
  const existing = session.item?.project === project.id ? session.item.assignee : null;
  try {
    const members = await request("/api/projects/" + project.id + "/team/");
    if (!activeEditor(session) || Number(form.elements.project.value) !== project.id) return;
    $("editor-fields").querySelector("[data-assignee-field]")?.remove();
    const label = field("assignee", gettext("Исполнитель"), existing, {
      choices: [["", gettext("Не назначен")], ...members.map(member => [member.id, member.username])],
    });
    label.dataset.assigneeField = "";
    $("editor-fields").append(label);
  } catch (error) {
    if (activeEditor(session)) editorError(error);
  }
}

function panelButton(label, action, className = "secondary") {
  const button = element("button", "button " + className, label);
  button.type = "button";
  button.addEventListener("click", async () => {
    button.disabled = true;
    $("editor-error").hidden = true;
    try {
      await action();
    } catch (error) {
      if (editor.open) editorError(error);
    } finally {
      button.disabled = false;
    }
  });
  return button;
}

function panelInput(label, buttonLabel, maxLength, submit, multiline = false) {
  const group = element("div", "panel-input");
  const input = element(multiline ? "textarea" : "input");
  input.placeholder = label;
  input.setAttribute("aria-label", label);
  input.maxLength = maxLength;
  if (multiline) input.rows = 2;
  const button = panelButton(buttonLabel, async () => {
    if (!input.value.trim()) return input.focus();
    await submit(input.value.trim());
    input.value = "";
  }, "primary");
  if (!multiline) {
    input.addEventListener("keydown", event => {
      if (event.key === "Enter") {
        event.preventDefault();
        button.click();
      }
    });
  }
  group.append(input, button);
  return group;
}

function openPanel(title) {
  openEditor("panel", null, title, []);
  $("save-item").hidden = true;
  $("editor-extras").hidden = false;
  return state.editor;
}

async function openTeam(project) {
  const session = openPanel(gettext("Команда проекта") + " · " + project.name);
  const body = $("editor-extras");
  try {
    const members = await request("/api/projects/" + project.id + "/team/");
    if (!activeEditor(session)) return;
    const list = element("ul", "team-list");
    for (const person of members) {
      const row = element("li");
      row.append(element("span", "", person.username));
      if (person.id === project.owner) row.append(element("small", "", gettext("Владелец проекта")));
      list.append(row);
    }
    body.append(list);
    if (canEdit(project)) {
      body.append(panelInput(gettext("Имя пользователя"), gettext("Пригласить"), 150, async username => {
        await request("/api/projects/" + project.id + "/team/", "POST", {username});
        showNotice(gettext("Приглашение отправлено"));
      }));
    }
  } catch (error) {
    if (activeEditor(session)) editorError(error);
  }
}

async function openInvitations() {
  setMenu(false);
  const session = openPanel(gettext("Приглашения"));
  try {
    state.invitations = await collection("/api/invitations/");
    render();
    if (activeEditor(session)) renderInvitations();
  } catch (error) {
    if (activeEditor(session)) editorError(error);
  }
}

function renderInvitations() {
  const session = state.editor;
  const body = $("editor-extras");
  const pending = state.invitations.filter(invite => invite.status === "pending");
  const rows = pending.map(invite => {
    const row = element("div", "invitation-row");
    const name = element("div", "invitation-project");
    name.append(element("strong", "", invite.project_name), element("small", "", invite.owner_name));
    const actions = element("div", "invitation-actions");
    const reply = async status => {
      await request("/api/invitations/" + invite.id + "/", "PATCH", {status});
      await refreshBoard();
      if (activeEditor(session)) renderInvitations();
    };
    actions.append(
      panelButton(gettext("Принять"), () => reply("accepted"), "primary"),
      panelButton(gettext("Отклонить"), () => reply("declined")),
    );
    row.append(name, actions);
    return row;
  });
  body.replaceChildren(...rows);
  if (!pending.length) body.append(element("p", "panel-empty", gettext("Новых приглашений нет")));
}

async function loadDiscussion(session) {
  const task = session.item;
  const path = "/api/tasks/" + task.id + "/";
  try {
    const data = await request(path + "collaboration/");
    if (!activeEditor(session)) return;
    const checklist = element("section", "discussion-section");
    const complete = data.checklist.filter(item => item.completed).length;
    const heading = element("h3", "", gettext("Чек-лист"));
    heading.append(element("small", "checklist-counter", complete + "/" + data.checklist.length));
    checklist.append(heading);
    if (data.checklist.length) {
      const progress = element("progress", "checklist-progress");
      progress.max = data.checklist.length;
      progress.value = complete;
      progress.setAttribute("aria-label", gettext("Прогресс чек-листа"));
      checklist.append(progress);
    }
    for (const item of data.checklist) {
      const row = element("div", "checklist-row");
      const label = element("label", item.completed ? "checked-item" : "");
      const toggle = element("input");
      toggle.type = "checkbox";
      toggle.checked = item.completed;
      toggle.disabled = !canChangeStatus(task);
      toggle.addEventListener("change", async () => {
        toggle.disabled = true;
        try {
          await request(path + "checklist/" + item.id + "/", "PATCH", {completed: toggle.checked});
          await loadDiscussion(session);
        } catch (error) {
          toggle.checked = item.completed;
          if (activeEditor(session)) editorError(error);
        } finally {
          toggle.disabled = false;
        }
      });
      label.append(toggle, element("span", "", item.title));
      row.append(label);
      if (canManageTask(task)) row.append(panelButton(gettext("Удалить"), async () => {
        await request(path + "checklist/" + item.id + "/", "DELETE");
        await loadDiscussion(session);
      }));
      checklist.append(row);
    }
    if (canManageTask(task)) {
      checklist.append(panelInput(gettext("Новый пункт"), gettext("Добавить"), 150, async title => {
        await request(path + "checklist/", "POST", {title});
        await loadDiscussion(session);
      }));
    } else if (!data.checklist.length) {
      checklist.append(element("p", "panel-empty", gettext("В чек-листе пока пусто")));
    }

    const comments = element("section", "discussion-section");
    comments.append(element("h3", "", gettext("Комментарии")));
    for (const comment of data.comments) {
      const entry = element("article", "comment-entry");
      const header = element("div", "comment-header");
      const date = new Date(comment.created_at);
      header.append(element("strong", "", comment.author_name), element("small", "",
        new Intl.DateTimeFormat(document.documentElement.lang, {
          timeZone: app.dataset.timeZone, day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit",
        }).format(date)));
      if (comment.author === userId || manager) header.append(panelButton(gettext("Удалить"), async () => {
        await request(path + "comments/" + comment.id + "/", "DELETE");
        await loadDiscussion(session);
      }));
      entry.append(header, element("p", "", comment.body));
      comments.append(entry);
    }
    if (!data.comments.length) comments.append(element("p", "panel-empty", gettext("Комментариев пока нет")));
    comments.append(panelInput(gettext("Написать комментарий"), gettext("Отправить"), 2000, async body => {
      await request(path + "comments/", "POST", {body});
      await loadDiscussion(session);
    }, true));
    $("editor-extras").replaceChildren(checklist, comments);
    $("editor-extras").hidden = false;
  } catch (error) {
    if (activeEditor(session)) editorError(error);
  }
}

async function saveEditor(remove) {
  const {kind, item, statusOnly} = state.editor;
  const body = Object.fromEntries(new FormData(form));
  if (kind === "tasks" && !statusOnly) {
    body.category = body.category ? Number(body.category) : null;
    body.project = Number(body.project);
    body.due_date = body.due_date || null;
    if ("assignee" in body) body.assignee = body.assignee ? Number(body.assignee) : null;
    else if (item?.assignee && item.project !== body.project) body.assignee = null;
  }
  const controls = [$("delete-item"), $("save-item")];
  controls.forEach(button => {button.disabled = true;});
  $("editor-error").hidden = true;
  try {
    const path = "/api/" + kind + "/" + (item ? item.id + "/" : "");
    const result = await request(path, remove ? "DELETE" : item ? "PATCH" : "POST", remove ? undefined : body);
    if (!item && kind === "projects") state.project = result.id;
    editor.close();
    await refreshBoard();
    showNotice(remove ? gettext("Запись удалена") : gettext("Изменения сохранены"));
  } catch (error) {
    $("editor-error").textContent = error.message;
    $("editor-error").hidden = false;
  } finally {
    controls.forEach(button => {button.disabled = false;});
  }
}

document.querySelectorAll(".create-project").forEach(button => button.addEventListener("click", () => openProject()));
document.querySelectorAll(".create-task").forEach(button => button.addEventListener("click", () => openTask()));
document.querySelectorAll(".close-editor").forEach(button => button.addEventListener("click", () => editor.close()));
$("all-projects").addEventListener("click", () => chooseProject(null));
$("project-settings").addEventListener("click", () => openProject(projectById(state.project)));
$("project-team").addEventListener("click", () => openTeam(projectById(state.project)));
$("open-invitations").addEventListener("click", openInvitations);
document.querySelector(".mobile-menu").addEventListener("click", () => setMenu(!$("sidebar").classList.contains("open")));
$("search").addEventListener("input", render);
$("priority-filter").addEventListener("change", render);
$("order-filter").addEventListener("change", render);
$("mine-filter").addEventListener("click", () => {
  state.mine = !state.mine;
  render();
});
$("overdue-filter").addEventListener("click", () => {
  state.overdue = !state.overdue;
  render();
});
$("board-view").addEventListener("click", () => {
  state.view = "board";
  render();
});
$("calendar-view").addEventListener("click", () => {
  state.view = "calendar";
  render();
});
$("calendar-prev").addEventListener("click", () => moveMonth(-1));
$("calendar-next").addEventListener("click", () => moveMonth(1));
$("calendar-today").addEventListener("click", () => {
  state.selectedDay = todayKey();
  render();
});
$("calendar-add").addEventListener("click", () => openTask(null, "todo", state.selectedDay));
form.addEventListener("submit", event => {
  event.preventDefault();
  if (!$("save-item").hidden && !$("save-item").disabled) saveEditor(false);
});
$("delete-item").addEventListener("click", () => {
  if (window.confirm(gettext("Удалить эту запись?"))) saveEditor(true);
});
document.addEventListener("keydown", event => {
  if (event.key === "/" && !editor.open && !event.target.matches("input, textarea, select")) {
    event.preventDefault();
    $("search").focus();
  }
  if (event.key === "Escape" && !editor.open) setMenu(false);
});

async function openInitialView() {
  await refreshBoard();
  const query = new URLSearchParams(window.location.search);
  const task = state.tasks.find(item => item.id === Number(query.get("task")));
  const project = projectById(task?.project || Number(query.get("project")));
  if (project) chooseProject(project.id);
  if (task) openTask(task);
  else if (query.get("open") === "project") openProject();
  else if (query.get("open") === "invitations") openInvitations();
}

openInitialView();
