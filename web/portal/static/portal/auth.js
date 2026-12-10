// Progressive enhancement only: normal form submission works without JavaScript.
document.querySelectorAll('[data-password-target]').forEach(button => {
  button.addEventListener('click', () => {
    const input = document.getElementById(button.dataset.passwordTarget);
    if (!input) return;
    const reveal = input.type === 'password';
    input.type = reveal ? 'text' : 'password';
    button.textContent = reveal ? 'Hide' : 'Show';
    const label = input.name === 'confirm_password' ? 'password confirmation' : 'password';
    button.setAttribute('aria-label', (reveal ? 'Hide ' : 'Show ') + label);
    button.setAttribute('aria-pressed', String(reveal));
  });
});
