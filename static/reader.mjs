import {getDocument, GlobalWorkerOptions} from './vendor/legacy/build/pdf.mjs';

const root = document.querySelector('#reader');
const asset = root.dataset.assets;
GlobalWorkerOptions.workerSrc = asset + 'legacy/build/pdf.worker.mjs';
const canvas = document.querySelector('#page-canvas');
const wrap = document.querySelector('#canvas-wrap');
const pageInput = document.querySelector('#page');
const status = document.querySelector('#reader-status');
const progress = document.querySelector('#page-progress');
const transcript = document.querySelector('#page-text');
const marker = document.querySelector('#marker');
const notePanel = document.querySelector('#nota');
const noteText = document.querySelector('#note-text');
const noteStatus = document.querySelector('#note-status');
const saveNote = document.querySelector('#save-note');
const deleteNote = document.querySelector('#delete-note');
const token = document.querySelector('#pdf-search [name=csrfmiddlewaretoken]').value;
const previous = document.querySelector('#previous');
const next = document.querySelector('#next');
let doc, activeRender, loadingTask;
let page = Number(root.dataset.page);
let zoom = ["1", "1.25", "1.5"].includes(root.dataset.zoom) ? Number(root.dataset.zoom) : null;
let revision = 0;
let feedback = '';
let lastFit = 1;
let persistence = Promise.resolve();
let pageLoad = null;
let savedNote = '';
let savingNote = false;

async function persist(action, number, text = '') {
    if (!root.dataset.update) return;
    const response = await fetch(root.dataset.update, {
        method: 'POST', credentials: 'same-origin',
        body: new URLSearchParams({csrfmiddlewaretoken: token, action, page: number, text}),
    });
    if (!response.ok || response.redirected) throw new Error('Não foi possível guardar a leitura.');
    const result = await response.json();
    if (marker && page === number && 'marked' in result) {
        marker.setAttribute('aria-pressed', String(result.marked));
        const label = result.marked ? 'Remover marcador' : 'Guardar marcador';
        marker.querySelector('span').textContent = label;
        marker.setAttribute('aria-label', label);
        marker.title = label;
    }
    return result;
}
function queue(action, number, text) {
    persistence = persistence.catch(() => {}).then(() => persist(action, number, text));
    return persistence;
}

function setNote(text, message) {
    savedNote = text;
    noteText.value = text;
    document.querySelector('#note-indicator').textContent = text ? ' · Guardada' : '';
    deleteNote.hidden = !text;
    noteStatus.textContent = message;
}

async function loadPageState(number) {
    const request = queue('progress', number);
    pageLoad = request;
    try {
        const result = await request;
        if (pageLoad !== request || expired || !notePanel) return;
        setNote(result.note, 'Até ' + noteText.maxLength + ' caracteres.');
        noteText.disabled = saveNote.disabled = false;
    } catch (error) {
        if (pageLoad !== request || expired) return;
        pageLoad = null;
        status.textContent = error.message;
        if (notePanel) noteStatus.textContent = 'Não foi possível carregar a nota. Recarregue a página.';
    }
}

async function changeNote(remove) {
    if (savingNote || noteText.disabled) return;
    if (remove && !window.confirm('Apagar a nota desta página?')) return;
    if (!remove && !noteText.value.trim()) {
        noteStatus.textContent = 'Escreva uma nota antes de guardar.';
        return;
    }
    savingNote = noteText.disabled = saveNote.disabled = deleteNote.disabled = true;
    noteStatus.textContent = remove ? 'A apagar…' : 'A guardar…';
    try {
        const result = await queue(remove ? 'delete_note' : 'save_note', page, remove ? '' : noteText.value);
        setNote(result.note, remove ? 'Nota apagada.' : 'Nota guardada.');
    } catch {
        noteStatus.textContent = 'Não foi possível actualizar a nota. Verifique a ligação e tente novamente.';
    } finally {
        savingNote = noteText.disabled = saveNote.disabled = deleteNote.disabled = false;
    }
}

if (notePanel) {
    if (location.hash === '#nota' || getComputedStyle(notePanel.parentElement).display === 'grid') notePanel.open = true;
    document.querySelector('#note-form').addEventListener('submit', event => {
        event.preventDefault();
        changeNote(false);
    });
    deleteNote.addEventListener('click', () => changeNote(true));
    noteText.addEventListener('input', () => {
        noteStatus.textContent = noteText.value.length + ' / ' + noteText.maxLength + ' caracteres';
    });
    window.addEventListener('beforeunload', event => {
        if (!expired && (savingNote || noteText.value !== savedNote)) {
            event.preventDefault();
            event.returnValue = true;
        }
    });
}

