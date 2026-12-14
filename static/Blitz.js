// Retrieve Blitz menu elements and configuration.
const blitzMenu = document.getElementById("blitzMenu");
const createBlitzForm = document.getElementById("createBlitzForm");
const joinBlitzForm = document.getElementById("joinBlitzForm");
const blitzCodeInput = document.getElementById("blitzCodeInput");
const createBlitzButton = document.getElementById("createBlitzButton");
const joinBlitzButton = document.getElementById("joinBlitzButton");
const blitzActionMessage = document.getElementById("blitzActionMessage");

let blitzSubmitting = false;

function setBlitzMessage(message, isError = false) {
    if (!blitzActionMessage) {
        return;
    }

    blitzActionMessage.textContent = message;
    blitzActionMessage.style.color = isError ? "#fca5a5" : "#fde047";
}

function setBlitzControlsDisabled(disabled) {
    if (createBlitzButton) {
        createBlitzButton.disabled = disabled;
    }

    if (joinBlitzButton) {
        joinBlitzButton.disabled = disabled;
    }

    if (blitzCodeInput) {
        blitzCodeInput.disabled = disabled;
    }
}

function normalizeBlitzCode() {
    if (!blitzCodeInput) {
        return "";
    }

    const cleaned = blitzCodeInput.value
        .toUpperCase()
        .replace(/[^A-Z0-9]/g, "")
        .slice(0, 6);

    blitzCodeInput.value = cleaned;
    return cleaned;
}

if (blitzCodeInput) {
    blitzCodeInput.addEventListener("input", normalizeBlitzCode);
}

if (createBlitzForm) {
    createBlitzForm.addEventListener("submit", () => {
        if (blitzSubmitting) {
            return;
        }

        blitzSubmitting = true;
        setBlitzControlsDisabled(true);

        if (createBlitzButton) {
            createBlitzButton.textContent = "Launching Blitz...";
        }

        setBlitzMessage("Creating high-speed Blitz room...", false);
    });
}

if (joinBlitzForm) {
    joinBlitzForm.addEventListener("submit", (event) => {
        if (blitzSubmitting) {
            event.preventDefault();
            return;
        }

        const code = normalizeBlitzCode();

        if (code.length < 4) {
            event.preventDefault();
            setBlitzMessage("Please enter a valid Blitz room code.", true);
            if (blitzCodeInput) {
                blitzCodeInput.focus();
            }
            return;
        }

        blitzSubmitting = true;
        setBlitzControlsDisabled(true);

        if (joinBlitzButton) {
            joinBlitzButton.textContent = "Joining Blitz...";
        }

        setBlitzMessage(`Joining Blitz room ${code}...`, false);
    });
}

// Re-enable controls if the user navigates back via browser history.
window.addEventListener("pageshow", () => {
    blitzSubmitting = false;
    setBlitzControlsDisabled(false);

    if (createBlitzButton) {
        createBlitzButton.textContent = "Create Blitz Party";
    }

    if (joinBlitzButton) {
        joinBlitzButton.textContent = "Join Blitz Party";
    }
});
