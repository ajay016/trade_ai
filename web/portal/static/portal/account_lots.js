const rules = document.querySelector('[data-lot-rules]');
const body = rules.querySelector('tbody');
const rowTemplate = body.rows[0].cloneNode(true);
function renumber() {
  Array.from(body.rows).forEach((row, index) => { row.cells[0].textContent = index + 1; });
}
rules.addEventListener('click', event => {
  if (event.target.matches('[data-remove]') && confirm('Remove this row? A recommended floor will fall back to its default.')) {
    event.target.closest('tr').remove();
    renumber();
  }
  if (event.target.matches('[data-add]')) {
    const row = rowTemplate.cloneNode(true);
    row.querySelectorAll('input').forEach(input => { input.value = ''; });
    row.cells[3].textContent = 'Custom';
    body.append(row);
    renumber();
    row.querySelector('input').focus();
  }
});
rules.addEventListener('submit', event => {
  if (event.submitter?.value === 'reset' && !confirm('Restore the recommended lot rules and switch off channel lot increases for this account?')) event.preventDefault();
});
