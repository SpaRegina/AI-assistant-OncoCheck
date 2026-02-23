const roleScreen = document.getElementById("role-screen");
const analysisScreen = document.getElementById("analysis-screen");
const roleBadge = document.getElementById("role-badge");
const changeRoleBtn = document.getElementById("change-role");

const analysisForm = document.getElementById("analysis-form");
const analyzeBtn = document.getElementById("analyze-btn");
const analyzeBtnLabel = document.getElementById("analyze-btn-label");
const analyzeSpinner = document.getElementById("analyze-spinner");

const assistantMessage = document.getElementById("assistant-message");
const resultCard = document.getElementById("result-card");
const errorMessage = document.getElementById("error-message");
const chatShell = document.getElementById("chat-shell");

const requestTypeInput = document.getElementById("request-type");
const requestTypeResultEl = document.getElementById("request-type-result");
const contextFoundEl = document.getElementById("context-found");
const statusEl = document.getElementById("status");
const sourcesEl = document.getElementById("sources");
const issuesEl = document.getElementById("issues");

const wizardTitle = document.getElementById("wizard-title");

const medicalHistoryEl = document.getElementById("medical-history");
const medicalDropzone = document.getElementById("medical-dropzone");
const medicalFileChip = document.getElementById("medical-file-chip");
const medicalFileName = document.getElementById("medical-file-name");
const removeMedicalFileBtn = document.getElementById("remove-medical-file");

const latestTreatmentEl = document.getElementById("latest-treatment");
const latestDropzone = document.getElementById("latest-dropzone");
const latestFileChip = document.getElementById("latest-file-chip");
const latestFileName = document.getElementById("latest-file-name");
const removeLatestFileBtn = document.getElementById("remove-latest-file");
const latestBlock = document.getElementById("latest-block");

const doctorGate = document.getElementById("doctor-gate");
const doctorLicenseInput = document.getElementById("doctor-license-input");
const doctorLicenseConfirmBtn = document.getElementById("doctor-license-confirm");
const doctorLicenseCancelBtn = document.getElementById("doctor-license-cancel");
const doctorLicenseError = document.getElementById("doctor-license-error");

const roleOptions = Array.from(document.querySelectorAll(".role-option"));
const requestTiles = Array.from(document.querySelectorAll(".request-tile"));

let selectedRole = null;
let typingTimer = null;

function clearTypingAnimation() {
  if (typingTimer) {
    clearInterval(typingTimer);
    typingTimer = null;
  }
  assistantMessage.classList.remove("typing");
}

function animateAssistantMessage(text) {
  clearTypingAnimation();

  assistantMessage.textContent = "";
  assistantMessage.classList.remove("hidden", "reveal");
  assistantMessage.classList.add("typing");

  let index = 0;
  const speedMs = Math.min(26, Math.max(12, Math.floor(1700 / Math.max(text.length, 1))));

  typingTimer = setInterval(() => {
    index += 1;
    assistantMessage.textContent = text.slice(0, index);
    if (index >= text.length) {
      clearTypingAnimation();
      assistantMessage.classList.add("reveal");
    }
  }, speedMs);
}

function getRoleLabel(role) {
  return role === "doctor" ? "Врач" : "Пациент";
}

function getModeLabel(mode) {
  return mode === "next_steps" ? "План лечения" : "Аудит лечения";
}

function updateWizardNarrative() {
  const isReview = requestTypeInput.value === "treatment_review";
  wizardTitle.textContent = isReview ? "Аудит плана лечения" : "План дальнейшей тактики";
}

function setRole(role) {
  selectedRole = role;
  roleOptions.forEach((button) => {
    button.classList.toggle("active", button.dataset.role === role);
  });

  roleBadge.textContent = role === "doctor" ? "Врач" : "Пациент";
  roleScreen.classList.add("hidden");
  analysisScreen.classList.remove("hidden");
  assistantMessage.classList.add("hidden");
  resultCard.classList.add("hidden");
  errorMessage.classList.add("hidden");
  chatShell.classList.add("hidden");
}

function openDoctorGate() {
  doctorGate.classList.remove("hidden");
  doctorLicenseError.classList.add("hidden");
  doctorLicenseInput.value = "";
  doctorLicenseInput.focus();
}

function closeDoctorGate() {
  doctorGate.classList.add("hidden");
  doctorLicenseError.classList.add("hidden");
  doctorLicenseInput.value = "";
  roleOptions.forEach((button) => {
    button.classList.remove("active");
  });
}

function isValidDoctorLicense(rawValue) {
  const normalized = rawValue.replace(/\s+/g, "");
  return /^[A-Za-zА-Яа-я0-9-]{6,20}$/.test(normalized);
}

function setRequestType(type) {
  requestTypeInput.value = type;
  requestTiles.forEach((tile) => {
    tile.classList.toggle("active", tile.dataset.requestType === type);
  });
  updateWizardNarrative();
  updateLatestTreatmentFieldState();
}

