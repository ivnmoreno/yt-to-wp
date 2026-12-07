(() => {
  'use strict';
  const root = document.currentScript.closest('.ytwp-lesson');
  if (!root || root.dataset.ready) return;
  root.dataset.ready = 'true';
  const speak = text => { if ('speechSynthesis' in window) { const u = new SpeechSynthesisUtterance(text); u.lang = 'en-US'; window.speechSynthesis.speak(u); } };
  const normalize = value => value.trim().replace(/\s+/g, ' ').toLowerCase();
  const cards = Array.from(root.querySelectorAll('tbody tr')).map(row => ({term: row.cells[0].querySelector('button').dataset.speak, back: Array.from(row.cells).slice(1).map(cell => cell.textContent.trim()).join(' · ')}));
  let index = 0;
  const back = root.querySelector('.card-back');
  const renderCard = () => { if (!cards.length) return; root.querySelector('.card-term').textContent = cards[index].term; back.textContent = cards[index].back; back.hidden = true; root.querySelector('.card-count').textContent = `${index + 1} of ${cards.length}`; };
  renderCard();
  root.addEventListener('click', event => {
    const button = event.target.closest('button'); if (!button || !root.contains(button)) return;
    if (button.dataset.speak !== undefined) speak(button.dataset.speak);
    if (button.classList.contains('live-vocab')) { const tooltip = button.nextElementSibling; tooltip.hidden = !tooltip.hidden; button.setAttribute('aria-expanded', String(!tooltip.hidden)); }
    if (button.dataset.card && cards.length) {
      switch (button.dataset.card) {
        case 'previous': index = (index + cards.length - 1) % cards.length; renderCard(); break;
        case 'next': index = (index + 1) % cards.length; renderCard(); break;
        case 'flip': back.hidden = !back.hidden; break;
        case 'speak': speak(cards[index].term); break;
        case 'shuffle': for (let i = cards.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [cards[i], cards[j]] = [cards[j], cards[i]]; } index = 0; renderCard(); break;
      }
    }
    const action = button.dataset.action; if (!action) return;
    const exercise = button.closest('.exercise'); if (!exercise) return;
    const gaps = exercise.dataset.kind === 'gap';
    const items = Array.from(exercise.querySelectorAll(gaps ? 'input[data-answer]' : 'fieldset[data-answer]'));
    let score = 0;
    for (const item of items) {
      item.classList.remove('correct', 'incorrect');
      const answer = item.dataset.answer;
      const evidence = item.querySelector('.evidence'); if (evidence) evidence.hidden = action !== 'show';
      if (action === 'reset' || action === 'show') {
        if (gaps) item.value = action === 'show' ? answer : '';
        else item.querySelectorAll('input[type=radio]').forEach(r => { r.checked = action === 'show' && r.value === answer; });
      } else if (action === 'check') {
        const actual = gaps ? item.value : (item.querySelector('input:checked')?.value || '');
        const correct = normalize(actual) === normalize(answer); score += Number(correct); item.classList.add(correct ? 'correct' : 'incorrect');
      }
    }
    exercise.querySelector('.feedback').textContent = action === 'check' ? `${score} of ${items.length} correct.` : action === 'show' ? 'Answers shown.' : '';
  });
})();
