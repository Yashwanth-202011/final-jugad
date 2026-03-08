// State Management
let currentWorkspace = "";
let imageList = [];
let currentPdf = null;
let currentPageNum = 1;
let pdfScale = 1.5;

// Elements
const ollamaStatus = document.getElementById('ollama-status');
const ollamaPathInput = document.getElementById('ollama-path');
const btnStartOllama = document.getElementById('btn-start-ollama');
const btnPullModel = document.getElementById('btn-pull-model');
const progressContainer = document.getElementById('install-progress-container');
const progressBar = document.getElementById('install-progress-bar');
const statusText = document.getElementById('install-status-text');

// --- Ollama Discovery & Status ---

async function checkOllamaStatus() {
    try {
        const res = await fetch('/check-ollama');
        const data = await res.json();

        if (data.service === 'running') {
            if (data.model_ready) {
                updateStatus('READY', 'status-ready');
                btnStartOllama.classList.add('hidden');
                btnPullModel.classList.add('hidden');
            } else {
                updateStatus('MISSING MODEL', 'status-missing');
                btnStartOllama.classList.add('hidden');
                btnPullModel.classList.remove('hidden');
            }
        } else {
            updateStatus('NOT RUNNING', 'status-error');
            btnStartOllama.disabled = !ollamaPathInput.value;
            btnStartOllama.classList.remove('hidden');
            btnPullModel.classList.add('hidden');
        }
    } catch (e) {
        updateStatus('ERROR', 'status-error');
    }
}

function updateStatus(text, className) {
    ollamaStatus.textContent = text;
    ollamaStatus.className = `status-badge ${className}`;
}

document.getElementById('btn-search-ollama').onclick = async () => {
    ollamaPathInput.placeholder = "Searching system... please wait";
    btnStartOllama.disabled = true;

    try {
        const res = await fetch('/search-ollama');
        const data = await res.json();

        if (data.status === 'success') {
            ollamaPathInput.value = data.path;
            ollamaPathInput.placeholder = "Ollama found!";
            btnStartOllama.disabled = false;
            alert("Ollama found at: " + data.path);
        } else {
            ollamaPathInput.placeholder = "Not found. Please install manualy.";
            alert(data.message);
        }
    } catch (e) {
        alert("Search failed.");
    }
    checkOllamaStatus();
};

btnStartOllama.onclick = async () => {
    const path = ollamaPathInput.value;
    const res = await fetch('/start-ollama', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path })
    });
    const data = await res.json();
    alert(data.message);
    setTimeout(checkOllamaStatus, 3000); // Check again after 3s
};

btnPullModel.onclick = () => {
    progressContainer.classList.remove('hidden');
    btnPullModel.disabled = true;

    const eventSource = new EventSource('/install-ollama');

    eventSource.onmessage = (event) => {
        if (event.data === 'COMPLETED') {
            eventSource.close();
            statusText.textContent = "Installation Complete!";
            progressBar.style.width = '100%';
            setTimeout(() => {
                progressContainer.classList.add('hidden');
                checkOllamaStatus();
            }, 2000);
        } else {
            statusText.textContent = event.data;
            // Try to extract percentage for bar
            const match = event.data.match(/(\d+)%/);
            if (match) {
                progressBar.style.width = `${match[1]}%`;
            }
        }
    };

    eventSource.onerror = () => {
        eventSource.close();
        alert("Model pull failed. Checking status...");
        checkOllamaStatus();
    };
};

// Initial check
checkOllamaStatus();
setInterval(checkOllamaStatus, 10000); // Poll every 10s

// --- Workspace Handlers ---

document.getElementById('btn-set-workspace').onclick = async () => {
    const path = document.getElementById('workspace-path').value;
    const res = await fetch('/set-workspace', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path })
    });
    const data = await res.json();
    if (data.status === 'success') {
        currentWorkspace = data.workspace;
        alert("Workspace set to: " + currentWorkspace);
    } else {
        alert("Error: " + data.message);
    }
};

// --- PDF Logic ---

const pdfjsLib = window['pdfjs-dist/build/pdf'];
pdfjsLib.GlobalWorkerOptions.workerSrc = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.4.120/pdf.worker.min.js';

document.getElementById('pdf-upload').onchange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    const fileReader = new FileReader();
    fileReader.onload = async function () {
        const typedarray = new Uint8Array(this.result);
        currentPdf = await pdfjsLib.getDocument(typedarray).promise;
        renderPage(1);
    };
    fileReader.readAsArrayBuffer(file);
};

