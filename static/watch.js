"use strict";

const player = document.getElementById("player");
const pageStatus = document.getElementById("page-status");
const viewStatus = document.getElementById("view-status");
const retryView = document.getElementById("retry-view");
const retryVideo = document.getElementById("retry-video");
const videoId = window.location.pathname.split("/").filter(Boolean).pop();
let hasViewRecorded = false;
let viewRequestPending = false;
let videoRequestPending = false;

async function recordView() {
  if (hasViewRecorded || viewRequestPending) return;
  viewRequestPending = true;
  retryView.hidden = true;
  viewStatus.textContent = "";
  try {
    const response = await fetch(`/api/videos/${videoId}/view`, {method: "POST"});
    if (!response.ok) throw new Error("view");
    const result = await response.json();
    hasViewRecorded = true;
    document.getElementById("view-count").textContent = result.views;
  } catch {
    viewStatus.textContent = "Не удалось подтвердить просмотр. Можно повторить запрос.";
    retryView.hidden = false;
  } finally {
    viewRequestPending = false;
  }
}

// Блокировка pending защищает и от быстрых повторных Play до ответа сервера.
player.addEventListener("play", recordView);
retryView.addEventListener("click", recordView);
player.addEventListener("error", () => {
  pageStatus.textContent = "Не удалось воспроизвести файл видео. Попробуй загрузить его снова.";
  retryVideo.hidden = false;
});

async function loadVideo() {
  if (videoRequestPending) return;
  videoRequestPending = true;
  retryVideo.hidden = true;
  pageStatus.textContent = "Загружаем видео…";
  try {
    const response = await fetch(`/api/videos/${videoId}`, {cache: "no-store"});
    if (!response.ok) throw new Error("video");
    const video = await response.json();
    document.title = `${video.title} · IfBest Enterprise`;
    document.getElementById("video-title").textContent = video.title;
    document.getElementById("view-count").textContent = video.views;
    player.src = `/${video.file_path}`;
    document.getElementById("watch-content").hidden = false;
    pageStatus.textContent = "";
    if (!player.paused) recordView();
  } catch {
    pageStatus.textContent = "Не удалось загрузить видео. Попробуй снова или вернись к списку.";
    retryVideo.hidden = false;
  } finally {
    videoRequestPending = false;
  }
}

retryVideo.addEventListener("click", loadVideo);

document.getElementById("copy-link").addEventListener("click", async () => {
  const url = `${window.location.origin}/video/${videoId}`;
  const copyStatus = document.getElementById("copy-status");
  try {
    await navigator.clipboard.writeText(url);
    document.getElementById("manual-copy").hidden = true;
    copyStatus.textContent = "Ссылка скопирована";
  } catch {
    const field = document.getElementById("share-url");
    field.value = url;
    document.getElementById("manual-copy").hidden = false;
    field.focus();
    field.select();
    copyStatus.textContent = "Автоматическое копирование недоступно. Скопируй выделенную ссылку.";
  }
});

loadVideo();
