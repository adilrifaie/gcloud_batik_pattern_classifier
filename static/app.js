"use strict";

const byId = id => document.getElementById(id);
const drop = byId("drop");
const input = byId("file");
const gallery = byId("gallery");
const rows = byId("rows");
const preview = byId("preview");
let current = null;
let busy = false;

async function checkHealth() {
  const status = byId("status");
  try {
    const response = await fetch("/health", {cache: "no-store"});
    if (!response.ok) throw new Error();
    const {classes} = await response.json();
    status.title = classes.join(", ");
    status.textContent = "API online";
    status.className = "online";
    if (!classes.includes("Indonesia")) {
      byId("class-label").textContent = "Predicted motif";
      byId("subtitle").textContent = "Upload a batik image to identify its motif and explore its cultural context.";
    }
  } catch {
    status.textContent = "API offline";
    status.className = "offline";
  }
}

function setBusy(value) {
  busy = value;
  for (const button of document.querySelectorAll(".panels button")) button.disabled = value;
  byId("again").textContent = value ? "Analyzing…" : "Run again";
  byId("placeholder").classList.toggle("loading", value);
}

function message(title, description) {
  byId("placeholder").hidden = false;
  byId("result").hidden = true;
  byId("message").textContent = title;
  byId("description").textContent = description;
  byId("backend").textContent = byId("total").textContent = "—";
}

function reset() {
  if (preview.src) URL.revokeObjectURL(preview.src);
  preview.removeAttribute("src");
  current = null;
  byId("chosen").hidden = true;
  drop.hidden = false;
  for (const button of gallery.children) button.classList.remove("selected");
  message("Awaiting image", "Upload an image or select a sample to see your prediction.");
}

function showResult(data, elapsed) {
  const confidence = data.confidence.toFixed(2) + "%";
  const inference = data.inference_time_ms.toFixed(2);
  const total = elapsed.toFixed(2);
  byId("placeholder").hidden = true;
  byId("result").hidden = false;
  byId("prediction").textContent = data.predicted_class;
  byId("confidence").textContent = confidence;
  byId("bar").value = data.confidence;
  byId("note").textContent = data.cultural_info;
  byId("backend").textContent = inference;
  byId("total").textContent = total;
  const row = rows.insertRow(0);
  const time = new Date().toLocaleTimeString([], {hour12:false});
  for (const value of [time, current.name, data.predicted_class, confidence, inference, total]) {
    row.insertCell().textContent = value;
  }
  if (rows.rows.length > 10) rows.deleteRow(-1);
  byId("no-history").hidden = true;
  byId("clear").disabled = false;
}

async function predict() {
  setBusy(true);
  message("Analyzing image…", "Waiting for the classifier.");
  const form = new FormData();
  form.append("file", current);
  try {
    const start = performance.now();
    const response = await fetch("/predict", {
      method: "POST", body: form, signal: AbortSignal.timeout(60000)
    });
    const data = await response.json();
    const elapsed = performance.now() - start;
    if (!response.ok) {
      message("Unable to classify", typeof data.detail === "string" ? data.detail : "Try another image.");
      return;
    }
    showResult(data, elapsed);
    if (byId("status").className !== "online") checkHealth();
  } catch (error) {
    message("Request failed", error.name === "TimeoutError" ? "Request timed out. Try again." : "Check your connection and try again.");
    checkHealth();
  } finally {
    setBusy(false);
  }
}

async function select(file, button) {
  if (busy || !file) return;
  reset();
  if (!["image/jpeg", "image/png", "image/webp"].includes(file.type) || file.size > 8 * 1024 ** 2) {
    message("Unsupported upload", "Choose a JPG, PNG or WebP up to 8 MB.");
    return;
  }
  setBusy(true);
  preview.src = URL.createObjectURL(file);
  try {
    await preview.decode();
  } catch {
    reset();
    message("Cannot open image", "Choose a valid JPG, PNG or WebP file.");
    return;
  } finally {
    setBusy(false);
  }
  current = file;
  if (button) button.classList.add("selected");
  drop.hidden = true;
  byId("chosen").hidden = false;
  byId("filename").textContent = file.name;
  await predict();
}

drop.onclick = () => input.click();
input.onchange = () => {
  select(input.files[0]);
  input.value = "";
};
for (const event of ["dragover", "drop"]) {
  window.addEventListener(event, e => e.preventDefault());
}
drop.ondragover = () => drop.classList.add("over");
drop.ondragleave = () => drop.classList.remove("over");
drop.ondrop = event => {
  drop.classList.remove("over");
  select(event.dataTransfer.files[0]);
};
byId("again").onclick = predict;
byId("remove").onclick = reset;
byId("clear").onclick = () => {
  rows.replaceChildren();
  byId("no-history").hidden = false;
  byId("clear").disabled = true;
};

for (const id of ["03", "01", "13", "19", "09"]) {
  const name = "test_batik_" + id + ".jpg";
  const button = document.createElement("button");
  const image = new Image();
  image.src = "/static/samples/" + name;
  image.alt = "Classify batik sample " + id;
  button.append(image);
  button.onclick = async () => {
    setBusy(true);
    try {
      const response = await fetch(image.src);
      if (!response.ok) throw new Error();
      const blob = await response.blob();
      setBusy(false);
      await select(new File([blob], name, {type: blob.type}), button);
    } catch {
      setBusy(false);
      message("Sample unavailable", "Choose another sample or upload your own image.");
    }
  };
  gallery.append(button);
}
checkHealth();
