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
const joinNotification = document.getElementById("joinNotification");

let pollingActive = true;
let currentReady = false;
let currentRoomStatus = null;
let readinessUpdating = false;
let leavingParty = false;
let startingGame = false;

let knownPlayerMap = new Map();
let firstPollDone = false;

// Displays a temporary banner message.
function showBanner(message, color) {

    if (!joinNotification) {
        return;
    }

    joinNotification.textContent = message;
    joinNotification.style.backgroundColor = color;
    joinNotification.style.color = "white";
    joinNotification.style.display = "block";

    setTimeout(() => {
        joinNotification.style.display = "none";
    }, 3500);
}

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

    // Update host controls.
    if (isHost) {

        startButton.textContent = data.can_start
            ? "Start Game (All Players Ready)"
            : "Start Game (Waiting for Players)";

        startButton.disabled = !data.can_start || startingGame;
    }

    // Update guest readiness controls.
    if (!isHost && !readinessUpdating) {

        currentReady = currentPlayer.is_ready;

        readyButton.textContent = currentReady
            ? "Unready"
            : "Ready Up";

        readyButton.style.backgroundColor = currentReady
            ? "#f59e0b"
            : "#10b981";

        readyButton.style.color = "white";

        readyButton.disabled =
            data.status !== "waiting" ||
            leavingParty;
    }

    // Display the readiness count.
    const readyCount = data.players.filter(
        player => player.is_ready
    ).length;

    readinessStatus.textContent =
        `Players Ready: ${readyCount}/${data.player_count}`;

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

        // Redirect all players immediately when the host starts the game.
        if (data.status === "playing" && data.game_url) {

            pollingActive = false;
            connectionStatus.textContent = "Game starting! Launching...";
            connectionStatus.style.color = "green";
            window.location.href = data.game_url;
            return;
        }

        // Announce newly joined or departed players.
        if (firstPollDone) {

            const currentIds = new Set(
                data.players.map(player => player.user_id)
            );

            for (const player of data.players) {

                if (!knownPlayerMap.has(player.user_id)) {
                    showBanner(
                        `🎉 ${player.username} joined the party!`,
                        "#2563eb"
                    );
                }
            }

            for (const [id, username] of knownPlayerMap.entries()) {

                if (!currentIds.has(id)) {
                    showBanner(
                        `${username} left the party.`,
                        "#dc2626"
                    );
                }
            }
        }

        knownPlayerMap.clear();

        for (const player of data.players) {
            knownPlayerMap.set(player.user_id, player.username);
        }

        firstPollDone = true;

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
            : "Ready Up";

        readyButton.style.backgroundColor = currentReady
            ? "rgb(255,0,0)"
            : "rgb(0, 210, 0)";

        actionMessage.textContent = data.message;
        actionMessage.style.color = "green";

    } catch (error) {

        console.error("Readiness update error:", error);

        actionMessage.textContent = error.message;
        actionMessage.style.color = "red";

    } finally {

        readinessUpdating = false;
        readyButton.disabled = false;
        leaveButton.disabled = false;
    }
}

// Host starts the game.
async function startGame() {

    if (startingGame || !startUrl) {
        return;
    }

    startingGame = true;
    startButton.disabled = true;

    try {

        const response = await fetch(startUrl, {
            method: "POST"
        });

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

        startingGame = false;
        startButton.disabled = false;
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

        role.style.color = "#2563eb";

        // Create the player's readiness status.
        const readiness = document.createElement("span");

        readiness.textContent = player.is_ready
            ? " - Ready"
            : " - Not Ready";

        readiness.style.color = player.is_ready
            ? "green"
            : "gray";

        readiness.style.fontWeight = player.is_ready
            ? "bold"
            : "normal";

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

// Listen for button clicks.
if (readyButton) {

    readyButton.addEventListener(
        "click",
        toggleReady
    );
}

if (startButton) {

    startButton.addEventListener(
        "click",
        startGame
    );
}

if (leaveButton) {

    leaveButton.addEventListener(
        "click",
        leaveParty
    );
}

// Begin automatic lobby synchronization.
updateLobby();