function mapComplianceStatus(rawStatus) {
  const statusMap = {
    compliant: "Соответствует по доступным структурированным данным",
    non_compliant: "Обнаружены признаки несоответствия",
    partial: "Частичное соответствие",
    insufficient_data: "Недостаточно структурированных данных для окончательной оценки",
  };
  return statusMap[rawStatus] || rawStatus || "не определено";
}

function renderIssues(issues) {
  issuesEl.innerHTML = "";

  if (!issues || issues.length === 0) {
    const li = document.createElement("li");
    li.textContent = "Критичных несоответствий не выявлено.";
    issuesEl.appendChild(li);
    return;
  }

  issues.forEach((issue) => {
    const li = document.createElement("li");
    li.textContent = `${issue.severity}: ${issue.description}`;
    issuesEl.appendChild(li);
  });
}

function renderSources(sources, contextFound) {
  sourcesEl.innerHTML = "";

  if (!sources || sources.length === 0) {
    const li = document.createElement("li");
    li.textContent = contextFound
      ? "Релевантный контекст найден, но источник не размечен в индексе рекомендаций."
      : "По текущему запросу не найдено совпадений в локальной базе рекомендаций.";
    sourcesEl.appendChild(li);
    return;
  }

  sources.forEach((item) => {
    const li = document.createElement("li");
    const title = item.title || "Клинический документ";
    const source = item.source || "";

    if (source.startsWith("http://") || source.startsWith("https://")) {
      const anchor = document.createElement("a");
      anchor.href = source;
      anchor.target = "_blank";
      anchor.rel = "noopener noreferrer";
      anchor.textContent = `${title} (${source})`;
      li.appendChild(anchor);
    } else {
      li.textContent = source ? `${title} (${source})` : title;
    }

    sourcesEl.appendChild(li);
  });
}

function renderResult(payload) {
  chatShell.classList.remove("hidden");
  animateAssistantMessage(payload.response_text || "Анализ завершен.");

  requestTypeResultEl.textContent =
    payload.request_type === "next_steps"
      ? "План дальнейшей тактики"
      : "Аудит плана лечения";

  contextFoundEl.textContent = payload.guidelines_context_found
    ? "Да, использованы релевантные рекомендации"
    : "Нет, релевантный фрагмент не найден в локальном индексе";

  renderSources(payload.guideline_sources || [], payload.guidelines_context_found);

  if (payload.verification) {
    const complianceStatus = payload.verification.compliance_status;
    statusEl.textContent = mapComplianceStatus(complianceStatus);

    const issues = payload.verification.issues || [];
    if (issues.length > 0) {
      renderIssues(issues);
    } else if (complianceStatus === "insufficient_data") {
      issuesEl.innerHTML = "";
      const li = document.createElement("li");
      li.textContent =
        "Для строгого аудита недостаточно структурированных данных: дозы, даты циклов, ECOG, молекулярные маркеры и противопоказания.";
      issuesEl.appendChild(li);
    } else {
      renderIssues([]);
    }
  } else {
    statusEl.textContent = "Структурная проверка не применялась (режим рекомендаций)";
    issuesEl.innerHTML = "";
    const li = document.createElement("li");
    li.textContent = "В этом режиме система формирует предложения по дальнейшей тактике, без аудита последнего назначения.";
    issuesEl.appendChild(li);
  }

  resultCard.classList.remove("hidden");
  errorMessage.classList.add("hidden");
}

function renderError(message) {
  clearTypingAnimation();
  chatShell.classList.remove("hidden");
  errorMessage.textContent = message;
  errorMessage.classList.remove("hidden");
}

function setUploadState(dropzone, chip, fileNameNode, file) {
  const hasFile = Boolean(file);
  dropzone.classList.toggle("has-file", hasFile);
  chip.classList.toggle("hidden", !hasFile);
  if (file && fileNameNode) {
    fileNameNode.textContent = file.name;
  }
}

function attachDropzoneEvents(dropzone, input) {
  ["dragenter", "dragover"].forEach((eventName) => {
    dropzone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropzone.classList.add("drag-over");
    });
  });

  ["dragleave", "drop"].forEach((eventName) => {
    dropzone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropzone.classList.remove("drag-over");
    });
  });

  dropzone.addEventListener("drop", (event) => {
    const files = event.dataTransfer?.files;
    if (!files || files.length === 0) {
      return;
    }
    const dt = new DataTransfer();
    dt.items.add(files[0]);
    input.files = dt.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
  });
}

function updateLatestTreatmentFieldState() {
  const isAuditMode = requestTypeInput.value === "treatment_review";
  latestTreatmentEl.required = isAuditMode;
  latestBlock.classList.toggle("hidden", !isAuditMode);
  latestBlock.classList.toggle("highlight", isAuditMode && !latestTreatmentEl.files[0]);
}

