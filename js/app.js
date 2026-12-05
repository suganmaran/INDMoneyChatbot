const messagesEl = document.getElementById('messages');
const form = document.getElementById('chat-form');
const input = document.getElementById('question');
const sendBtn = document.getElementById('send');
const statusEl = document.getElementById('status');

function addMessage(role, html) {
  const wrap = document.createElement('div');
  wrap.className = `msg ${role}`;
  const bubble = document.createElement('div');
  bubble.className = 'bubble';
  bubble.innerHTML = html;
  wrap.appendChild(bubble);
  messagesEl.appendChild(wrap);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function escapeHtml(str) {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

function renderAnswer(data) {
  const type = data.type || 'answer';
  const answer = escapeHtml(data.answer || 'No response.');
  let meta = '';
  if (data.source_url) {
    const label = escapeHtml(data.source_label || 'Source');
    const url = escapeHtml(data.source_url);
    meta += `<div class="meta"><strong>Source:</strong> <a href="${url}" target="_blank" rel="noopener noreferrer">${label}</a></div>`;
  }
  if (data.last_updated) {
    meta += `<div class="meta">Last updated from sources: ${escapeHtml(data.last_updated)}</div>`;
  }
  if (data.evidence && type === 'answer') {
    meta += `<div class="meta"><strong>Evidence:</strong> “${escapeHtml(data.evidence)}”</div>`;
  }
  const badgeClass = type === 'refusal' ? 'refusal' : (type === 'block' ? 'block' : '');
  const badge = type !== 'answer' ? `<div class="badge ${badgeClass}">${escapeHtml(type.replace('_',' '))}</div>` : '';
  return `${answer}${meta}${badge}`;
}

async function ask(question) {
  const q = question.trim();
  if (!q) return;
  addMessage('user', escapeHtml(q));
  input.value = '';
  sendBtn.disabled = true;
  statusEl.textContent = 'Checking official documents...';

  try {
    const res = await fetch('/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: q })
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Request failed');
    }
    const data = await res.json();
    addMessage('bot', renderAnswer(data));
  } catch (err) {
    addMessage('bot', `Something went wrong. Please try again.<div class="meta">${escapeHtml(err.message || 'Error')}</div>`);
  } finally {
    sendBtn.disabled = false;
    statusEl.textContent = 'Ready';
    input.focus();
  }
}

form.addEventListener('submit', (e) => {
  e.preventDefault();
  ask(input.value);
});

document.querySelectorAll('.example').forEach(btn => {
  btn.addEventListener('click', () => {
    input.value = btn.dataset.q || '';
    ask(input.value);
  });
});
