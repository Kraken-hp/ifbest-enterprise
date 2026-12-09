"use strict";

const grid = document.getElementById("video-grid");
const status = document.getElementById("catalog-status");
const retry = document.getElementById("retry-catalog");

async function loadCatalog() {
  status.textContent = "Загружаем видео…";
  retry.hidden = true;
  try {
    const response = await fetch("/api/videos", {cache: "no-store"});
    if (!response.ok) throw new Error("catalog");
    const videos = await response.json();
    const fragment = document.createDocumentFragment();
    for (const video of videos) {
      const card = document.createElement("a");
      card.className = "video-card";
      card.href = `/video/${video.id}`;
      const preview = document.createElement("video");
      preview.src = `/${video.file_path}#t=0.1`;
      preview.preload = "metadata";
      preview.muted = true;
      preview.playsInline = true;
      preview.tabIndex = -1;
      preview.setAttribute("aria-hidden", "true");
      const body = document.createElement("div");
      body.className = "card-body";
      const label = document.createElement("p");
      label.className = "card-label";
      label.textContent = "Тестовый ролик";
      const title = document.createElement("h3");
      title.textContent = video.title;
      const views = document.createElement("p");
      views.className = "views";
      views.textContent = `Просмотров: ${video.views}`;
      const action = document.createElement("span");
      action.className = "card-action";
      action.textContent = "Смотреть";
      body.append(label, title, views, action);
      card.append(preview, body);
      fragment.append(card);
    }
    grid.replaceChildren(fragment);
    document.getElementById("empty-catalog").hidden = videos.length !== 0;
    status.textContent = videos.length ? `Видео в библиотеке: ${videos.length}` : "";
  } catch {
    status.textContent = "Не удалось загрузить видео. Проверь подключение и попробуй снова.";
    retry.hidden = false;
  }
}

retry.addEventListener("click", loadCatalog);
// В том числе обновляет счётчики при возвращении кнопкой «Назад».
window.addEventListener("pageshow", loadCatalog);
