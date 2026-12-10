const codeField = document.getElementById('auth-otp');
const codeSlots = codeField.parentElement.querySelectorAll('.otp-slots > span');

function showCodeCursor() {
  const index = Math.min(codeField.selectionStart, codeSlots.length - 1);
  codeSlots.forEach((slot, position) => slot.toggleAttribute('data-current', position === index));
}

codeField.parentElement.dataset.enhanced = '';
showCodeCursor();
for (const eventName of ['input', 'focus', 'click', 'keyup', 'select']) {
  codeField.addEventListener(eventName, showCodeCursor);
}
codeField.addEventListener('paste', event => {
  const pasted = event.clipboardData?.getData('text').replace(/[\s-]/g, '');
  if (!pasted || !/^[0-9]{6}$/.test(pasted)) return;
  event.preventDefault();
  codeField.value = pasted;
  codeField.setSelectionRange(6, 6);
  codeField.dispatchEvent(new Event('input', { bubbles: true }));
});
