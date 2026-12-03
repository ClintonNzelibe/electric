document.querySelectorAll('[data-toggle]').forEach(button => {
  const target = document.getElementById(button.dataset.toggle);
  if (!target) return;
  const desktop = matchMedia('(min-width: 851px)');
  const expanded = () => target.id === 'admin-nav' && desktop.matches
    ? !target.classList.contains('is-open') : target.classList.contains('is-open');
  const sync = () => button.setAttribute('aria-expanded', String(expanded()));
  sync();
  desktop.addEventListener('change', () => {
    target.classList.remove('is-open');
    sync();
  });
  button.addEventListener('click', () => {
    target.classList.toggle('is-open');
    sync();
  });
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape' || !expanded() || !target.classList.contains('is-open')) return;
    target.classList.remove('is-open');
    button.focus();
    sync();
  });
});

document.querySelectorAll('[data-dismiss]').forEach(button => {
  button.addEventListener('click', () => button.closest('.toast').remove());
});

document.querySelectorAll('[data-upload]').forEach(field => {
  const input = field.querySelector('input');
  const image = field.querySelector('img');
  const original = image.getAttribute('src');
  let pending;
  input.addEventListener('change', () => {
    if (pending?.readyState === FileReader.LOADING) pending.abort();
    const file = input.files[0];
    if (!file || file.size > 12 * 1024 * 1024 || !/^image\/(jpeg|png|gif|webp|avif)$/.test(file.type)) {
      if (original) image.src = original;
      else image.removeAttribute('src');
      image.hidden = !original;
      return;
    }
    pending = new FileReader();
    pending.addEventListener('load', () => {
      image.src = pending.result;
      image.hidden = false;
    });
    pending.readAsDataURL(file);
  });
});

if (window.HTMLDialogElement) {
  const dialog = document.createElement('dialog');
  dialog.setAttribute('aria-labelledby', 'interaction-title');
  dialog.innerHTML = '<h2 id="interaction-title"></h2><p></p><img alt="" hidden><form method="dialog" class="actions"><button class="button button-outline" value="cancel" autofocus>Close</button><button class="button button-danger" value="delete">Delete</button></form>';
  document.body.append(dialog);
  const title = dialog.querySelector('h2');
  const text = dialog.querySelector('p');
  const image = dialog.querySelector('img');
  const close = dialog.querySelector('[value=cancel]');
  const confirmButton = dialog.querySelector('[value=delete]');
  let pendingForm;
  let opener;
  window.powerhouseConfirm = true;

  document.addEventListener('submit', event => {
    if (!event.target.matches('[data-confirm]')) return;
    event.preventDefault();
    opener = event.submitter;
    pendingForm = event.target;
    title.textContent = pendingForm.dataset.confirm;
    text.textContent = 'This action permanently removes the record.';
    text.hidden = false;
    image.hidden = true;
    close.textContent = 'Cancel';
    confirmButton.hidden = false;
    dialog.returnValue = 'cancel';
    dialog.showModal();
  });

  document.addEventListener('click', event => {
    const link = event.target.closest('[data-image-dialog]');
    if (!link || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    opener = link;
    title.textContent = link.dataset.caption;
    text.hidden = true;
    image.src = link.href;
    image.alt = link.dataset.caption;
    image.hidden = false;
    close.textContent = 'Close';
    confirmButton.hidden = true;
    dialog.returnValue = 'cancel';
    dialog.showModal();
  });

  dialog.addEventListener('close', () => {
    image.removeAttribute('src');
    if (pendingForm && dialog.returnValue === 'delete') HTMLFormElement.prototype.submit.call(pendingForm);
    pendingForm = null;
    opener?.focus();
  });
}
