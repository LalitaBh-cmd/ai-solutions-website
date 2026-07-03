const navToggle = document.querySelector('[data-nav-toggle]');
const nav = document.querySelector('[data-nav]');
if (navToggle && nav) {
  navToggle.addEventListener('click', () => {
    const open = nav.classList.toggle('open');
    navToggle.setAttribute('aria-expanded', String(open));
  });
  nav.querySelectorAll('a').forEach((link) => link.addEventListener('click', () => nav.classList.remove('open')));
}

const adminMenu = document.querySelector('[data-admin-menu]');
const adminSidebar = document.querySelector('.admin-sidebar');
if (adminMenu && adminSidebar) {
  adminMenu.addEventListener('click', () => adminSidebar.classList.toggle('open'));
}

const chatOpen = document.querySelector('[data-chat-open]');
const chatClose = document.querySelector('[data-chat-close]');
const chatPanel = document.querySelector('[data-chat-panel]');
const chatBody = document.querySelector('[data-chat-body]');
const chatForm = document.querySelector('[data-chat-form]');
const chatTyping = document.querySelector('[data-chat-typing]');
const chatPromptButtons = document.querySelectorAll('[data-chat-prompt]');
const chatHistory = [];

if (chatOpen && chatPanel) {
  chatOpen.addEventListener('click', () => {
    chatPanel.classList.add('open');
    chatOpen.style.display = 'none';
    const input = chatPanel.querySelector('input');
    if (input) setTimeout(() => input.focus(), 150);
  });
}
if (chatClose && chatPanel) {
  chatClose.addEventListener('click', () => {
    chatPanel.classList.remove('open');
    if (chatOpen) chatOpen.style.display = '';
  });
}

function escapeHtml(text) {
  return text.replace(/[&<>"']/g, (char) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#039;'
  }[char]));
}

function addChatMessage(text, type) {
  if (!chatBody) return;
  const p = document.createElement('p');
  p.className = type;
  const safeText = escapeHtml(text);
  p.innerHTML = type === 'bot' ? safeText.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>') : safeText;
  chatBody.appendChild(p);
  chatBody.scrollTop = chatBody.scrollHeight;
}

if (chatForm) {
  const sendChatMessage = async (message) => {
    if (!message) return;

    const input = chatForm.querySelector('input[name="message"]');
    addChatMessage(message, 'user');
    chatHistory.push({ role: 'user', content: message });
    if (input) {
      input.value = '';
      input.disabled = true;
    }
    if (chatTyping) chatTyping.hidden = false;

    try {
      const response = await fetch('/api/assistant', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message, history: chatHistory.slice(-8) })
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      if (chatTyping) chatTyping.hidden = true;
      const reply = data.reply || 'Sorry, I could not answer that just now.';
      addChatMessage(reply, 'bot');
      chatHistory.push({ role: 'assistant', content: reply });
      if (chatHistory.length > 10) chatHistory.splice(0, chatHistory.length - 10);
    } catch (error) {
      if (chatTyping) chatTyping.hidden = true;
      addChatMessage('The assistant is temporarily unavailable. Please try again or contact support@ai-solutions.co.uk.', 'bot');
    } finally {
      if (input) {
        input.disabled = false;
        input.focus();
      }
    }
  };

  chatForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const input = chatForm.querySelector('input[name="message"]');
    await sendChatMessage(input.value.trim());
  });

  chatPromptButtons.forEach((button) => {
    button.addEventListener('click', () => {
      if (chatPanel) chatPanel.classList.add('open');
      if (chatOpen) chatOpen.style.display = 'none';
      sendChatMessage(button.dataset.chatPrompt || button.textContent.trim());
    });
  });
}

const viewModal = document.querySelector('[data-view-modal]');
if (viewModal) {
  const closeBtn = viewModal.querySelector('[data-view-close]');
  document.querySelectorAll('[data-view-trigger]').forEach((btn) => {
    btn.addEventListener('click', () => {
      ['name', 'email', 'phone', 'company', 'country', 'job', 'date', 'status', 'details'].forEach((field) => {
        const target = viewModal.querySelector(`[data-field="${field}"]`);
        if (target) target.textContent = btn.dataset[field] || '-';
      });
      viewModal.classList.add('open');
    });
  });
  const close = () => viewModal.classList.remove('open');
  if (closeBtn) closeBtn.addEventListener('click', close);
  viewModal.addEventListener('click', (event) => {
    if (event.target === viewModal) close();
  });
}

const revealTargets = document.querySelectorAll(
  '.section-head, .card, .timeline article, .portfolio-item, .quote-card, .stats-grid article'
);
if ('IntersectionObserver' in window && revealTargets.length) {
  revealTargets.forEach((el) => el.classList.add('reveal'));
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add('in-view');
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.12 });
  revealTargets.forEach((el) => observer.observe(el));
} else {
  revealTargets.forEach((el) => el.classList.add('in-view'));
}