async function renderPage(num) {
    currentPageNum = num;
    const page = await currentPdf.getPage(num);
    const viewport = page.getViewport({ scale: pdfScale });

    pdfCanvas.height = viewport.height;
    pdfCanvas.width = viewport.width;

    const renderContext = {
        canvasContext: pdfCanvas.getContext('2d'),
        viewport: viewport
    };
    await page.render(renderContext).promise;

    // Build interactive overlay (simplified bounding boxes using PDF text content)
    const textContent = await page.getTextContent();
    pdfOverlay.innerHTML = '';

    textContent.items.forEach(item => {
        const tx = pdfjsLib.Util.transform(viewport.transform, item.transform);
        const div = document.createElement('div');
        div.className = 'pdf-block';
        div.style.left = `${tx[4]}px`;
        div.style.top = `${tx[5] - (item.height * pdfScale)}px`;
        div.style.width = `${item.width * pdfScale}px`;
        div.style.height = `${item.height * pdfScale}px`;

        div.onclick = () => {
            textInput.value += (textInput.value ? '\n' : '') + item.str;
            div.style.backgroundColor = 'rgba(0, 223, 216, 0.4)';
            setTimeout(() => div.style.backgroundColor = '', 500);
        };
        pdfOverlay.appendChild(div);
    });

    document.getElementById('page-info').textContent = `Page ${num} of ${currentPdf.numPages}`;
}

document.getElementById('pdf-prev').onclick = () => {
    if (currentPageNum <= 1) return;
    renderPage(currentPageNum - 1);
};

document.getElementById('pdf-next').onclick = () => {
    if (currentPageNum >= currentPdf.numPages) return;
    renderPage(currentPageNum + 1);
};

// --- Image Logic ---

document.getElementById('img-upload').onchange = async (e) => {
    const files = e.target.files;
    const customName = document.getElementById('img-custom-name').value;

    for (let file of files) {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('custom_name', customName);

        const res = await fetch('/upload-image', {
            method: 'POST',
            body: formData
        });
        const data = await res.json();
        if (data.status === 'success') {
            imageList.push(data.path);
            updateImageListUI();
        }
    }
};

function updateImageListUI() {
    const list = document.getElementById('image-list');
    list.innerHTML = '';
    imageList.forEach((path, index) => {
        const li = document.createElement('li');
        li.innerHTML = `<span>${path}</span> <button onclick="removeImage(${index})">×</button>`;
        list.appendChild(li);
    });
}

window.removeImage = (index) => {
    imageList.splice(index, 1);
    updateImageListUI();
};

// --- Conversion Logic ---

async function doConvert(useAi) {
    const btn = useAi ? document.getElementById('btn-convert-ai') : document.getElementById('btn-convert-normal');
    const originalText = btn.textContent;
    btn.disabled = true;
    btn.textContent = "Processing...";

    const payload = {
        text: textInput.value,
        use_ai: useAi,
        images: imageList
    };

    try {
        const res = await fetch('/convert', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const data = await res.json();
        jsonOutput.textContent = JSON.stringify(data, null, 4);
        renderPreview(data);
    } catch (e) {
        alert("Conversion failed: " + e.message);
    } finally {
        btn.disabled = false;
        btn.textContent = originalText;
    }
}

document.getElementById('btn-convert-normal').onclick = () => doConvert(false);
document.getElementById('btn-convert-ai').onclick = () => doConvert(true);

// --- Preview Logic ---

function renderPreview(jsonData) {
    renderedContent.innerHTML = '';
    if (!jsonData.content) return;

    jsonData.content.forEach(item => {
        const div = document.createElement('div');
        div.className = 'rendered-item';

        // Text/Math content
        const p = document.createElement('p');
        p.textContent = item.text;
        div.appendChild(p);

        // Image content if exists
        if (item.image) {
            const img = document.createElement('img');
            img.src = `/${item.image}`;
            img.className = 'rendered-img';
            div.appendChild(img);
        }

        renderedContent.appendChild(div);
    });

    // Re-run MathJax
    if (window.MathJax) {
        MathJax.typesetPromise();
    }
}

// Mode Toggle
document.getElementById('btn-edit-mode').onclick = () => {
    document.getElementById('editor-view').classList.remove('hidden');
    document.getElementById('preview-view').classList.add('hidden');
    document.getElementById('btn-edit-mode').classList.add('active');
    document.getElementById('btn-preview-mode').classList.remove('active');
};

document.getElementById('btn-preview-mode').onclick = () => {
    document.getElementById('editor-view').classList.add('hidden');
    document.getElementById('preview-view').classList.remove('hidden');
    document.getElementById('btn-edit-mode').classList.remove('active');
    document.getElementById('btn-preview-mode').classList.add('active');
};

// Utility
document.getElementById('btn-copy-json').onclick = () => {
    navigator.clipboard.writeText(jsonOutput.textContent);
    alert("Copied to clipboard!");
};

document.getElementById('btn-download-json').onclick = () => {
    const blob = new Blob([jsonOutput.textContent], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'output.json';
    a.click();
};
