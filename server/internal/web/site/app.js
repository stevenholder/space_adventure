// Shared plumbing for the account site. Every mutating call carries
// X-Requested-With — the server refuses without it (CSRF).
function api (path, body) {
  return fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'sa-web' },
    body: JSON.stringify(body || {}),
  }).then(async (r) => {
    if (!r.ok) throw new Error((await r.text()).trim() || r.statusText)
    return r.json()
  })
}

function val (id) { return document.getElementById(id).value }

// wire runs fn when the form is submitted (button or Enter), once at a time,
// and shows its error, or what fn passes to say(), in the form's .msg line.
function wire (formId, fn) {
  const form = document.getElementById(formId)
  const msg = form.querySelector('.msg'), button = form.querySelector('button')
  const say = (text, ok) => { msg.textContent = text; msg.classList.toggle('ok', ok) }
  form.addEventListener('submit', (e) => {
    e.preventDefault()
    say('', false)
    button.disabled = true
    fn((text) => say(text, true)).catch((err) => say(err.message, false)).finally(() => { button.disabled = false })
  })
}
