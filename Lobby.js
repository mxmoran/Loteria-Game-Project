// Retrieve the lobby configuration from HTML.
const lobby = document.getElementById("lobby");

const stateUrl = lobby.dataset.stateUrl;
const loginUrl = lobby.dataset.loginUrl;
const partyUrl = lobby.dataset.partyUrl;
const readyUrl = lobby.dataset.readyUrl;
const leaveUrl = lobby.dataset.leaveUrl;
const startUrl = lobby.dataset.startUrl;

// Retrieve the elements that will be updated.
const playerList = document.getElementById("playerList");
const playerCount = document.getElementById("playerCount");
const roomStatus = document.getElementById("roomStatus");
const connectionStatus = document.getElementById("connectionStatus");
const readyButton = document.getElementById("readyButton");
const startButton = document.getElementById("startButton");
const readinessStatus = document.getElementById("readinessStatus");
const actionMessage = document.getElementById("actionMessage");
const leaveButton = document.getElementById("leaveButton");

let pollingActive = true;
let currentReady = false;
let currentRoomStatus = null;
let readinessUpdating = false;
let leavingParty = false;
let startingGame = false;

// Updates readiness controls using the server state.
// Updates lobby controls using the latest server state.
function updateReadinessControls(data) {

    currentRoomStatus = data.status;

    // Find the authenticated player.
    const currentPlayer = data.players.find(
        player => player.user_id === data.current_user_id
    );

    if (!currentPlayer) {
        return;
    }

    // Determine the player's current role.
    const isHost = currentPlayer.is_host;

    // Show the appropriate controls.
    startButton.hidden = !isHost;

    readyButton.hidden = isHost;

    // Update guest readiness controls.
    if (!readinessUpdating) {

        currentReady = currentPlayer.is_ready;

        readyButton.textContent = currentReady
            ? "Unready"
            : "Ready";

        readyButton.disabled =
            isHost ||
            data.status !== "waiting" ||
            leavingParty;
    }

    // Display the readiness count.
    const readyCount = data.players.filter(
        player => player.is_ready
    ).length;

    readinessStatus.textContent =
        `Players Ready: ${readyCount}/${data.player_count}`;

    // Update the host's Start Game button.
    if (isHost) {

        startButton.textContent = data.can_start
            ? "Start Game (All Players Ready)"
            : "Start Game (Waiting for Players)";
    }

    // Remain disabled until the game engine exists.
    startButton.disabled = !isHost || !data.can_start || startingGame || leavingParty;

    // Update the Leave Party button.
    leaveButton.disabled =
        data.status === "playing" ||
        leavingParty ||
        readinessUpdating;
}

// Retrieves the latest lobby state from Flask.
async function updateLobby() {

    if (!pollingActive) {
        return;
    }

    try {

        const response = await fetch(stateUrl, {
            cache: "no-store"
        });

        // Redirect unauthenticated players.
        if (response.status === 401) {

            pollingActive = false;
            window.location.href = loginUrl;
            return;
        }

        // Redirect players who no longer belong to the room.
        if (response.status === 403 ||
            response.status === 404) {

            pollingActive = false;
            window.location.href = partyUrl;
            return;
        }

        if (!response.ok) {

            throw new Error(
                `HTTP error: ${response.status}`
            );
        }

        // Convert the JSON response into JavaScript data.
        const data = await response.json();

        if (data.status === "playing" && data.game_url) {

            pollingActive = false;

            window.location.href = data.game_url;

            return;
        }

        // Update the room information.
        playerCount.textContent =
            `Players (${data.player_count}/${data.max_players})`;

        roomStatus.textContent =
            `Room Status: ${data.status}`;

        // Update the participating players.
        renderPlayers(data.players);
        updateReadinessControls(data);

        connectionStatus.textContent = "Connected";
        connectionStatus.style.color = "green";

    } catch (error) {

        console.error("Lobby synchronization error:", error);

        connectionStatus.textContent =
            "Connection interrupted. Retrying...";

        connectionStatus.style.color = "red";

        if (readyButton) {
            readyButton.disabled = true;
        }

        leaveButton.disabled = true;

    } finally {

        // Schedule the next request after this one finishes.
        if (pollingActive) {

            setTimeout(updateLobby, 1000);
        }
    }
}


