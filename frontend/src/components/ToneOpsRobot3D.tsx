"use client";

import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OBJLoader } from "three/examples/jsm/loaders/OBJLoader.js";

/**
 * Full-viewport 3D robot overlay strictly behind the Test Your Agent button (z-[12] < z-30).
 * Plays ONE polished looping signature sequence:
 *   0.0 - 1.4s  Rocket jetpack blast-in from top-right corner across the viewport
 *   1.4 - 2.2s  Funny crash landing right on top of the button (squash, bounce, dust burst)
 *   2.2 - 3.0s  Dizzy wobble -> shakes it off and stands upright
 *   3.0 - 6.6s  Proud standing pose with subtle bounce + expressive emotion glow
 *   6.6 - 7.8s  Quick rocket takeoff to repeat cleanly
 */
export function ToneOpsRobot3D({ anchorId = "test-agent-anchor" }: { anchorId?: string }) {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const [anchorVisible, setAnchorVisible] = useState(true);
  const [webglReady, setWebglReady] = useState(true);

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
    const camera = new THREE.PerspectiveCamera(40, W / H, 0.1, 100);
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

    // ToneOps-themed studio lighting (clean white key + strong violet rim + cyan fill)
    scene.add(new THREE.HemisphereLight(0xf3efff, 0x3b2c78, 1.35));
    const key = new THREE.DirectionalLight(0xffffff, 1.9);
    key.position.set(6, 9, 9);
    scene.add(key);
    const hemi = new THREE.HemisphereLight(0xf3f0ff, 0x3a2e72, 1.45);
    scene.add(hemi);
    const rim = new THREE.DirectionalLight(0xa996ff, 1.85);
    rim.position.set(-7, 4, -5);
    scene.add(rim);
    const fill = new THREE.DirectionalLight(0x7ee0ff, 1.25);
    fill.position.set(4, -2, 3);
    scene.add(fill);

    // Outer rig sits at exact world position of robot's FEET (so landing sits flush on button!)
    const rig = new THREE.Group();
    scene.add(rig);

    const pivot = new THREE.Group();
    rig.add(pivot);

    // Compact scale so he stands nicely on the Test Your Agent pill
    const MODEL_HEIGHT = 1.18;

    // Dual-tank violet/obsidian rocket jetpack attached behind the robot's back
    const jetpack = new THREE.Group();
    jetpack.position.set(0, MODEL_HEIGHT * 0.48, -0.36);
    pivot.add(jetpack);

    const darkMetalMat = new THREE.MeshStandardMaterial({
      color: 0x45388a,
      roughness: 0.36,
      metalness: 0.25,
      emissive: 0x2f236b,
      emissiveIntensity: 0.38,
    });
    const accentMat = new THREE.MeshStandardMaterial({
      color: 0x8c78e6,
      roughness: 0.25,
      metalness: 0.18,
      emissive: 0x5c46b8,
      emissiveIntensity: 0.52,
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

    const tankGeo = new THREE.CapsuleGeometry(0.1, 0.28, 8, 14);
    const bandGeo = new THREE.CylinderGeometry(0.108, 0.108, 0.07, 14);
    const nozGeo = new THREE.ConeGeometry(0.068, 0.12, 14);
    for (const sx of [-0.12, 0.12]) {
      const tank = new THREE.Mesh(tankGeo, darkMetalMat);
      tank.position.set(sx, 0, 0);
      const band = new THREE.Mesh(bandGeo, accentMat);
      band.position.set(sx, 0.06, 0);
      const noz = new THREE.Mesh(nozGeo, darkMetalMat);
      noz.position.set(sx, -0.21, 0);
      jetpack.add(tank, band, noz);
    }

    const flameGeo = new THREE.ConeGeometry(0.085, 0.52, 12);
    const flameInnerGeo = new THREE.ConeGeometry(0.048, 0.32, 10);
    const makeFlame = (sx: number) => {
      const g = new THREE.Group();
      g.position.set(sx, -0.52, 0);
      const outer = new THREE.Mesh(flameGeo, flameMat);
      outer.rotation.x = Math.PI;
      const inner = new THREE.Mesh(flameInnerGeo, flameInnerMat);
      inner.rotation.x = Math.PI;
      inner.position.y = 0.08;
      g.add(outer, inner);
      return g;
    };
    const flameL = makeFlame(-0.12);
    const flameR = makeFlame(0.12);
    jetpack.add(flameL, flameR);

    // Expressive glowing emotion eyes overlay (placed gently above/beside head via glowing visor mood sprite)
    const createMoodSprite = (drawFn: (ctx: CanvasRenderingContext2D) => void) => {
      const canvas = document.createElement("canvas");
      canvas.width = 128;
      canvas.height = 128;
      const ctx = canvas.getContext("2d");
      if (ctx) drawFn(ctx);
      const tex = new THREE.CanvasTexture(canvas);
      const mat = new THREE.SpriteMaterial({ map: tex, transparent: true, opacity: 0 });
      const sprite = new THREE.Sprite(mat);
      sprite.scale.set(0.56, 0.56, 1);
      sprite.position.set(0.62, MODEL_HEIGHT + 0.12, 0.25);
      return sprite;
    };

    const moodShock = createMoodSprite((ctx) => {
      ctx.fillStyle = "#FF6B63";
      ctx.beginPath();
      ctx.arc(64, 64, 48, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = "#FFFFFF";
      ctx.font = "bold 72px system-ui";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText("!", 64, 68);
    });
    const moodDizzy = createMoodSprite((ctx) => {
      ctx.fillStyle = "#FBBF24";
      ctx.beginPath();
      ctx.arc(64, 64, 48, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "#1b1a21";
      ctx.lineWidth = 8;
      ctx.beginPath();
      ctx.arc(64, 64, 24, 0, Math.PI * 1.65);
      ctx.stroke();
    });
    const moodHappy = createMoodSprite((ctx) => {
      ctx.fillStyle = "#34D399";
      ctx.beginPath();
      ctx.arc(64, 64, 48, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "#FFFFFF";
      ctx.lineWidth = 10;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      ctx.beginPath();
      ctx.moveTo(40, 66);
      ctx.lineTo(58, 84);
      ctx.lineTo(90, 48);
      ctx.stroke();
    });
    pivot.add(moodShock, moodDizzy, moodHappy);

    // Load user's real PBR OBJ robot model tinted to ToneOps lavender-violet theme
    const texLoader = new THREE.TextureLoader();
    const diffuse = texLoader.load("/models/robot/texture_diffuse.png");
    diffuse.colorSpace = THREE.SRGBColorSpace;
    const normal = texLoader.load("/models/robot/texture_normal.png");
    const roughness = texLoader.load("/models/robot/texture_roughness.png");

    const pbrMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color(0xcabaff), // Crisp ToneOps lavender-violet body
      map: diffuse,
      normalMap: normal,
      roughnessMap: roughness,
      roughness: 0.48,
      metalness: 0.08,
      emissive: new THREE.Color(0x5b44b8),
      emissiveIntensity: 0.42,
    });

    const objLoader = new OBJLoader();
    objLoader.load("/models/robot/base.obj", (obj) => {
      const box = new THREE.Box3().setFromObject(obj);
      const size = new THREE.Vector3();
      const center = new THREE.Vector3();
      box.getSize(size);
      box.getCenter(center);

      const scale = MODEL_HEIGHT / (size.y || 1);
      obj.scale.setScalar(scale);
      // Align robot's FEET strictly to y = 0 inside pivot so he stands flush on the button!
      obj.position.set(
        -center.x * scale,
        -box.min.y * scale,
        -center.z * scale,
      );
      obj.traverse((child) => {
        if (child instanceof THREE.Mesh) {
          child.material = pbrMat;
        }
      });
      pivot.add(obj);
    });

    // Smoke / crash dust particles
    const puffs: { mesh: THREE.Mesh; vx: number; vy: number; vz: number; life: number }[] = [];
    const puffGeo = new THREE.SphereGeometry(0.14, 10, 10);
    const spawnPuff = (x: number, y: number, z: number, color = 0xc4b8f5) => {
      if (puffs.length > 48) return;
      const mat = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.45 });
      const mesh = new THREE.Mesh(puffGeo, mat);
      mesh.position.set(x, y, z);
      scene.add(mesh);
      puffs.push({
        mesh,
        vx: (Math.random() - 0.5) * 2.2,
        vy: Math.random() * 1.4 + 0.3,
        vz: (Math.random() - 0.5) * 1.0,
        life: 1.0,
      });
    };

    const clock = new THREE.Clock();
    const LOOP_DURATION = 7.8;
    let crashPuffed = false;
    let rafId = 0;

    const animate = () => {
      rafId = window.requestAnimationFrame(animate);
      const t = clock.getElapsedTime() % LOOP_DURATION;

      const anchor = document.getElementById(anchorId);
      const { w, h } = getSize();
      let landingX = 0;
      let landingY = 0;
      if (anchor) {
        const rect = anchor.getBoundingClientRect();
        const onScreen = rect.bottom > -120 && rect.top < h + 120;
        setAnchorVisible((prev) => (prev === onScreen ? prev : onScreen));
        // Stand strictly flush on the top center of the button
        const target = screenToWorld(rect.left + rect.width / 2, rect.top + 8);
        landingX = target.x;
        landingY = target.y;
      }

      const cornerTopRight = screenToWorld(w + 60, -40);

      let posX = landingX;
      let posY = landingY;
      let rotX = 0;
      let rotY = 0;
      let rotZ = 0;
      let sx = 1;
      let sy = 1;
      let flameOn = false;
      moodShock.material.opacity = 0;
      moodDizzy.material.opacity = 0;
      moodHappy.material.opacity = 0;

      if (t < 1.4) {
        // 1. Blast in from top-right corner with rocket flames!
        const p = t / 1.4;
        const ease = p * p;
        posX = THREE.MathUtils.lerp(cornerTopRight.x, landingX, ease) - Math.sin(p * Math.PI) * 3.0;
        posY = THREE.MathUtils.lerp(cornerTopRight.y, landingY, ease) + Math.sin(p * Math.PI) * 1.1;
        rotZ = THREE.MathUtils.lerp(0.85, -0.32, p);
        rotY = THREE.MathUtils.lerp(-1.1, 0.0, p);
        flameOn = true;
        crashPuffed = false;
        if (Math.random() < 0.7) {
          spawnPuff(posX + 0.18, posY + 0.2, -0.45, 0xffe9b5);
        }
      } else if (t < 2.2) {
        // 2. Funny crash landing right on top of the button!
        const b = (t - 1.4) / 0.8;
        if (!crashPuffed) {
          crashPuffed = true;
          for (let k = 0; k < 14; k++) {
            spawnPuff(
              landingX + (Math.random() - 0.5) * 0.9,
              landingY + 0.1,
              (Math.random() - 0.5) * 0.4,
            );
          }
        }
        posY = landingY + Math.abs(Math.sin(b * Math.PI * 2.5)) * 0.58 * (1 - b);
        rotZ = Math.sin(b * Math.PI * 3.5) * 0.44 * (1 - b);
        sy = b < 0.22 ? 0.74 : 1.0 + Math.sin(b * Math.PI * 2) * 0.15 * (1 - b);
        sx = 2 - sy;
        moodShock.material.opacity = b < 0.45 ? 1 : 1 - (b - 0.45) / 0.35;
      } else if (t < 3.0) {
        // 3. Dizzy head wobble -> pops back up cleanly
        const d = (t - 2.2) / 0.8;
        rotZ = Math.sin(d * Math.PI * 4) * 0.16 * (1 - d);
        rotY = Math.sin(d * Math.PI * 2) * 0.25 * (1 - d);
        moodDizzy.material.opacity = 1 - Math.abs(d - 0.4) * 1.4;
      } else if (t < 6.6) {
        // 4. Proud happy standing on the button + gentle bounce + verified check mood
        const s = t - 3.0;
        posY = landingY + Math.abs(Math.sin(s * 2.6)) * 0.08;
        rotY = Math.sin(s * 1.8) * 0.22;
        rotZ = Math.sin(s * 2.4) * 0.04;
        moodHappy.material.opacity = s < 0.4 ? s / 0.4 : s > 3.1 ? (3.6 - s) / 0.5 : 1;
      } else {
        // 5. Quick rocket blast-off back to top-right corner to loop
        const p = (t - 6.6) / 1.2;
        const ease = p * p;
        posX = THREE.MathUtils.lerp(landingX, cornerTopRight.x, ease);
        posY = THREE.MathUtils.lerp(landingY, cornerTopRight.y, ease);
        rotZ = THREE.MathUtils.lerp(0, -0.55, p);
        rotY = THREE.MathUtils.lerp(0, 0.9, p);
        flameOn = true;
        if (Math.random() < 0.7) {
          spawnPuff(posX, posY + 0.05, -0.45, 0xffe9b5);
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
        pf.life -= 0.032;
        pf.mesh.position.x += pf.vx * 0.016;
        pf.mesh.position.y += pf.vy * 0.016;
        pf.mesh.position.z += pf.vz * 0.016;
        pf.mesh.scale.setScalar(1.0 + (1.0 - pf.life) * 1.9);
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
      window.removeEventListener("resize", onResize);
      renderer.dispose();
      if (renderer.domElement.parentNode === container) {
        container.removeChild(renderer.domElement);
      }
    };
  }, [anchorId]);

  if (!webglReady) return null;

  // Strictly z-[1]: behind headline text (z-10), cards (z-20), and Test Your Agent button (z-30).
  return (
    <div
      ref={mountRef}
      aria-hidden="true"
      className={`fixed inset-0 z-[1] pointer-events-none transition-opacity duration-300 ${
        anchorVisible ? "opacity-100" : "opacity-0"
      }`}
    />
  );
}
