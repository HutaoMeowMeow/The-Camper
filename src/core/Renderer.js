import * as THREE from 'three';

// Capped so high-DPI laptops with weak GPUs don't render 4x the pixels.
const MAX_PIXEL_RATIO = 1.5;
const EXPOSURE = 1.1;

/** Owns the WebGL renderer, the main camera and resize handling. */
export class Renderer {
  constructor(container) {
    // Throws if WebGL is unavailable; the caller reports it to the player.
    this.webgl = new THREE.WebGLRenderer({
      antialias: window.devicePixelRatio < 1.5,
      powerPreference: 'high-performance',
    });
    this.webgl.outputColorSpace = THREE.SRGBColorSpace;
    this.webgl.toneMapping = THREE.ACESFilmicToneMapping;
    this.webgl.toneMappingExposure = EXPOSURE;
    container.prepend(this.webgl.domElement);

    // Far plane matches the fog: by 80 m the forest has fully faded into it.
    this.camera = new THREE.PerspectiveCamera(70, 1, 0.05, 80);

    this.maxPixelRatio = MAX_PIXEL_RATIO;
    this.needsResize = true;
    this.abort = new AbortController();
    // Resize events fire in bursts; apply at most once per frame.
    window.addEventListener('resize', () => { this.needsResize = true; }, { signal: this.abort.signal });
  }

  /** Player settings: quality is the pixel-ratio cap (lower renders fewer pixels), brightness scales exposure. */
  configure({ quality, brightness }) {
    this.maxPixelRatio = quality;
    this.webgl.toneMappingExposure = EXPOSURE * brightness;
    this.needsResize = true;
  }

  get canvas() {
    return this.webgl.domElement;
  }

  resize() {
    this.needsResize = false;
    const width = window.innerWidth;
    const height = window.innerHeight;
    this.webgl.setPixelRatio(Math.min(window.devicePixelRatio, this.maxPixelRatio));
    this.webgl.setSize(width, height);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
  }

  render(scene) {
    if (this.needsResize) this.resize();
    this.webgl.render(scene, this.camera);
  }

  dispose() {
    this.abort.abort();
    this.webgl.setAnimationLoop(null);
    this.webgl.dispose();
    this.webgl.domElement.remove();
  }
}
