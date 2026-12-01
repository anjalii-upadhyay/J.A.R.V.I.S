"use strict";

const form = document.querySelector("#login-form");
const pin = document.querySelector("#pin");
const button = document.querySelector("#login-button");
const errorNode = document.querySelector("#login-error");

function showError(message) {
  errorNode.textContent = message;
  errorNode.hidden = false;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  button.disabled = true;
  errorNode.hidden = true;
  try {
    const response = await fetch("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json", "ngrok-skip-browser-warning": "1" },
      body: JSON.stringify({ pin: pin.value }),
      cache: "no-store",
    });
    const result = await response.json().catch(() => ({}));
    if (response.ok) {
      location.reload();
      return;
    }
    showError(result.error || `Sign-in failed (${response.status}).`);
    pin.select();
  } catch (error) {
    showError("Couldn't reach Jarvis. Check the connection and try again.");
  } finally {
    button.disabled = false;
  }
});
