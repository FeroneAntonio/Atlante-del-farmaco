(() => {
  const button = document.querySelector('#project-query');
  const result = document.querySelector('#project-answer');
  button.addEventListener('click', async () => {
    button.disabled = true;
    result.textContent = 'Oracle sta eseguendo la query…';
    try {
      const response = await fetch('/api/progetto/dato');
      if (!response.ok) throw new Error('Oracle è momentaneamente indisponibile.');
      const data = await response.json();
      result.textContent = `${data.centri} centri distinti con autorizzazione efficace nei dati della traccia.`;
      document.querySelector('#project-source').textContent = `${data.sql}\n\n${JSON.stringify(data.parametri, null, 2)}`;
      document.querySelector('#project-sql').hidden = false;
    } catch (error) {
      result.textContent = error.message;
    } finally { button.disabled = false; }
  });
})();