function resetFileInput(input, dropzone, chip, fileNameNode) {
  input.value = "";
  setUploadState(dropzone, chip, fileNameNode, null);
}

function resetToInitialState() {
  clearTypingAnimation();
  selectedRole = null;

  analysisForm.reset();
  setRequestType("treatment_review");
  updateWizardNarrative();
  medicalFileChip.classList.add("hidden");
  latestFileChip.classList.add("hidden");
  assistantMessage.classList.add("hidden");
  resultCard.classList.add("hidden");
  errorMessage.classList.add("hidden");
  chatShell.classList.add("hidden");
  closeDoctorGate();
}

roleOptions.forEach((button) => {
  button.addEventListener("click", () => {
    if (button.dataset.role === "doctor") {
      roleOptions.forEach((item) => {
        item.classList.toggle("active", item.dataset.role === "doctor");
      });
      openDoctorGate();
      return;
    }
    closeDoctorGate();
    setRole(button.dataset.role);
  });
});

doctorLicenseConfirmBtn.addEventListener("click", () => {
  const licenseValue = doctorLicenseInput.value.trim();
  if (!licenseValue) {
    doctorLicenseError.textContent = "Укажите номер удостоверения для доступа к расширенным функциям врача.";
    doctorLicenseError.classList.remove("hidden");
    return;
  }
  if (!isValidDoctorLicense(licenseValue)) {
    doctorLicenseError.textContent = "Номер должен содержать 6-20 символов: буквы, цифры или дефис.";
    doctorLicenseError.classList.remove("hidden");
    return;
  }
  closeDoctorGate();
  setRole("doctor");
});

doctorLicenseCancelBtn.addEventListener("click", () => {
  closeDoctorGate();
});

doctorLicenseInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    doctorLicenseConfirmBtn.click();
  }
});

doctorLicenseInput.addEventListener("input", () => {
  if (!doctorLicenseError.classList.contains("hidden")) {
    doctorLicenseError.classList.add("hidden");
  }
});

requestTiles.forEach((tile) => {
  tile.addEventListener("click", () => setRequestType(tile.dataset.requestType));
});

medicalHistoryEl.addEventListener("change", () => {
  setUploadState(medicalDropzone, medicalFileChip, medicalFileName, medicalHistoryEl.files[0]);
});

latestTreatmentEl.addEventListener("change", () => {
  setUploadState(latestDropzone, latestFileChip, latestFileName, latestTreatmentEl.files[0]);
  updateLatestTreatmentFieldState();
});

removeMedicalFileBtn.addEventListener("click", () => {
  resetFileInput(medicalHistoryEl, medicalDropzone, medicalFileChip, medicalFileName);
});

removeLatestFileBtn.addEventListener("click", () => {
  resetFileInput(latestTreatmentEl, latestDropzone, latestFileChip, latestFileName);
  updateLatestTreatmentFieldState();
});

attachDropzoneEvents(medicalDropzone, medicalHistoryEl);
attachDropzoneEvents(latestDropzone, latestTreatmentEl);

changeRoleBtn.addEventListener("click", () => {
  resetToInitialState();
  analysisScreen.classList.add("hidden");
  roleScreen.classList.remove("hidden");
});

analysisForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  if (!selectedRole) {
    renderError("Сначала выберите роль: врач или пациент.");
    return;
  }

  const medicalHistory = medicalHistoryEl.files[0];
  const latestTreatment = latestTreatmentEl.files[0];
  const requestType = requestTypeInput.value;

  if (!medicalHistory) {
    medicalDropzone.classList.add("error-state");
    renderError("Добавьте файл с историей болезни перед запуском анализа.");
    return;
  }
  medicalDropzone.classList.remove("error-state");

  if (requestType === "treatment_review" && !latestTreatment) {
    latestDropzone.classList.add("error-state");
    renderError("Для режима аудита требуется файл с последним назначением лечения.");
    return;
  }
  latestDropzone.classList.remove("error-state");

  const formData = new FormData();
  formData.append("role", selectedRole);
  formData.append("request_type", requestType);
  formData.append("medical_history", medicalHistory);
  if (latestTreatment) {
    formData.append("latest_treatment", latestTreatment);
  }

  analyzeBtn.disabled = true;
  analyzeBtnLabel.textContent = "ИИ изучает документы...";
  analyzeSpinner.classList.remove("hidden");
  errorMessage.classList.add("hidden");

  try {
    const response = await fetch("/api/v1/clinical-assistant", {
      method: "POST",
      body: formData,
    });

    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || "Не удалось выполнить анализ документов.");
    }

    renderResult(data);
  } catch (error) {
    renderError(error.message || "Ошибка при анализе документов.");
  } finally {
    analyzeBtn.disabled = false;
    analyzeBtnLabel.textContent = "Запустить проверку";
    analyzeSpinner.classList.add("hidden");
  }
});

setRequestType("treatment_review");
