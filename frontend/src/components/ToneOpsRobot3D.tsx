"use client";

import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OBJLoader } from "three/examples/jsm/loaders/OBJLoader.js";

type AnimState =
  | "jetpack_crash"
  | "spin_360"
  | "backflip"
  | "jetpack_patrol"
  | "happy_bounce"
  | "peek_wave"
  | "barrel_roll"
  | "bug_scan"
  | "victory_hop"
  | "sleepy_hop";

const ANIM_ORDER: { id: AnimState; label: string }[] = [
  { id: "jetpack_crash", label: "Jetpack crash landing" },
  { id: "spin_360", label: "360° turntable" },
  { id: "backflip", label: "Rocket backflip" },
  { id: "jetpack_patrol", label: "Screen fly-by" },
  { id: "happy_bounce", label: "Victory dance" },
  { id: "peek_wave", label: "Peek & tilt" },
  { id: "barrel_roll", label: "Barrel roll" },
  { id: "bug_scan", label: "Bug scan" },
  { id: "victory_hop", label: "Fix verified" },
  { id: "sleepy_hop", label: "Power nap hop" },
];

export function ToneOpsRobot3D({ anchorId = "test-agent-anchor" }: { anchorId?: string }) {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const [animIndex, setAnimIndex] = useState(0);
  const [anchorVisible, setAnchorVisible] = useState(true);
  const [webglReady, setWebglReady] = useState(true);
  const animIndexRef = useRef(0);
  const stateStartRef = useRef(0);

  useEffect(() => {
    const container = mountRef.current;
    if (!container) return;

    const getSize = () => ({
      w: window.innerWidth || 1280,
      h: window.innerHeight || 720,
    });
    const { w: W, h: H } = getSize();

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    } catch {
      setWebglReady(false);
      return;
    }

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, W / H, 0.1, 100);
    camera.position.set(0, 0, 14);
    camera.lookAt(0, 0, 0);

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(W, H);
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.25;
    container.appendChild(renderer.domElement);

    const screenToWorld = (px: number, py: number) => {
      const { w, h } = getSize();
      const ndcX = (px / w) * 2 - 1;
      const ndcY = -(py / h) * 2 + 1;
      const halfH = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * camera.position.z;
      const halfW = halfH * (w / h);
      return { x: ndcX * halfW, y: ndcY * halfH };
    };

    // Soft studio lighting tuned for PBR textures
    scene.add(new THREE.HemisphereLight(0xfaf8ff, 0x3a2e68, 1.4));
    const key = new THREE.DirectionalLight(0xffffff, 2.0);
    key.position.set(6, 9, 9);
    scene.add(key);
    const rim = new THREE.DirectionalLight(0x8c7ae6, 1.5);
    rim.position.set(-7, 4, -5);
    scene.add(rim);
    const fill = new THREE.DirectionalLight(0x8be9fd, 0.9);
    fill.position.set(4, -2, 3);
    scene.add(fill);

    // Outer rig for flight physics & landing position
    const rig = new THREE.Group();
    scene.add(rig);

    // Inner pivot for squash-and-stretch + 360 rotations
    const pivot = new THREE.Group();
    rig.add(pivot);

    // Dual-tank Rocket Jetpack attached cleanly behind the robot's back
    const jetpack = new THREE.Group();
    jetpack.position.set(0, 0.0, -0.78);
    pivot.add(jetpack);

    const darkMetalMat = new THREE.MeshStandardMaterial({
      color: 0x222130,
      roughness: 0.36,
      metalness: 0.68,
    });
    const accentMat = new THREE.MeshStandardMaterial({
      color: 0x6750b9,
      roughness: 0.28,
      metalness: 0.28,
    });
    const flameMat = new THREE.MeshBasicMaterial({
      color: 0xff8b3d,
      transparent: true,
      opacity: 0.92,
    });
    const flameInnerMat = new THREE.MeshBasicMaterial({
      color: 0xfff0a6,
      transparent: true,
      opacity: 0.96,
    });

    const tankGeo = new THREE.CapsuleGeometry(0.18, 0.5, 8, 16);
    const bandGeo = new THREE.CylinderGeometry(0.195, 0.195, 0.12, 16);
    const nozGeo = new THREE.ConeGeometry(0.12, 0.22, 16);
    for (const sx of [-0.22, 0.22]) {
      const tank = new THREE.Mesh(tankGeo, darkMetalMat);
      tank.position.set(sx, 0, 0);
      const band = new THREE.Mesh(bandGeo, accentMat);
      band.position.set(sx, 0.12, 0);
      const noz = new THREE.Mesh(nozGeo, darkMetalMat);
      noz.position.set(sx, -0.38, 0);
      jetpack.add(tank, band, noz);
    }

    const flameGeo = new THREE.ConeGeometry(0.15, 0.9, 12);
    const flameInnerGeo = new THREE.ConeGeometry(0.085, 0.54, 10);
    const makeFlame = (sx: number) => {
      const g = new THREE.Group();
      g.position.set(sx, -0.92, 0);
      const outer = new THREE.Mesh(flameGeo, flameMat);
      outer.rotation.x = Math.PI;
      const inner = new THREE.Mesh(flameInnerGeo, flameInnerMat);
      inner.rotation.x = Math.PI;
      inner.position.y = 0.14;
      g.add(outer, inner);
      return g;
    };
    const flameL = makeFlame(-0.22);
    const flameR = makeFlame(0.22);
    jetpack.add(flameL, flameR);

    // Load the user's real PBR OBJ robot model
    const texLoader = new THREE.TextureLoader();
    const diffuse = texLoader.load("/models/robot/texture_diffuse.png");
    diffuse.colorSpace = THREE.SRGBColorSpace;
    const metallic = texLoader.load("/models/robot/texture_metallic.png");
    const normal = texLoader.load("/models/robot/texture_normal.png");
    const roughness = texLoader.load("/models/robot/texture_roughness.png");

    const pbrMat = new THREE.MeshStandardMaterial({
      map: diffuse,
      metalnessMap: metallic,
      normalMap: normal,
      roughnessMap: roughness,
      roughness: 0.72,
      metalness: 0.25,
    });

    const objLoader = new OBJLoader();
    objLoader.load("/models/robot/base.obj", (obj) => {
      // Normalize size to ~2.2 world units tall and center cleanly at origin
      const box = new THREE.Box3().setFromObject(obj);
      const size = new THREE.Vector3();
      const center = new THREE.Vector3();
      box.getSize(size);
      box.getCenter(center);

      const maxDim = Math.max(size.x, size.y, size.z) || 1;
      const scale = 2.15 / maxDim;
      obj.scale.setScalar(scale);
      obj.position.set(-center.x * scale, -center.y * scale + 0.18, -center.z * scale);

      obj.traverse((child) => {
        if (child instanceof THREE.Mesh) {
          child.material = pbrMat;
        }
      });

      pivot.add(obj);
    });

    // Smoke / crash dust particles
    const puffs: { mesh: THREE.Mesh; vx: number; vy: number; vz: number; life: number }[] = [];
    const puffGeo = new THREE.SphereGeometry(0.22, 10, 10);
    const spawnPuff = (x: number, y: number, z: number, color = 0xe8e4f7) => {
      if (puffs.length > 60) return;
      const mat = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.7 });
      const mesh = new THREE.Mesh(puffGeo, mat);
      mesh.position.set(x, y, z);
      scene.add(mesh);
      puffs.push({
        mesh,
        vx: (Math.random() - 0.5) * 3.0,
        vy: Math.random() * 1.8 + 0.5,
        vz: (Math.random() - 0.5) * 1.4,
        life: 1.0,
      });
    };

    // Subtle mouse look
    let lookX = 0;
    let lookY = 0;
    const onPointerMove = (e: PointerEvent) => {
      const { w, h } = getSize();
      lookX = (e.clientX / w - 0.5) * 2;
      lookY = (e.clientY / h - 0.5) * 2;
    };
    window.addEventListener("pointermove", onPointerMove);

    // Auto-cycle 10 animations every 3.0 seconds
    const clock = new THREE.Clock();
    stateStartRef.current = 0;
    const interval = window.setInterval(() => {
      const next = (animIndexRef.current + 1) % ANIM_ORDER.length;
      animIndexRef.current = next;
      stateStartRef.current = clock.getElapsedTime();
      setAnimIndex(next);
    }, 3000);

    let rafId = 0;
    let crashPuffed = false;

    const animate = () => {
      rafId = window.requestAnimationFrame(animate);
      const elapsed = clock.getElapsedTime();
      const dt = Math.min(elapsed - stateStartRef.current, 3.0);
      const state = ANIM_ORDER[animIndexRef.current].id;

      // Anchor right BEHIND the top edge of the glowing "Test Your Agent" button
      const anchor = document.getElementById(anchorId);
      const { w, h } = getSize();
      let landingX = 0;
      let landingY = 0;
      if (anchor) {
        const rect = anchor.getBoundingClientRect();
        const onScreen = rect.bottom > -120 && rect.top < h + 120;
        setAnchorVisible((prev) => (prev === onScreen ? prev : onScreen));
        const target = screenToWorld(rect.left + rect.width / 2, rect.top - 22);
        landingX = target.x;
        landingY = target.y;
      }

      const cornerTopRight = screenToWorld(w + 70, -40);
      const leftEdge = screenToWorld(w * 0.16, h * 0.34);
      const rightEdge = screenToWorld(w * 0.84, h * 0.32);

      let posX = landingX;
      let posY = landingY;
      let rotX = lookY * 0.14;
      let rotY = lookX * 0.35;
      let rotZ = 0;
      let sx = 1;
      let sy = 1;
      let flameOn = false;

      if (state === "jetpack_crash") {
        if (dt < 1.15) {
          const p = dt / 1.15;
          const ease = p * p;
          posX = THREE.MathUtils.lerp(cornerTopRight.x, landingX, ease) - Math.sin(p * Math.PI) * 3.8;
          posY = THREE.MathUtils.lerp(cornerTopRight.y, landingY, ease) + Math.sin(p * Math.PI) * 1.4;
          rotZ = THREE.MathUtils.lerp(0.85, -0.42, p);
          rotY = THREE.MathUtils.lerp(-1.1, 0.2, p);
          flameOn = true;
          crashPuffed = false;
          if (Math.random() < 0.72) {
            spawnPuff(posX + 0.3, posY + 0.2, -0.6, 0xfff0c2);
          }
        } else if (dt < 1.75) {
          const b = (dt - 1.15) / 0.6;
          if (!crashPuffed) {
            crashPuffed = true;
            for (let k = 0; k < 14; k++) {
              spawnPuff(
                landingX + (Math.random() - 0.5) * 1.1,
                landingY + 0.1,
                (Math.random() - 0.5) * 0.5,
              );
            }
          }
          posY = landingY + Math.abs(Math.sin(b * Math.PI * 2.5)) * 0.88 * (1 - b);
          rotZ = Math.sin(b * Math.PI * 3.5) * 0.45 * (1 - b);
          sy = b < 0.2 ? 0.74 : 1.0 + Math.sin(b * Math.PI * 2) * 0.16 * (1 - b);
          sx = 2 - sy;
        } else {
          const r = dt - 1.75;
          posY = landingY + Math.sin(r * 5) * 0.1;
          rotZ = Math.sin(r * 6) * 0.12 * Math.max(0, 1 - r);
        }
      } else if (state === "spin_360") {
        rotY = (dt / 3.0) * Math.PI * 2;
        posY = landingY + 0.35 + Math.sin(dt * 4) * 0.18;
        flameOn = true;
      } else if (state === "backflip") {
        const p = Math.min(dt / 1.5, 1);
        if (p < 0.18) {
          sy = 0.76;
          sx = 1.2;
        } else if (p < 0.86) {
          const j = (p - 0.18) / 0.68;
          posY = landingY + Math.sin(j * Math.PI) * 3.0;
          rotX = -j * Math.PI * 2;
          flameOn = j < 0.45;
        } else {
          const l = (p - 0.86) / 0.14;
          sy = 0.82 + 0.18 * l;
          sx = 1.15 - 0.15 * l;
        }
      } else if (state === "jetpack_patrol") {
        const p = dt / 3.0;
        if (p < 0.35) {
          const q = p / 0.35;
          posX = THREE.MathUtils.lerp(landingX, leftEdge.x, q);
          posY = THREE.MathUtils.lerp(landingY, leftEdge.y, q) + Math.sin(q * Math.PI) * 1.1;
          rotZ = 0.32;
          rotY = -0.65;
        } else if (p < 0.7) {
          const q = (p - 0.35) / 0.35;
          posX = THREE.MathUtils.lerp(leftEdge.x, rightEdge.x, q);
          posY = THREE.MathUtils.lerp(leftEdge.y, rightEdge.y, q) + Math.sin(q * Math.PI) * 1.2;
          rotZ = -0.32;
          rotY = 0.65;
        } else {
          const q = (p - 0.7) / 0.3;
          posX = THREE.MathUtils.lerp(rightEdge.x, landingX, q * q);
          posY = THREE.MathUtils.lerp(rightEdge.y, landingY, q * q);
          rotZ = 0.25 * (1 - q);
          rotY = -0.2 * (1 - q);
        }
        flameOn = true;
        if (Math.random() < 0.55) spawnPuff(posX, posY - 0.1, -0.5);
      } else if (state === "happy_bounce") {
        posY = landingY + Math.abs(Math.sin(dt * 7.5)) * 0.42;
        rotZ = Math.sin(dt * 3.8) * 0.18;
      } else if (state === "peek_wave") {
        posY = landingY - 0.15 + Math.sin(dt * 3.5) * 0.16;
        rotZ = Math.sin(dt * 5) * 0.22;
        rotY = Math.sin(dt * 2.5) * 0.3;
      } else if (state === "barrel_roll") {
        posY = landingY + 0.5 + Math.sin(dt * 2) * 0.22;
        rotZ = (dt / 3.0) * Math.PI * 2;
        flameOn = true;
      } else if (state === "bug_scan") {
        rotY = Math.sin(dt * 5.5) * 0.75;
        rotX = -0.06;
      } else if (state === "victory_hop") {
        posY = landingY + Math.abs(Math.sin(dt * 4.5)) * 0.65;
        sy = 0.94 + Math.abs(Math.cos(dt * 4.5)) * 0.1;
        sx = 2 - sy;
      } else if (state === "sleepy_hop") {
        if (dt < 1.5) {
          rotX = 0.34 + Math.sin(dt * 2) * 0.06;
          rotZ = 0.12;
        } else {
          const w2 = dt - 1.5;
          posY = landingY + Math.max(0, Math.sin(w2 * 6) * 0.6 * (1 - w2 / 1.5));
        }
      }

      rig.position.set(posX, posY, 0);
      pivot.rotation.set(rotX, rotY, rotZ);
      pivot.scale.set(sx, sy, sx);

      flameL.visible = flameOn;
      flameR.visible = flameOn;
      if (flameOn) {
        flameL.scale.set(1, 0.8 + Math.random() * 0.65, 1);
        flameR.scale.set(1, 0.8 + Math.random() * 0.65, 1);
      }

      for (let i = puffs.length - 1; i >= 0; i--) {
        const pf = puffs[i];
        pf.life -= 0.028;
        pf.mesh.position.x += pf.vx * 0.016;
        pf.mesh.position.y += pf.vy * 0.016;
        pf.mesh.position.z += pf.vz * 0.016;
        pf.mesh.scale.setScalar(1.0 + (1.0 - pf.life) * 2.0);
        (pf.mesh.material as THREE.MeshBasicMaterial).opacity = Math.max(0, pf.life * 0.65);
        if (pf.life <= 0) {
          scene.remove(pf.mesh);
          (pf.mesh.material as THREE.Material).dispose();
          puffs.splice(i, 1);
        }
      }

      renderer.render(scene, camera);
    };
    animate();

    const onResize = () => {
      const { w: nw, h: nh } = getSize();
      camera.aspect = nw / nh;
      camera.updateProjectionMatrix();
      renderer.setSize(nw, nh);
    };
    window.addEventListener("resize", onResize);

    return () => {
      window.cancelAnimationFrame(rafId);
      window.clearInterval(interval);
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("resize", onResize);
      renderer.dispose();
      if (renderer.domElement.parentNode === container) {
        container.removeChild(renderer.domElement);
      }
    };
  }, [anchorId]);

  if (!webglReady) return null;
  const current = ANIM_ORDER[animIndex];

  return (
    <>
      {/* Strictly z-[12]: ALWAYS behind the z-30 Test Your Agent button! */}
      <div
        ref={mountRef}
        aria-hidden="true"
        className={`fixed inset-0 z-[12] pointer-events-none transition-opacity duration-300 ${
          anchorVisible ? "opacity-100" : "opacity-0"
        }`}
      />
      <div className="mb-2 relative z-30 text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-[var(--surface)]/90 border border-[var(--border)] text-[var(--text-muted)] shadow-sm tabular-nums">
        {animIndex + 1}/10 · {current.label}
      </div>
    </>
  );
}