async function show(number) {
    if (!doc) return;
    const target = Math.max(1, Math.min(doc.numPages, Math.trunc(number) || 1));
    if (notePanel && target !== page) {
        if (savingNote || (noteText.value !== savedNote && !window.confirm('Mudar de página sem guardar as alterações à nota?'))) {
            pageInput.value = page;
            status.textContent = 'Página ' + page + ' de ' + doc.numPages;
            return;
        }
        pageLoad = null;
        document.querySelector('#note-page').textContent = target;
        setNote('', 'A carregar a nota…');
        noteText.disabled = saveNote.disabled = true;
    }
    page = target;
    pageInput.value = page;
    previous.disabled = page === 1;
    next.disabled = page === doc.numPages;
    if (marker) marker.disabled = true;
    const serial = ++revision;
    wrap.setAttribute("aria-busy", "true");
    if (activeRender) {
        activeRender.cancel();
        await activeRender.promise.catch(() => {});
    }
    try {
        const item = await doc.getPage(page);
        if (serial !== revision) return;
        const initial = item.getViewport({scale: 1});
        const padding = parseFloat(getComputedStyle(wrap).paddingInlineStart);
        const fit = Math.min(2, (wrap.clientWidth - 2 * padding) / initial.width);
        lastFit = fit;
        const logical = item.getViewport({scale: zoom ?? fit});
        const ratio = Math.max(0.2, Math.min(devicePixelRatio || 1, 2, Math.sqrt(12_000_000 / (logical.width * logical.height))));
        canvas.width = Math.max(1, Math.floor(logical.width * ratio));
        canvas.height = Math.max(1, Math.floor(logical.height * ratio));
        canvas.style.width = logical.width + 'px';
        canvas.style.height = logical.height + 'px';
        activeRender = item.render({canvas, viewport: logical, transform: [ratio, 0, 0, ratio, 0, 0]});
        await activeRender.promise;
        if (serial !== revision) return;
        canvas.setAttribute('aria-label', 'Página ' + page + ' de ' + doc.numPages);
        status.textContent = feedback || 'Página ' + page + ' de ' + doc.numPages;
        progress.max = doc.numPages;
        progress.value = page;
        if (marker) marker.disabled = false;
        if (root.dataset.update && !pageLoad) loadPageState(page);
        const content = await item.getTextContent();
        if (serial === revision) transcript.textContent = content.items.map(entry => entry.str || '').join(' ') || 'Esta página não tem texto seleccionável.';
    } catch (error) {
        if (serial === revision && error.name !== 'RenderingCancelledException') {
            status.textContent = 'Não foi possível mostrar a página. Verifique a ligação e a sessão.';
        }
    } finally {
        if (serial === revision) wrap.setAttribute("aria-busy", "false");
    }
}

function navigate(number) {
    feedback = '';
    show(number);
}
previous.addEventListener('click', () => navigate(page - 1));
next.addEventListener('click', () => navigate(page + 1));
pageInput.addEventListener('change', () => navigate(Number(pageInput.value)));
document.querySelector('#fit').addEventListener('click', () => { zoom = null; show(page); });
document.querySelector('#zoom-in').addEventListener('click', () => { zoom = Math.min(4, (zoom ?? lastFit) * 1.25); show(page); });
document.querySelector('#zoom-out').addEventListener('click', () => { zoom = Math.max(.25, (zoom ?? lastFit) / 1.25); show(page); });
if (marker) marker.addEventListener('click', () => {
    queue(marker.getAttribute('aria-pressed') === 'true' ? 'unmark' : 'mark', page)
        .catch(error => { status.textContent = error.message; });
});
let resize;
window.addEventListener('resize', () => {
    clearTimeout(resize);
    if (zoom === null) resize = setTimeout(() => show(page), 150);
});

function normalise(value) {
    return value.normalize('NFD').replace(/\p{M}/gu, '').toLocaleLowerCase('pt');
}
let searchNumber = 0;
document.querySelector('#pdf-search').addEventListener('submit', async event => {
    event.preventDefault();
    if (!doc) return;
    const query = normalise(document.querySelector('#pdf-query').value.trim());
    if (!query) return;
    const search = ++searchNumber;
    const first = page;
    status.textContent = 'A procurar texto…';
    try {
        for (let offset = 1; offset <= doc.numPages; offset++) {
            if (search !== searchNumber) return;
            const candidate = ((first + offset - 1) % doc.numPages) + 1;
            const content = await (await doc.getPage(candidate)).getTextContent();
            if (search !== searchNumber) return;
            if (normalise(content.items.map(item => item.str || '').join(' ')).includes(query)) {
                feedback = 'Texto encontrado na página ' + candidate + '.';
                show(candidate);
                return;
            }
        }
        status.textContent = 'Sem resultados no texto seleccionável do PDF.';
    } catch {
        status.textContent = 'Não foi possível concluir a pesquisa.';
    }
});

const loanEndsAt = root.dataset.loanExpires
    ? Date.now() + (Number(root.dataset.loanExpires) - Number(root.dataset.serverTime)) * 1000
    : null;
let loanTimer;
let expired = false;
function checkLoanExpiry() {
    if (loanEndsAt === null || expired) return;
    clearTimeout(loanTimer);
    const remaining = loanEndsAt - Date.now();
    if (remaining > 0) {
        loanTimer = setTimeout(checkLoanExpiry, Math.min(remaining, 60_000));
        return;
    }
    expired = true;
    revision++;
    searchNumber++;
    activeRender?.cancel();
    loadingTask?.destroy().catch(() => {});
    doc = undefined;
    wrap.hidden = true;
    canvas.width = 0;
    transcript.textContent = '';
    status.textContent = 'O prazo do empréstimo terminou.';
    window.location.replace(root.dataset.loanUrl);
}

if (loanEndsAt !== null) {
    document.addEventListener('visibilitychange', checkLoanExpiry);
    window.addEventListener('pageshow', checkLoanExpiry);
    checkLoanExpiry();
}

try {
    if (!expired) {
        loadingTask = getDocument({
            url: root.dataset.pdf, cMapUrl: asset + 'cmaps/', cMapPacked: true,
            standardFontDataUrl: asset + 'standard_fonts/', wasmUrl: asset + 'wasm/',
            disableAutoFetch: true, disableStream: true, isEvalSupported: false, useWasm: false,
        });
        doc = await loadingTask.promise;
        pageInput.max = doc.numPages;
        document.querySelector('#page-total').textContent = '/ ' + doc.numPages;
        show(page);
    }
} catch {
    if (!expired) {
        status.textContent = root.hasAttribute('data-archive-reader')
            ? 'O PDF não abriu nesta página. Use a ligação para o Internet Archive.'
            : 'O documento não abriu. Verifique a ligação ou volte a iniciar sessão.';
    }
}
