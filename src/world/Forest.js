import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { addWind, windTime } from './atmosphere.js';
import { createCollider } from './collision.js';
import { applyGroundLook } from './groundLook.js';
import { InstanceBatcher } from './InstanceBatcher.js';
import { instancedModel } from './models.js';
import { Builder, SHAPES, buildProps } from './props.js';
import { LAKE, SITES, WATER_Y, WORLD_HALF, canopy, groundHeight, heightAt, mulberry32, noise, siteDistance, smoothstep, trailDistance } from './terrain.js';
import { PLANT_GEOMETRY, TALL_PLANTS, scatterDecor, scatterVegetation } from './vegetation.js';

const FOG_COLOR = 0x0b1424;
const FOG_DENSITY = 0.03;
// Where the moon hangs (north-west, ~37° up); the moonlight shines from the same direction.
const MOON_DIRECTION = new THREE.Vector3(-0.3, 0.6, -0.75).normalize();
const SKY_DISTANCE = 66; // inside the 80 m far plane
const TREE_CULL = 75;
const CAMPFIRE_INTENSITY = 30;

/**
 * The night forest: terrain, lake, instanced vegetation and props, sky and lights.
 * Exposes the same interface the player needs: colliders, groundHeight, spawn, update().
 */
export class Forest {
  constructor(scene, models = new Map()) {
    this.scene = scene;
    this.colliders = [];
    this.platforms = [];
    this.groundHeight = (x, z) => groundHeight(x, z, this.platforms);
    this.spawn = new THREE.Vector3(1.5, heightAt(1.5, 7.8), 7.8); // behind the fire, facing it (-Z)

    scene.background = new THREE.Color(FOG_COLOR);
    scene.fog = new THREE.FogExp2(FOG_COLOR, FOG_DENSITY);

    this.batcher = new InstanceBatcher();
    this.defineKinds(models);

    const lights = [];
    const clear = [];
    buildProps(new Builder({ batcher: this.batcher, colliders: this.colliders, platforms: this.platforms, clear, lights, models, scene }));
    scatterVegetation(this.batcher, this.colliders, clear, mulberry32(20261128));
    scatterDecor(this.batcher, clear, mulberry32(20261129)); // own stream: the vegetation placement above must not shift
    this.batcher.flush(scene);

    this.buildTerrain();
    this.buildSky();
    this.buildMoonbeams();
    this.buildLights(lights);
    this.buildCampfire();
    this.fireLevel = 1; // 1 = full blaze; story events can bank it down

    // Invisible walls just inside the dense border band.
    const edge = WORLD_HALF + 1;
    const span = edge * 2 + 2;
    this.colliders.push(
      createCollider(0, -edge, span, 1), createCollider(0, edge, span, 1),
      createCollider(-edge, 0, 1, span), createCollider(edge, 0, 1, span),
    );
  }

  defineKinds(models) {
    const tall = addWind(new THREE.MeshLambertMaterial({ vertexColors: true }), 0.35, 12);
    const low = addWind(new THREE.MeshLambertMaterial({ vertexColors: true }), 0.08, 1);
    for (const [kind, build] of Object.entries(PLANT_GEOMETRY)) {
      const isTall = TALL_PLANTS.includes(kind);
      const glb = instancedModel(models, kind);
      const material = glb ? addWind(glb.material.clone(), isTall ? 0.35 : 0.08, isTall ? 12 : 1) : isTall ? tall : low;
      const options = isTall ? { cull: TREE_CULL } : kind === 'grass' ? { cull: 30, chunk: 16 } : { cull: 45, chunk: 24 };
      this.batcher.define(kind, glb?.geometry ?? build(), material, options);
    }

    // Phase 3 decor: GLB-only, so a failed load just leaves it out (scatterDecor skips undefined kinds).
    const floorKit = models.get('kitForestFloor');
    const decor = {
      decorBracken: instancedModel(models, 'decorBracken'),
      decorMushrooms: instancedModel(models, 'decorMushrooms'),
      decorMoss: instancedModel(models, 'decorMoss'),
      decorPile: floorKit?.getObjectByName('BranchPile_A'),
      decorRoots: floorKit?.getObjectByName('Roots_A'),
    };
    for (const [kind, part] of Object.entries(decor)) {
      if (!part?.isMesh && !part?.geometry) continue;
      if (Array.isArray(part.material)) continue;
      this.batcher.define(kind, part.geometry, addWind(part.material.clone(), 0.08, 1), { cull: 40, chunk: 24 });
    }

    // Props: every shape in one white Lambert (colour comes per instance) plus a self-lit twin.
    const solid = new THREE.MeshLambertMaterial();
    this.glow = new THREE.MeshBasicMaterial();
    for (const [name, build] of Object.entries(SHAPES)) {
      const geometry = build();
      this.batcher.define(name, geometry, solid, { cull: TREE_CULL });
      this.batcher.define(`glow${name[0].toUpperCase()}${name.slice(1)}`, geometry, this.glow, { cull: TREE_CULL });
    }
  }

