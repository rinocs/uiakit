import { UniversalAIKit } from '@universal-ai-kit/sdk';
import { connectChat } from '/assets/widget/index.js';

const status = document.querySelector('#status');
const chat = document.querySelector('#chat');
const retry = document.querySelector('#retry');
const form = document.querySelector('#exercise-form');
const fields = document.querySelector('#exercise-fields');
const picker = document.querySelector('#exercise');
const prompt = document.querySelector('#exercise-prompt');
const answer = document.querySelector('#answer');
const result = document.querySelector('#exercise-result');
const exercises = new Map();

function showExercise() {
  prompt.textContent = exercises.get(picker.value).prompt;
  answer.value = '';
  result.textContent = '';
}

async function loadExercises() {
  try {
    const response = await fetch('/api/exercises');
    if (!response.ok) throw new Error('Exercises unavailable');
    for (const exercise of await response.json()) {
      exercises.set(exercise.id, exercise);
      picker.add(new Option(exercise.title, exercise.id));
    }
    showExercise();
    fields.disabled = false;
  } catch {
    prompt.textContent = 'Esercizi non disponibili. Ricarica la pagina per riprovare.';
  }
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const value = answer.value;
  fields.disabled = true;
  result.textContent = 'Verifica in corso…';
  try {
    const response = await fetch(`/api/exercises/${encodeURIComponent(picker.value)}/check`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ answer: value }),
    });
    if (response.status === 422) {
      result.textContent = 'Scrivi un intero o una frazione come 2/3.';
    } else {
      if (!response.ok) throw new Error('Answer check failed');
      const { correct } = await response.json();
      result.textContent = correct ? 'Esatto!' : 'Riprova. Se ti serve, chiedi un indizio al tutor.';
    }
  } catch {
    result.textContent = 'Verifica non riuscita. Riprova.';
  } finally {
    fields.disabled = false;
    if (document.activeElement === document.body) answer.focus();
  }
});

async function connect() {
  retry.hidden = true;
  chat.hidden = true;
  status.textContent = 'Connessione al tutor…';
  try {
    const { baseUrl, token, conversationId } = await connectChat(chat, {
      sessionUrl: '/widget/session',
      signal: AbortSignal.timeout(30_000),
    });
    const client = new UniversalAIKit({ baseUrl, apiKey: token });
    chat.setConfig({
      backend: {
        sendMessage(message, signal) {
          const exercise = exercises.get(picker.value);
          const content = exercise
            ? `Esercizio selezionato: ${exercise.prompt}\n\nDomanda dello studente: ${message}`
            : message;
          return client.conversations.sendMessage(conversationId, { content }, {
            idempotencyKey: crypto.getRandomValues(new Uint32Array(4)).join('-'),
            signal,
          });
        },
      },
    });
    chat.hidden = false;
    status.textContent = 'Tutor connesso.';
  } catch {
    status.textContent = 'Connessione non riuscita. Verifica che il kit sia avviato, poi riprova.';
    retry.hidden = false;
  }
}

picker.addEventListener('change', showExercise);
answer.addEventListener('input', () => { result.textContent = ''; });
retry.addEventListener('click', connect);
await Promise.all([loadExercises(), connect()]);
