// 识别工作台交互：选择/拖拽文件、示例音频、调用识别接口并渲染结果
(function () {
  const root = document.getElementById("recognizer");
  if (!root) return;

  const input = document.getElementById("audio-input");
  const zone = document.getElementById("dropzone");
  const fileName = document.getElementById("file-name");
  const submit = document.getElementById("btn-recognize");
  const status = document.getElementById("status");
  const resultBox = document.getElementById("result");

  let currentFile = null;

  function showStatus(text, type) {
    status.textContent = text || "";
    status.className = "flash " + (type || "");
    status.style.display = text ? "block" : "none";
  }

  function pickFile(file) {
    currentFile = file;
    fileName.textContent = file ? "已选择：" + file.name : "";
    showStatus("", "");
  }

  // 点击选择
  zone.addEventListener("click", () => input.click());
  input.addEventListener("change", () => pickFile(input.files[0] || null));

  // 拖拽选择
  ["dragenter", "dragover"].forEach((evt) =>
    zone.addEventListener(evt, (e) => {
      e.preventDefault();
      zone.classList.add("drag");
    })
  );
  ["dragleave", "drop"].forEach((evt) =>
    zone.addEventListener(evt, (e) => {
      e.preventDefault();
      zone.classList.remove("drag");
    })
  );
  zone.addEventListener("drop", (e) => {
    const file = e.dataTransfer.files && e.dataTransfer.files[0];
    if (file) pickFile(file);
  });

  // 示例音频：拉取静态文件后按普通文件上传，方便现场演示
  document.querySelectorAll("[data-sample]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      showStatus("正在加载示例音频…", "");
      try {
        const resp = await fetch("/static/samples/" + btn.dataset.sample);
        const blob = await resp.blob();
        pickFile(new File([blob], btn.dataset.sample, { type: blob.type || "audio/wav" }));
        showStatus("示例音频已就绪，点击“开始识别”", "ok");
      } catch (e) {
        showStatus("示例音频加载失败", "error");
      }
    });
  });

  function renderResult(data, id) {
    const r = data.result;
    document.getElementById("res-label").textContent = r.label_cn;
    document.getElementById("res-en").textContent = r.label;
    document.getElementById("res-conf").textContent = (r.confidence * 100).toFixed(1) + "%";

    const levelBadge = document.getElementById("res-level");
    levelBadge.textContent = "提醒等级：" + r.level;
    levelBadge.className = "badge " + (r.urgent ? "danger" : "brand");

    const advice = document.getElementById("res-advice");
    advice.textContent = r.advice;
    advice.className = "advice" + (r.urgent ? " urgent" : "");

    const box = document.getElementById("res-candidates");
    box.innerHTML = "";
    r.top3.forEach((item) => {
      const row = document.createElement("div");
      row.className = "candidate";
      row.innerHTML =
        '<span class="name">' + item.label_cn + "</span>" +
        '<span class="bar"><i style="width:' + (item.prob * 100).toFixed(1) + '%"></i></span>' +
        '<span class="val">' + (item.prob * 100).toFixed(1) + "%</span>";
      box.appendChild(row);
    });

    const empty = document.getElementById("result-empty");
    if (empty) empty.style.display = "none";

    resultBox.classList.add("show");
    resultBox.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  async function recognize() {
    if (!currentFile) {
      showStatus("请先选择一段音频，或点击下方示例音频", "error");
      return;
    }
    if (currentFile.size > 16 * 1024 * 1024) {
      showStatus("文件超过 16MB，请截取更短的音频后再试", "error");
      return;
    }

    submit.disabled = true;
    showStatus("正在提取特征并识别，请稍候…", "");

    const form = new FormData();
    form.append("audio", currentFile);

    try {
      const resp = await fetch("/api/predict", { method: "POST", body: form });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        showStatus(data.error || "识别失败，请稍后重试", "error");
        return;
      }
      showStatus("识别完成，已自动保存到“我的记录”", "ok");
      renderResult(data, data.id);
    } catch (e) {
      showStatus("网络异常，无法连接识别服务", "error");
    } finally {
      submit.disabled = false;
    }
  }

  submit.addEventListener("click", recognize);
})();