  buildTerrain() {
    const size = WORLD_HALF * 2 + 8;
    const geometry = new THREE.PlaneGeometry(size, size, 176, 176).rotateX(-Math.PI / 2);
    const position = geometry.attributes.position;
    const colors = new Float32Array(position.count * 3);
    const floor = new THREE.Color(0x1c2014);
    const grass = new THREE.Color(0x343c24);
    const dirt = new THREE.Color(0x4a3a28);
    const mud = new THREE.Color(0x241e17);
    const silt = new THREE.Color(0x4a4230);
    const wet = new THREE.Color(0x15110d);
    const c = new THREE.Color();
    for (let i = 0; i < position.count; i++) {
      const x = position.getX(i);
      const z = position.getZ(i);
      position.setY(i, heightAt(x, z));
      // Dark under thick canopy, dappled where moonlight gets through, open grass in clearings.
      const shade = canopy(x, z);
      c.copy(floor).multiplyScalar(0.7 + (1 - shade) * 0.6 * (0.6 + 0.8 * noise(x / 3.1, z / 3.1)));
      c.lerp(grass, 1 - smoothstep(-4, 4, siteDistance(x, z)));
      c.lerp(dirt, (1 - smoothstep(0.6, 1.8, trailDistance(x, z))) * (0.75 + 0.25 * noise(x * 1.3, z * 1.3)));
      const fromLake = Math.hypot(x - LAKE.x, z - LAKE.z);
      c.lerp(mud, 1 - smoothstep(LAKE.r - 1, LAKE.r + 3, fromLake));
      // Shoreline: a dark wet line at the water's edge, paler silt in the shallows below it, mud again in the deep.
      if (fromLake < LAKE.r + 14) {
        const above = position.getY(i) - WATER_Y;
        const shallows = smoothstep(0.05, -0.2, above) * smoothstep(-1.5, -0.6, above);
        c.lerp(silt, shallows * (1 - smoothstep(LAKE.r + 0.5, LAKE.r + 3.5, fromLake)));
        c.lerp(wet, 1 - smoothstep(0, 0.35, Math.abs(above - 0.05)));
      }
      c.toArray(colors, i * 3);
    }
    geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    geometry.computeVertexNormals();
    const ground = new THREE.Mesh(geometry, applyGroundLook(new THREE.MeshLambertMaterial({ vertexColors: true }), { trailDistance, siteDistance, noise, canopy }));
    ground.matrixAutoUpdate = false;

    // Clear in the shallows, dense over the deep. The rim fades out because on the south side the ground lies below
    // the water level past the disc, where a hard edge would hang in the air.
    const radius = LAKE.r + 2.5;
    const surface = new THREE.RingGeometry(0, radius, 96, 28).rotateX(-Math.PI / 2);
    const at = surface.attributes.position;
    const tint = new Float32Array(at.count * 4).fill(1);
    for (let i = 0; i < at.count; i++) {
      const depth = WATER_Y - heightAt(LAKE.x + at.getX(i), LAKE.z + at.getZ(i));
      const rim = 1 - smoothstep(radius - 1.5, radius, Math.hypot(at.getX(i), at.getZ(i)));
      tint[i * 4 + 3] = (0.55 + 0.42 * smoothstep(0, 1.5, depth)) * rim;
    }
    surface.setAttribute('color', new THREE.BufferAttribute(tint, 4));
    const water = new THREE.Mesh(
      surface,
      new THREE.MeshPhongMaterial({ color: 0x08111e, specular: 0x5a6a8a, shininess: 80, vertexColors: true, transparent: true, depthWrite: false }),
    );
    water.name = 'water';
    water.position.set(LAKE.x, WATER_Y, LAKE.z);
    water.updateMatrix();
    water.matrixAutoUpdate = false;
    this.scene.add(ground, water);
  }

  /** Moon, halo and stars ride along with the camera so they always read as infinitely far away. */
  buildSky() {
    this.sky = new THREE.Group();
    const moon = new THREE.Mesh(new THREE.CircleGeometry(1.6, 32), new THREE.MeshBasicMaterial({ color: 0xe6ebf5, fog: false }));
    const haloGeometry = new THREE.CircleGeometry(9, 32);
    const halo = new Float32Array(haloGeometry.attributes.position.count * 3);
    halo.set([0.03, 0.04, 0.06]); // centre vertex glows; the rim fades to nothing
    haloGeometry.setAttribute('color', new THREE.BufferAttribute(halo, 3));
    const haloMesh = new THREE.Mesh(haloGeometry, new THREE.MeshBasicMaterial({
      vertexColors: true, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, fog: false,
    }));
    for (const mesh of [haloMesh, moon]) {
      mesh.position.copy(MOON_DIRECTION).multiplyScalar(SKY_DISTANCE);
      mesh.lookAt(0, 0, 0);
    }
    moon.position.multiplyScalar(1.001);

    const rand = mulberry32(7);
    const stars = [];
    while (stars.length < 900 * 3) {
      const v = new THREE.Vector3(rand() * 2 - 1, rand(), rand() * 2 - 1);
      if (v.lengthSq() > 1 || v.y < 0.12) continue;
      v.normalize().multiplyScalar(SKY_DISTANCE + 4);
      stars.push(v.x, v.y, v.z);
    }
    const starGeometry = new THREE.BufferGeometry();
    starGeometry.setAttribute('position', new THREE.Float32BufferAttribute(stars, 3));
    const points = new THREE.Points(starGeometry, new THREE.PointsMaterial({ color: 0x8e9ac0, size: 1.4, sizeAttenuation: false, fog: false }));

    this.sky.add(points, haloMesh, moon);
    this.scene.add(this.sky);
  }

