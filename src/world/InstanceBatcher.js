import * as THREE from 'three';

const _position = new THREE.Vector3();
const _quaternion = new THREE.Quaternion();
const _scale = new THREE.Vector3();
const _euler = new THREE.Euler(0, 0, 0, 'YXZ');

/**
 * Collects instances per kind, then builds one InstancedMesh per kind per grid chunk.
 * Chunks let three.js frustum-cull whole patches of forest and let update() hide patches
 * beyond each kind's cull distance, while keeping draw calls to a few per visible chunk.
 */
export class InstanceBatcher {
  constructor() {
    this.kinds = new Map();
    this.meshes = [];
  }

  define(name, geometry, material, { cull = Infinity, chunk = 40 } = {}) {
    this.kinds.set(name, { geometry, material, cull, chunk, chunks: new Map() });
  }

  /** Rotation order is yaw first (ry), then tilt (rx, rz) in the object's own frame. */
  add(name, x, y, z, sx, sy, sz, ry = 0, rx = 0, rz = 0, color = 0xffffff) {
    const kind = this.kinds.get(name);
    if (!kind) throw new Error(`Unknown instance kind "${name}"`);
    const key = `${Math.floor(x / kind.chunk)},${Math.floor(z / kind.chunk)}`;
    let list = kind.chunks.get(key);
    if (!list) kind.chunks.set(key, (list = []));
    _euler.set(rx, ry, rz);
    list.push({
      matrix: new THREE.Matrix4().compose(_position.set(x, y, z), _quaternion.setFromEuler(_euler), _scale.set(sx, sy, sz)),
      color: new THREE.Color(color),
    });
  }

  /** Adds an instance from a finished world matrix (e.g. Builder.place's transform); chunked by its translation. */
  addMatrix(name, matrix, color = 0xffffff) {
    const kind = this.kinds.get(name);
    if (!kind) throw new Error(`Unknown instance kind "${name}"`);
    const key = `${Math.floor(matrix.elements[12] / kind.chunk)},${Math.floor(matrix.elements[14] / kind.chunk)}`;
    let list = kind.chunks.get(key);
    if (!list) kind.chunks.set(key, (list = []));
    list.push({ matrix: matrix.clone(), color: new THREE.Color(color) });
  }

  flush(scene) {
    for (const kind of this.kinds.values()) {
      for (const list of kind.chunks.values()) {
        const mesh = new THREE.InstancedMesh(kind.geometry, kind.material, list.length);
        list.forEach((instance, i) => {
          mesh.setMatrixAt(i, instance.matrix);
          mesh.setColorAt(i, instance.color);
        });
        mesh.computeBoundingSphere();
        mesh.matrixAutoUpdate = false;
        mesh.userData.cull = kind.cull;
        scene.add(mesh);
        this.meshes.push(mesh);
      }
      kind.chunks.clear();
    }
  }

  /** Distance culling per chunk; frustum culling is left to three.js. */
  update(cameraPosition) {
    for (const mesh of this.meshes) {
      const sphere = mesh.boundingSphere;
      mesh.visible = sphere.center.distanceTo(cameraPosition) - sphere.radius < mesh.userData.cull;
    }
  }
}
