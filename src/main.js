import './style.css';
import { UI } from './ui/UI.js';

const ui = new UI();
let game = null;
let disposed = false;

// Progress budget: engine code 0-15%, models 15-85%, world build 88%. 100% only once the game exists.
async function boot() {
  ui.setLoading(0.03, 'Loading engine');
  let Game, loadModels;
  try {
    // Dynamic so this tiny entry (and the loading screen) runs before three.js downloads.
    [{ Game }, { loadModels }] = await Promise.all([import('./core/Game.js'), import('./world/models.js')]);
  } catch (error) {
    console.error('Failed to load THE CAMPER:', error);
    ui.showError('The game files failed to load. Check your connection, then reload the page.');
    return;
  }
  if (disposed) return;

  ui.setLoading(0.15, 'Loading models');
  // Failed or stalled models resolve as missing; the world then uses procedural stand-ins.
  const models = await loadModels(undefined, (fraction) => ui.setLoading(0.15 + fraction * 0.7, 'Loading models'));
  if (disposed) return;

  ui.setLoading(0.88, 'Building the forest');
  await new Promise((resolve) => setTimeout(resolve, 50)); // let the status paint before the synchronous build
  if (disposed) return;

  try {
    game = new Game(document.getElementById('app'), ui, models);
  } catch (error) {
    console.error('Failed to start THE CAMPER:', error);
    ui.showError('Your browser could not start WebGL. Enable hardware acceleration or update your graphics drivers, then reload.');
    return;
  }
  await game.warmUp();
  if (disposed) return;
  ui.finishLoading();
  ui.show('title');
}

boot();

// Hot reload in dev: tear down the old game fully (WebGL context, listeners) before the new one starts.
if (import.meta.hot) {
  import.meta.hot.accept();
  import.meta.hot.dispose(() => {
    disposed = true;
    game?.dispose();
    ui.dispose();
  });
}
