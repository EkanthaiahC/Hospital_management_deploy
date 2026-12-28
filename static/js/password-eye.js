document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('input[type="password"]').forEach(input => {
    const wrap = document.createElement('div');
    wrap.style.cssText = 'position:relative; width:100%;';
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input);
    input.style.paddingRight = '40px';

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.textContent = '👁';
    btn.setAttribute('aria-label', 'Show password');
    btn.style.cssText = 'position:absolute; right:8px; top:50%; transform:translateY(-50%); background:none; border:0; cursor:pointer;';
    wrap.appendChild(btn);

    btn.addEventListener('click', () => {
      const show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      btn.textContent = show ? '👁' : '🙈';
      btn.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
    });
  });
});