// Retrieve profile upload elements from HTML.
const avatarForm = document.getElementById("avatarForm");
const avatarInput = document.getElementById("avatarInput");
const avatarPreview = document.getElementById("avatarPreview");
const uploadButton = document.getElementById("uploadButton");
const profileMessage = document.getElementById("profileMessage");

const MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024;
const ALLOWED_MIME_TYPES = new Set([
    "image/png",
    "image/jpeg",
    "image/webp"
]);

const initialAvatarSrc = avatarPreview ? avatarPreview.src : null;
let previewObjectUrl = null;
let uploadingAvatar = false;

function setProfileMessage(message, isError = false) {
    if (!profileMessage) {
        return;
    }

    profileMessage.textContent = message;
    profileMessage.style.color = isError ? "#fca5a5" : "#86efac";
}

function clearObjectUrl() {
    if (previewObjectUrl) {
        URL.revokeObjectURL(previewObjectUrl);
        previewObjectUrl = null;
    }
}

function validateSelectedFile(file) {
    if (!file) {
        return "Please choose an image file first.";
    }

    if (!ALLOWED_MIME_TYPES.has(file.type)) {
        return "Unsupported format. Please choose a PNG, JPEG, or WebP image.";
    }

    if (file.size > MAX_FILE_SIZE_BYTES) {
        return "File is too large. Maximum file size is 5 MB.";
    }

    return null;
}

if (avatarInput) {
    avatarInput.addEventListener("change", () => {
        clearObjectUrl();

        const file = avatarInput.files && avatarInput.files[0];

        if (!file) {
            if (avatarPreview && initialAvatarSrc) {
                avatarPreview.src = initialAvatarSrc;
            }
            setProfileMessage("", false);
            return;
        }

        const validationError = validateSelectedFile(file);

        if (validationError) {
            avatarInput.value = "";
            if (avatarPreview && initialAvatarSrc) {
                avatarPreview.src = initialAvatarSrc;
            }
            setProfileMessage(validationError, true);
            return;
        }

        if (avatarPreview) {
            previewObjectUrl = URL.createObjectURL(file);
            avatarPreview.src = previewObjectUrl;
        }

        setProfileMessage(`Selected "${file.name}"—ready to upload.`, false);
    });
}

if (avatarForm) {
    avatarForm.addEventListener("submit", (event) => {
        if (uploadingAvatar) {
            event.preventDefault();
            return;
        }

        const file = avatarInput && avatarInput.files ? avatarInput.files[0] : null;
        const validationError = validateSelectedFile(file);

        if (validationError) {
            event.preventDefault();
            setProfileMessage(validationError, true);
            return;
        }

        uploadingAvatar = true;

        if (uploadButton) {
            uploadButton.disabled = true;
            uploadButton.textContent = "Uploading...";
        }

        if (avatarInput) {
            avatarInput.disabled = true;
        }

        setProfileMessage("Uploading profile picture...", false);
    });
}

// Reset state if returning via browser history.
window.addEventListener("pageshow", () => {
    uploadingAvatar = false;

    if (uploadButton) {
        uploadButton.disabled = false;
        uploadButton.textContent = "Upload Picture";
    }

    if (avatarInput) {
        avatarInput.disabled = false;
    }
});