  /** Faint additive shafts of moonlight slanting into the clearings. */
  buildMoonbeams() {
    const geometry = new THREE.CylinderGeometry(1.1, 2.2, 28, 10, 1, true).translate(0, 14, 0);
    const position = geometry.attributes.position;
    const colors = new Float32Array(position.count * 3);
    for (let i = 0; i < position.count; i++) {
      const k = 0.004 * (1 - position.getY(i) / 28); // tiny: additive blending happens after sRGB encoding, which brightens low values a lot
      colors.set([k * 0.75, k * 0.85, k], i * 3);
    }
    geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    const material = new THREE.MeshBasicMaterial({
      vertexColors: true, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, side: THREE.DoubleSide, fog: false,
    });

    const rand = mulberry32(99);
    const spots = [];
    for (const site of Object.values(SITES)) {
      for (let i = 0; i < 2; i++) {
        const a = rand() * Math.PI * 2;
        const r = site.r * (0.35 + rand() * 0.45);
        spots.push([site.x + Math.cos(a) * r, site.z + Math.sin(a) * r]);
      }
    }
    const beams = new THREE.InstancedMesh(geometry, material, spots.length);
    const tilt = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), MOON_DIRECTION);
    const m = new THREE.Matrix4();
    spots.forEach(([x, z], i) => {
      const s = 0.8 + rand() * 0.6;
      beams.setMatrixAt(i, m.compose(new THREE.Vector3(x, heightAt(x, z) - 0.2, z), tilt, new THREE.Vector3(s, 1, s)));
    });
    beams.computeBoundingSphere();
    beams.renderOrder = 2;
    this.scene.add(beams);
  }

  buildLights(lights) {
    // Moonlit fill: enough to read silhouettes and trails without the flashlight.
    this.scene.add(new THREE.HemisphereLight(0x4b5d8a, 0x15170f, 1.5));
    const moon = new THREE.DirectionalLight(0xaabbe0, 0.9);
    moon.position.copy(MOON_DIRECTION).multiplyScalar(100);
    this.scene.add(moon); // no shadows: thousands of trees would make shadow maps the main cost

    for (const l of lights) {
      const light = new THREE.PointLight(l.color, l.intensity, l.distance, l.decay);
      light.position.set(l.x, l.y, l.z);
      this.scene.add(light);
      if (l.name === 'campfire') this.campfire = light;
    }
  }

  /** Flames: a few vertex-coloured cones merged into one additive mesh. */
  buildCampfire() {
    const flames = [[0, 0, 0.32, 1.1], [0.18, 0.1, 0.22, 0.8], [-0.15, 0.12, 0.2, 0.75], [0.02, -0.18, 0.18, 0.65]].map(([x, z, r, h]) => {
      const cone = new THREE.ConeGeometry(r, h, 7, 1, true).translate(x, h / 2, z);
      const position = cone.attributes.position;
      const colors = new Float32Array(position.count * 3);
      for (let i = 0; i < position.count; i++) {
        const t = position.getY(i) / h;
        colors.set([0.8, 0.32 + 0.2 * t, 0.08 * (1 - t)].map((v) => v * (1 - t * 0.85)), i * 3);
      }
      cone.setAttribute('color', new THREE.BufferAttribute(colors, 3));
      return cone.deleteAttribute('uv').deleteAttribute('normal');
    });
    this.flames = new THREE.Mesh(mergeGeometries(flames), new THREE.MeshBasicMaterial({
      vertexColors: true, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, side: THREE.DoubleSide,
    }));
    this.flames.position.set(SITES.camp.x, SITES.camp.y + 0.08, SITES.camp.z);
    this.scene.add(this.flames);
  }

  /** `time` in seconds. */
  update(time, camera) {
    windTime.value = time;

    // Incommensurate sines: an irregular fire flicker that never visibly loops.
    const flicker = 0.82 + 0.1 * Math.sin(time * 9.1) + 0.06 * Math.sin(time * 23.3 + 1.1) + 0.04 * Math.sin(time * 41.7 + 0.3);
    this.campfire.intensity = CAMPFIRE_INTENSITY * flicker * this.fireLevel;
    this.flames.scale.set(this.fireLevel, (0.75 + flicker * 0.35) * this.fireLevel, this.fireLevel);
    this.flames.rotation.y = Math.sin(time * 1.7) * 0.4;

    this.sky.position.copy(camera.position);
    this.batcher.update(camera.position);
  }
}