// Sends the player's new readiness to Flask.
async function toggleReady() {

    if (readinessUpdating ||
        leavingParty ||
        currentRoomStatus !== "waiting") {
        return;
    }

    readinessUpdating = true;
    readyButton.disabled = true;
    leaveButton.disabled = true;

    try {

        const response = await fetch(readyUrl, {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                is_ready: !currentReady
            })
        });

        if (response.status === 401) {

            pollingActive = false;
            window.location.href = loginUrl;
            return;
        }

        const data = await response.json();

        if (!response.ok) {

            throw new Error(
                data.error || "Unable to update readiness."
            );
        }

        // Update the local readiness value.
        currentReady = data.is_ready;

        readyButton.textContent = currentReady
            ? "Unready"
            : "Ready";

        actionMessage.textContent = data.message;
        actionMessage.style.color = "green";

    } catch (error) {

        console.error("Readiness update error:", error);

        actionMessage.textContent = error.message;
        actionMessage.style.color = "red";

    } finally {

        readinessUpdating = false;

        // The next successful poll will re-enable
        // the button if the room is still waiting.
    }
}

// Allows the current player to leave the party.
async function leaveParty() {

    if (leavingParty ||
        readinessUpdating ||
        currentRoomStatus === "playing") {
        return;
    }

    // Ask the player to confirm.
    const confirmed = window.confirm(
        "Are you sure you want to leave this party?"
    );

    if (!confirmed) {
        return;
    }

    leavingParty = true;

    leaveButton.disabled = true;

    readyButton.disabled = true;

    try {

        const response = await fetch(leaveUrl, {

            method: "POST"

        });

        if (response.status === 401) {

            pollingActive = false;

            window.location.href = loginUrl;

            return;
        }

        const data = await response.json();

        if (!response.ok) {

            throw new Error(
                data.error || "Unable to leave party."
            );
        }

        // Stop automatic lobby synchronization.
        pollingActive = false;

        // Return to the party menu.
        window.location.href = data.redirect_url;

    } catch (error) {

        console.error("Leave party error:", error);

        actionMessage.textContent = error.message;

        actionMessage.style.color = "red";

    } finally {

        leavingParty = false;
    }
}

async function startGame() {

    if (startingGame || leavingParty ||
        currentRoomStatus !== "waiting") {
        return;
    }

    startingGame = true;
    startButton.disabled = true;
    leaveButton.disabled = true;

    try {

        const response = await fetch(startUrl, {
            method: "POST"
        });

        if (response.status === 401) {

            pollingActive = false;
            window.location.href = loginUrl;
            return;
        }

        const data = await response.json();

        if (!response.ok) {
            throw new Error(
                data.error || "Unable to start game."
            );
        }

        pollingActive = false;

        window.location.href = data.game_url;

    } catch (error) {

        console.error("Start game error:", error);

        actionMessage.textContent = error.message;
        actionMessage.style.color = "red";

    } finally {

        startingGame = false;
    }
}

// Displays all participating players.
function renderPlayers(players) {

    // Remove the previous player list.
    playerList.replaceChildren();

    for (const player of players) {

        const playerContainer = document.createElement("div");

        playerContainer.className = "lobby-player";

        // Create the player's avatar.
        const avatar = document.createElement("img");

        avatar.src = player.avatar_url;
        avatar.alt = "Player Avatar";
        avatar.className = "lobby-avatar";

        // Create the player's username.
        const username = document.createElement("strong");

        username.textContent = player.username;

        // Create the player's role.
        const role = document.createElement("span");

        role.textContent = player.is_host
            ? " (Host)"
            : "";

        // Create the player's readiness status.
        const readiness = document.createElement("span");

        readiness.textContent = player.is_ready
            ? " - Ready"
            : " - Not Ready";

        readiness.style.color = player.is_ready
            ? "green"
            : "gray";

        // Assemble the player entry.
        playerContainer.append(
            avatar,
            username,
            role,
            readiness
        );

        playerList.appendChild(playerContainer);
    }
}

// Listen for readiness button clicks.
if (readyButton) {

    readyButton.addEventListener(
        "click",
        toggleReady
    );
}

if (leaveButton) {

    leaveButton.addEventListener(
        "click",
        leaveParty
    );
}

if (startButton) {

    startButton.addEventListener(
        "click",
        startGame
    );
}

// Begin automatic lobby synchronization.
updateLobby();