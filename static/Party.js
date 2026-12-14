// Retrieve Party menu elements and configuration.
const partyMenu = document.getElementById("partyMenu");
const createPartyForm = document.getElementById("createPartyForm");
const joinPartyForm = document.getElementById("joinPartyForm");
const roomCodeInput = document.getElementById("roomCodeInput");
const createPartyButton = document.getElementById("createPartyButton");
const joinPartyButton = document.getElementById("joinPartyButton");
const partyActionMessage = document.getElementById("partyActionMessage");

let partySubmitting = false;

function setPartyMessage(message, isError = false) {
    if (!partyActionMessage) {
        return;
    }

    partyActionMessage.textContent = message;
    partyActionMessage.style.color = isError ? "#fca5a5" : "#86efac";
}

function setPartyControlsDisabled(disabled) {
    if (createPartyButton) {
        createPartyButton.disabled = disabled;
    }

    if (joinPartyButton) {
        joinPartyButton.disabled = disabled;
    }

    if (roomCodeInput) {
        roomCodeInput.disabled = disabled;
    }
}

function normalizeRoomCode() {
    if (!roomCodeInput) {
        return "";
    }

    const cleaned = roomCodeInput.value
        .toUpperCase()
        .replace(/[^A-Z0-9]/g, "")
        .slice(0, 6);

    roomCodeInput.value = cleaned;
    return cleaned;
}

if (roomCodeInput) {
    roomCodeInput.addEventListener("input", normalizeRoomCode);
}

if (createPartyForm) {
    createPartyForm.addEventListener("submit", () => {
        if (partySubmitting) {
            return;
        }

        partySubmitting = true;
        setPartyControlsDisabled(true);

        if (createPartyButton) {
            createPartyButton.textContent = "Creating Party...";
        }

        setPartyMessage("Setting up your party room...", false);
    });
}

if (joinPartyForm) {
    joinPartyForm.addEventListener("submit", (event) => {
        if (partySubmitting) {
            event.preventDefault();
            return;
        }

        const code = normalizeRoomCode();

        if (code.length < 4) {
            event.preventDefault();
            setPartyMessage("Please enter a valid room code.", true);
            if (roomCodeInput) {
                roomCodeInput.focus();
            }
            return;
        }

        partySubmitting = true;
        setPartyControlsDisabled(true);

        if (joinPartyButton) {
            joinPartyButton.textContent = "Joining...";
        }

        setPartyMessage(`Joining party ${code}...`, false);
    });
}

// Re-enable controls if the user navigates back via browser history.
window.addEventListener("pageshow", () => {
    partySubmitting = false;
    setPartyControlsDisabled(false);

    if (createPartyButton) {
        createPartyButton.textContent = "Create Party";
    }

    if (joinPartyButton) {
        joinPartyButton.textContent = "Join Party";
    }
});
