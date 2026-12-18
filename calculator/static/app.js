"use strict";

const PARTIAL_NUMBER = /^[+-]?(?:\d*\.?\d*)?$/;
const IDLE_HINT = "Enter two numbers to begin.";
const INPUT_HINT = "Use digits, one decimal point and a leading minus sign.";
const PLACEHOLDER = "\u2014";

const firstInput = document.getElementById("first");
const secondInput = document.getElementById("second");
const expressionEl = document.getElementById("expression");
const resultEl = document.getElementById("result");
const statusEl = document.getElementById("status");
const clearButton = document.getElementById("clear");
const opButtons = Array.from(document.querySelectorAll(".op-btn"));

let selectedOperation = "+";
let requestId = 0;

function render(data) {
  const state = data.status || "error";
  expressionEl.textContent = data.expression || "\u00a0";
  resultEl.textContent = data.result || PLACEHOLDER;
  resultEl.dataset.state = state;
  statusEl.textContent = data.message || "";
  statusEl.dataset.state = state;
}

function selectOperation(symbol) {
  selectedOperation = symbol;
  for (const button of opButtons) {
    const active = button.dataset.op === symbol;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
  }
}

async function refresh() {
  const current = ++requestId;
  const payload = {
    left: firstInput.value,
    right: secondInput.value,
    operation: selectedOperation,
  };
  try {
    const response = await fetch("/api/calculate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (current !== requestId) return;
    render(data);
  } catch (_error) {
    if (current !== requestId) return;
    render({
      status: "error",
      expression: "",
      result: "Error",
      message: "Unable to reach the calculator service.",
    });
  }
}

function attachNumberField(input) {
  let lastValid = input.value;
  input.addEventListener("input", () => {
    if (PARTIAL_NUMBER.test(input.value)) {
      lastValid = input.value;
      refresh();
    } else {
      // Reject the keystroke or paste and keep the previous value, matching
      // the Tkinter entry validator.
      input.value = lastValid;
      requestId += 1; // Ignore any in-flight request.
      statusEl.textContent = INPUT_HINT;
      statusEl.dataset.state = "error";
    }
  });
  input.addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    event.preventDefault();
    refresh();
    if (input === firstInput && secondInput.value.trim() === "") {
      secondInput.focus();
    }
  });
}

for (const button of opButtons) {
  button.addEventListener("click", () => {
    selectOperation(button.dataset.op);
    refresh();
  });
}

clearButton.addEventListener("click", () => {
  requestId += 1; // Ignore any in-flight request.
  firstInput.value = "";
  secondInput.value = "";
  selectOperation("+");
  render({
    status: "idle",
    expression: "",
    result: PLACEHOLDER,
    message: IDLE_HINT,
  });
  firstInput.focus();
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    clearButton.click();
  }
});

attachNumberField(firstInput);
attachNumberField(secondInput);

refresh();
