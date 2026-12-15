document.addEventListener("DOMContentLoaded", () => {
  const audio = document.getElementById("loteria-bgm");
  const toggleBtn = document.getElementById("bgm-toggle");
  if (!audio) return;

  const ENABLED_KEY = "loteria_bgm_enabled";
  const TIME_KEY = "loteria_bgm_time";
  audio.volume = 0.3;

  function syncButton(isPlaying) {
    if (!toggleBtn) return;
    toggleBtn.textContent = isPlaying ? "Music: On" : "Music: Off";
    toggleBtn.setAttribute("aria-pressed", String(isPlaying));
  }

  function restorePosition() {
    const savedTime = Number(sessionStorage.getItem(TIME_KEY));
    if (!Number.isFinite(savedTime) || savedTime <= 0) return;

    const applyTime = () => {
      if (audio.duration && savedTime < audio.duration) {
        audio.currentTime = savedTime;
      }
    };

    if (audio.readyState >= 1) {
      applyTime();
    } else {
      audio.addEventListener("loadedmetadata", applyTime, { once: true });
    }
  }

  async function playMusic() {
    try {
      await audio.play();
      localStorage.setItem(ENABLED_KEY, "true");
      syncButton(true);
    } catch {
      syncButton(false);
    }
  }

  function pauseMusic() {
    audio.pause();
    localStorage.setItem(ENABLED_KEY, "false");
    syncButton(false);
  }

  restorePosition();
  syncButton(false);

  toggleBtn?.addEventListener("click", () => {
    if (audio.paused) {
      playMusic();
    } else {
      pauseMusic();
    }
  });

  function startOnFirstInteraction() {
    if (localStorage.getItem(ENABLED_KEY) !== "false") {
      playMusic();
    }
    document.removeEventListener("pointerdown", startOnFirstInteraction);
    document.removeEventListener("keydown", startOnFirstInteraction);
  }

  document.addEventListener("pointerdown", startOnFirstInteraction, { once: true });
  document.addEventListener("keydown", startOnFirstInteraction, { once: true });

  window.addEventListener("pagehide", () => {
    if (!audio.paused) {
      sessionStorage.setItem(TIME_KEY, String(audio.currentTime));
    }
  });
});
