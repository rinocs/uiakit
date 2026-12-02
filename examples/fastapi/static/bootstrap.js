import { connectChat } from '/assets/widget/index.js';

const status = document.querySelector('#status');
const chat = document.querySelector('#chat');
const retry = document.querySelector('#retry');

async function connect() {
  retry.hidden = true;
  chat.hidden = true;
  status.textContent = 'Connessione al tutor…';
  try {
    await connectChat(chat, { sessionUrl: '/widget/session', signal: AbortSignal.timeout(30_000) });
    chat.hidden = false;
    status.textContent = 'Tutor connesso. Scrivi il tuo primo messaggio.';
  } catch {
    status.textContent = 'Connessione non riuscita. Verifica che il kit sia avviato, poi riprova.';
    retry.hidden = false;
  }
}

retry.addEventListener('click', connect);
await connect();
