document.addEventListener("DOMContentLoaded", () => {
  const audio = document.getElementById("loteria-bgm");
  const toggleBtn = document.getElementById("bgm-toggle");
  if (!audio || !toggleBtn) return;

  const ENABLED_KEY = "loteria_bgm_enabled";
  const TIME_KEY = "loteria_bgm_time";
  audio.volume = 0.3;

  if (localStorage.getItem(ENABLED_KEY) === null) {
    localStorage.setItem(ENABLED_KEY, "true");
  }

  function isMusicEnabled() {
    return localStorage.getItem(ENABLED_KEY) !== "false";
  }

  function syncButton(isPlaying) {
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
    localStorage.setItem(ENABLED_KEY, "true");
    try {
      await audio.play();
      syncButton(true);
    } catch (err) {
      console.warn("Background music could not play:", err);
      syncButton(false);
    }
  }

  function pauseMusic() {
    audio.pause();
    localStorage.setItem(ENABLED_KEY, "false");
    syncButton(false);
  }

  audio.addEventListener("error", () => {
    console.error("Audio source failed to load:", audio.currentSrc || audio.src);
    toggleBtn.textContent = "Music: Unavailable";
  });

  restorePosition();
  syncButton(false);

  if (isMusicEnabled()) {
    playMusic();
  }

  toggleBtn.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();

    if (audio.paused) {
      playMusic();
    } else {
      pauseMusic();
    }
  });

  function startOnFirstInteraction(event) {
    if (event.target === toggleBtn || toggleBtn.contains(event.target)) {
      return;
    }
    if (isMusicEnabled() && audio.paused) {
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
