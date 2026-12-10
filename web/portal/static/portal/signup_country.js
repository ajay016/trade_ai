(() => {
  const select = document.getElementById('auth-country');
  const $ = window.jQuery;
  if (!select || !$?.fn.select2) return;
  function countryOption(option) {
    if (!option.id) return option.text;
    const row = document.createElement('span');
    row.className = 'country-option';
    const img = document.createElement('img');
    img.src = select.dataset.flagRoot + option.id.toLowerCase() + '.svg';
    img.alt = '';
    img.loading = 'lazy';
    row.append(img, document.createTextNode(option.text));
    return $(row);
  }
  const parent = $(select.parentElement);
  $(select).select2({
    theme: 'tradehum', width: '100%', placeholder: 'Choose your country',
    dropdownParent: parent, templateResult: countryOption, templateSelection: countryOption
  }).on('select2:open', () => {
    const search = parent.find('.select2-search__field')[0];
    search.setAttribute('aria-label', 'Search countries');
    search.focus();
  });
  parent.find('.select2-selection').attr({
    'aria-labelledby': 'label-country select2-auth-country-container', 'aria-required': 'true'
  });
})();
