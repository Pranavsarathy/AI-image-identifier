// Auth Check
async function checkAuth() {
    try {
        const res = await fetch('/auth/status');
        const data = await res.json();
        if (!data.authenticated) {
            window.location.href = "login.html";
        }
    } catch (err) {
        window.location.href = "login.html";
    }
}
checkAuth();

const refZone = document.getElementById('ref-zone');
const testZone = document.getElementById('test-zone');
const refInput = document.getElementById('ref-input');
const testInput = document.getElementById('test-input');
const refPreview = document.getElementById('ref-preview');
const testPreview = document.getElementById('test-preview');
const compareBtn = document.getElementById('compare-btn');
const resultSection = document.getElementById('result-section');
const resultImg = document.getElementById('result-img');
const loading = document.getElementById('loading');
const resetBtn = document.getElementById('reset-btn');

let refFile = null;
let testFile = null;

// Setup Drag & Drop
function setupDropZone(zone, input, preview, type) {
    zone.addEventListener('click', () => input.click());

    zone.addEventListener('dragover', (e) => {
        e.preventDefault();
        zone.classList.add('dragover');
    });

    zone.addEventListener('dragleave', () => {
        zone.classList.remove('dragover');
    });

    zone.addEventListener('drop', (e) => {
        e.preventDefault();
        zone.classList.remove('dragover');
        if (e.dataTransfer.files.length) {
            handleFile(e.dataTransfer.files[0], preview, type);
        }
    });

    input.addEventListener('change', () => {
        if (input.files.length) {
            handleFile(input.files[0], preview, type);
        }
    });
}

function handleFile(file, preview, type) {
    if (!file.type.startsWith('image/')) {
        alert('Please upload an image file.');
        return;
    }

    if (type === 'ref') refFile = file;
    else testFile = file;

    const reader = new FileReader();
    reader.onload = (e) => {
        preview.src = e.target.result;
        preview.hidden = false;
        checkReady();
    };
    reader.readAsDataURL(file);
}

function checkReady() {
    if (refFile && testFile) {
        compareBtn.disabled = false;
    } else {
        compareBtn.disabled = true;
    }
}

setupDropZone(refZone, refInput, refPreview, 'ref');
setupDropZone(testZone, testInput, testPreview, 'test');

// Compare Images
compareBtn.addEventListener('click', async () => {
    if (!refFile || !testFile) return;

    compareBtn.disabled = true;
    resultSection.hidden = false;
    resultImg.hidden = true;
    loading.hidden = false;

    const formData = new FormData();
    formData.append('ref_image', refFile);
    formData.append('test_image', testFile);

    try {
        const response = await fetch('/compare', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            throw new Error('Comparison failed on the server.');
        }

        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        
        resultImg.src = url;
        resultImg.onload = () => {
            loading.hidden = true;
            resultImg.hidden = false;
        };

    } catch (error) {
        alert(error.message);
        resultSection.hidden = true;
    } finally {
        compareBtn.disabled = false;
    }
});

// Reset
resetBtn.addEventListener('click', () => {
    refFile = null;
    testFile = null;
    refInput.value = '';
    testInput.value = '';
    refPreview.hidden = true;
    testPreview.hidden = true;
    resultSection.hidden = true;
    compareBtn.disabled = true;
});

// Logout
document.getElementById('logout-btn')?.addEventListener('click', async () => {
    try {
        await fetch('/logout', { method: 'POST' });
        window.location.href = "login.html";
    } catch (e) {
        console.error(e);
    }
});
