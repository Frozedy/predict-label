const $ = (id) => document.getElementById(id);
const STAGES = ["crawling", "extracting", "predicting", "reporting"];
const STAGE_TEXT = {
  queued: "Waiting for a free worker",
  crawling: "Loading pages in a browser",
  extracting: "Measuring accessibility features",
  predicting: "Predicting the score",
  reporting: "Writing the PDF report",
};
const TIMING_LABELS = {
  crawl_and_render_s: "Crawl and browser checks",
  static_analysis_s: "HTML analysis",
  prediction_s: "Prediction",
  report_s: "PDF report",
};

let timer = null;

function show(section) {
  for (const id of ["progress", "error", "result"]) $(id).hidden = id !== section;
}

function setStage(stage) {
  const current = STAGES.indexOf(stage);
  document.querySelectorAll(".steps li").forEach((li, i) => {
    li.classList.toggle("done", current > i || stage === "done");
    li.classList.toggle("active", current === i);
  });
  if (STAGE_TEXT[stage]) $("status-live").textContent = STAGE_TEXT[stage];
}

function validate(value) {
  try {
    const url = new URL(value);
    return ["http:", "https:"].includes(url.protocol) ? null : "The address must start with http:// or https://";
  } catch {
    return "Enter a full address, for example https://www.example.gov.tn";
  }
}

function fieldError(message) {
  $("url-error").textContent = message || "";
  $("url-error").hidden = !message;
  $("url").setAttribute("aria-invalid", message ? "true" : "false");
}

function renderResult(job) {
  const p = job.prediction;
  $("score").textContent = p.score.toFixed(0);
  const [low, high] = p.interval;
  $("interval").textContent =
    `Likely range: ${low.toFixed(0)} to ${high.toFixed(0)} (${Math.round(p.interval_coverage * 100)}% prediction interval)`;
  $("band").style.left = `${low}%`;
  $("band").style.width = `${high - low}%`;
  $("marker").style.left = `${p.score}%`;

  const ood = p.out_of_range || [];
  $("ood").hidden = ood.length === 0;
  $("ood").textContent = `This site differs from the sites the model was trained on (${ood.length} measurement${ood.length > 1 ? "s" : ""} `
    + `outside the training range: ${ood.join(", ")}). Treat the score with extra caution.`;

  const verdict = $("verdict");
  if (low >= 80) {
    verdict.textContent = "Likely above the 80/100 AA threshold";
    verdict.className = "verdict good";
  } else if (high >= 80) {
    verdict.textContent = "Close to the 80/100 threshold: fix the criteria below first";
    verdict.className = "verdict warn";
  } else {
    verdict.textContent = "Likely below the 80/100 threshold: rework needed before filing";
    verdict.className = "verdict bad";
  }

  const list = $("blockers");
  list.replaceChildren();
  const worst = Math.max(...p.top_blockers.map((b) => Math.abs(b.impact_points)), 1);
  for (const b of p.top_blockers) {
    const li = document.createElement("li");
    li.innerHTML = `
      <div class="blocker-head">
        <span><span class="blocker-code"></span> <span class="blocker-name"></span></span>
        <span class="blocker-points"></span>
      </div>
      <div class="bar" aria-hidden="true"><span></span></div>`;
    li.querySelector(".blocker-code").textContent = b.criterion;
    li.querySelector(".blocker-name").textContent = b.name;
    li.querySelector(".blocker-points").textContent = `${b.impact_points.toFixed(1)} pts`;
    li.querySelector(".bar span").style.width = `${(Math.abs(b.impact_points) / worst) * 100}%`;
    list.append(li);
  }
  $("no-blockers").hidden = p.top_blockers.length > 0;

  $("pages").replaceChildren(...job.pages.map((url) => {
    const li = document.createElement("li");
    li.textContent = url;
    return li;
  }));
  const timings = $("timings");
  timings.replaceChildren();
  for (const [key, value] of Object.entries(job.timings)) {
    const dt = document.createElement("dt");
    const dd = document.createElement("dd");
    dt.textContent = TIMING_LABELS[key] || key;
    dd.textContent = `${value.toFixed(1)} s`;
    timings.append(dt, dd);
  }
  const dt = document.createElement("dt");
  const dd = document.createElement("dd");
  dt.textContent = "Total";
  dd.textContent = `${job.duration_s.toFixed(1)} s`;
  timings.append(dt, dd);

  $("pdf-link").href = job.report_url;
  show("result");
  $("result-title").focus({ preventScroll: true });
  $("result").scrollIntoView({ behavior: "smooth", block: "start" });
  $("status-live").textContent = `Analysis finished. Predicted score ${p.score.toFixed(0)} out of 100.`;
}

async function poll(jobId, started) {
  const response = await fetch(`/analyses/${jobId}`);
  const job = await response.json();
  setStage(job.stage);
  if (job.status === "done") return finish(() => renderResult(job));
  if (job.status === "failed") return finish(() => {
    $("error-message").textContent = job.error?.message || "Unknown error.";
    show("error");
  });
  setTimeout(() => poll(jobId, started), 1000);
}

function finish(render) {
  clearInterval(timer);
  $("submit").disabled = false;
  $("submit").textContent = "Analyse the website";
  render();
}

$("analysis-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const url = $("url").value.trim();
  const problem = validate(url);
  fieldError(problem);
  if (problem) return $("url").focus();

  $("submit").disabled = true;
  $("submit").textContent = "Analysing…";
  $("progress-url").textContent = url;
  setStage("queued");
  show("progress");

  const started = Date.now();
  $("elapsed").textContent = "0";
  timer = setInterval(() => { $("elapsed").textContent = Math.round((Date.now() - started) / 1000); }, 1000);

  try {
    const response = await fetch("/analyses", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url, service_type: $("service_type").value, lang: $("lang").value }),
    });
    if (!response.ok) throw new Error("The server rejected the request. Check the address and try again.");
    const job = await response.json();
    poll(job.job_id, started);
  } catch (err) {
    finish(() => {
      $("error-message").textContent = err.message;
      show("error");
    });
  }
});

fetch("/health").then((r) => r.json()).then((h) => { $("model-version").textContent = `· model ${h.model_version}`; }).catch(() => {});
