const screens = [...document.querySelectorAll('.screen')];
const main = document.getElementById('main-content');
const toast = document.getElementById('toast');
let toastTimer;

function showScreen(name) {
  screens.forEach(screen => screen.classList.toggle('active', screen.id === `${name}-screen`));
  main.focus({preventScroll:true});
  window.scrollTo({top:0, behavior:'smooth'});
}
document.querySelectorAll('[data-screen]').forEach(button => {
  button.addEventListener('click', () => showScreen(button.dataset.screen));
});
document.querySelectorAll('[data-home]').forEach(button => {
  button.addEventListener('click', () => showScreen('home'));
});
function notify(message) {
  toast.textContent = message;
  toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove('show'), 3000);
}
document.querySelectorAll('.time-option').forEach(button => {
  button.addEventListener('click', () => {
    document.querySelectorAll('.time-option').forEach(item => item.classList.remove('selected'));
    button.classList.add('selected');
  });
});
document.getElementById('booking-demo').addEventListener('click', () => {
  notify('Демонстрационный режим: оформление записи будет добавлено на этапе 4.');
});
document.getElementById('cancel-demo').addEventListener('click', () => {
  const value = document.getElementById('cancel-code').value.trim();
  notify(value ? 'Поиск записи будет реализован на этапе 5.' : 'Введите номер записи для демонстрации.');
});
function updateClock() {
  const now = new Date();
  document.getElementById('clock-time').textContent = now.toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'});
  document.getElementById('clock-date').textContent = now.toLocaleDateString('ru-RU',{day:'numeric',month:'long',year:'numeric'});
}
updateClock();
setInterval(updateClock, 30000);
