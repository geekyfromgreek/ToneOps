"use client";

import { useEffect, useRef, useState } from "react";
import * as THREE from "three";

type AnimState =
  | "jetpack_crash"
  | "thumbs_up"
  | "spin_360"
  | "backflip"
  | "jetpack_patrol"
  | "happy_dance"
  | "wave_hello"
  | "alert_scan"
  | "proud_nod"
  | "sleepy_bonk";

const ANIM_ORDER: { id: AnimState; label: string }[] = [
  { id: "jetpack_crash", label: "Jetpack crash landing" },
  { id: "thumbs_up", label: "Thumbs up!" },
  { id: "spin_360", label: "360° turntable" },
  { id: "backflip", label: "Rocket backflip" },
  { id: "jetpack_patrol", label: "Screen fly-by" },
  { id: "happy_dance", label: "Victory dance" },
  { id: "wave_hello", label: "Wave hello" },
  { id: "alert_scan", label: "Bug scan" },
  { id: "proud_nod", label: "Fix verified" },
  { id: "sleepy_bonk", label: "Power nap hop" },
];

export function ToneOpsRobot3D({ anchorId = "test-agent-anchor" }: { anchorId?: string }) {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const [animIndex, setAnimIndex] = useState(0);
  const [anchorVisible, setAnchorVisible] = useState(true);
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

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, W / H, 0.1, 100);
    camera.position.set(0, 0, 14);
    camera.lookAt(0, 0, 0);

    const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(W, H);
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.15;
    container.appendChild(renderer.domElement);

    // Helper: screen (px, py) -> Three.js world (wx, wy) on z=0 plane
    const screenToWorld = (px: number, py: number) => {
      const { w, h } = getSize();
      const ndcX = (px / w) * 2 - 1;
      const ndcY = -(py / h) * 2 + 1;
      const halfH = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * camera.position.z;
      const halfW = halfH * (w / h);
      return { x: ndcX * halfW, y: ndcY * halfH, halfW, halfH };
    };

    // Studio lighting
    scene.add(new THREE.HemisphereLight(0xf6f4ff, 0x3a2e68, 1.2));
    const key = new THREE.DirectionalLight(0xffffff, 1.7);
    key.position.set(6, 9, 8);
    scene.add(key);
    const rim = new THREE.DirectionalLight(0x8c7ae6, 1.35);
    rim.position.set(-7, 4, -5);
    scene.add(rim);
    const fill = new THREE.DirectionalLight(0x7ee8fa, 0.75);
    fill.position.set(4, -1, -3);
    scene.add(fill);

    // PBR Materials
    const ceramicMat = new THREE.MeshStandardMaterial({
      color: 0xf4f3fa,
      roughness: 0.22,
      metalness: 0.08,
    });
    const accentMat = new THREE.MeshStandardMaterial({
      color: 0x6750b9,
      roughness: 0.28,
      metalness: 0.28,
    });
    const darkMetalMat = new THREE.MeshStandardMaterial({
      color: 0x201f2b,
      roughness: 0.36,
      metalness: 0.65,
    });
    const visorMat = new THREE.MeshPhysicalMaterial({
      color: 0x101322,
      roughness: 0.08,
      metalness: 0.1,
      clearcoat: 1.0,
      clearcoatRoughness: 0.06,
    });
    const eyeMat = new THREE.MeshBasicMaterial({ color: 0x9ef0ff });
    const flameMat = new THREE.MeshBasicMaterial({
      color: 0xff8b3d,
      transparent: true,
      opacity: 0.94,
    });
    const flameInnerMat = new THREE.MeshBasicMaterial({
      color: 0xfff0a6,
      transparent: true,
      opacity: 0.96,
    });

    // Articulated robot rig
    const robot = new THREE.Group();
    const ROBOT_SCALE = 0.78;
    robot.scale.setScalar(ROBOT_SCALE);
    scene.add(robot);

    const body = new THREE.Group();
    robot.add(body);

    // Legs & feet
    const legGeo = new THREE.CapsuleGeometry(0.16, 0.34, 8, 16);
    const footGeo = new THREE.BoxGeometry(0.32, 0.14, 0.44);
    const leftLeg = new THREE.Mesh(legGeo, ceramicMat);
    leftLeg.position.set(-0.26, 0.42, 0);
    const rightLeg = new THREE.Mesh(legGeo, ceramicMat);
    rightLeg.position.set(0.26, 0.42, 0);
    const leftFoot = new THREE.Mesh(footGeo, accentMat);
    leftFoot.position.set(-0.26, 0.1, 0.08);
    const rightFoot = new THREE.Mesh(footGeo, accentMat);
    rightFoot.position.set(0.26, 0.1, 0.08);
    body.add(leftLeg, rightLeg, leftFoot, rightFoot);

    // Torso & badge
    const torso = new THREE.Mesh(new THREE.CapsuleGeometry(0.52, 0.45, 12, 24), ceramicMat);
    torso.position.y = 1.02;
    const chest = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.24, 0.08, 24), accentMat);
    chest.rotation.x = Math.PI / 2;
    chest.position.set(0, 1.08, 0.49);
    body.add(torso, chest);

    // Dual-tank Rocket Jetpack
    const jetpack = new THREE.Group();
    jetpack.position.set(0, 1.04, -0.56);
    body.add(jetpack);
    const tankGeo = new THREE.CapsuleGeometry(0.17, 0.48, 8, 16);
    const bandGeo = new THREE.CylinderGeometry(0.185, 0.185, 0.12, 16);
    const nozGeo = new THREE.ConeGeometry(0.12, 0.22, 16);
    for (const sx of [-0.2, 0.2]) {
      const tank = new THREE.Mesh(tankGeo, darkMetalMat);
      tank.position.x = sx;
      const band = new THREE.Mesh(bandGeo, accentMat);
      band.position.set(sx, 0.1, 0);
      const noz = new THREE.Mesh(nozGeo, darkMetalMat);
      noz.position.set(sx, -0.36, 0);
      jetpack.add(tank, band, noz);
    }

    const flameGeo = new THREE.ConeGeometry(0.14, 0.85, 12);
    const flameInnerGeo = new THREE.ConeGeometry(0.08, 0.52, 10);
    const makeFlame = (sx: number) => {
      const g = new THREE.Group();
      g.position.set(sx, -0.86, 0);
      const o = new THREE.Mesh(flameGeo, flameMat);
      o.rotation.x = Math.PI;
      const inn = new THREE.Mesh(flameInnerGeo, flameInnerMat);
      inn.rotation.x = Math.PI;
      inn.position.y = 0.12;
      g.add(o, inn);
      return g;
    };
    const flameL = makeFlame(-0.2);
    const flameR = makeFlame(0.2);
    jetpack.add(flameL, flameR);

    // Head + headphones + mic + antenna
    const head = new THREE.Group();
    head.position.set(0, 1.92, 0);
    body.add(head);

    const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.22, 0.2, 16), darkMetalMat);
    neck.position.y = -0.44;
    const helmet = new THREE.Mesh(new THREE.SphereGeometry(0.56, 28, 24), ceramicMat);
    helmet.scale.set(1.14, 0.94, 0.96);
    const visor = new THREE.Mesh(new THREE.SphereGeometry(0.49, 24, 20), visorMat);
    visor.scale.set(1.06, 0.72, 0.45);
    visor.position.set(0, 0, 0.37);

    const eyeGeo = new THREE.CapsuleGeometry(0.068, 0.06, 6, 12);
    const eyeL = new THREE.Mesh(eyeGeo, eyeMat);
    eyeL.position.set(-0.2, 0.05, 0.565);
    const eyeR = new THREE.Mesh(eyeGeo, eyeMat);
    eyeR.position.set(0.2, 0.05, 0.565);
    const smile = new THREE.Mesh(
      new THREE.TorusGeometry(0.11, 0.025, 8, 18, Math.PI),
      eyeMat,
    );
    smile.rotation.z = Math.PI;
    smile.position.set(0, -0.07, 0.565);

    const cupGeo = new THREE.CylinderGeometry(0.22, 0.22, 0.14, 20);
    const cupL = new THREE.Mesh(cupGeo, accentMat);
    cupL.rotation.z = Math.PI / 2;
    cupL.position.set(-0.66, 0, 0);
    const cupR = new THREE.Mesh(cupGeo, accentMat);
    cupR.rotation.z = Math.PI / 2;
    cupR.position.set(0.66, 0, 0);

    const micBoom = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.45, 8), accentMat);
    micBoom.rotation.set(0.6, 0, -1.0);
    micBoom.position.set(0.45, -0.22, 0.32);
    const micTip = new THREE.Mesh(new THREE.SphereGeometry(0.055, 12, 12), darkMetalMat);
    micTip.position.set(0.25, -0.28, 0.48);

    const ant = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.26, 8), darkMetalMat);
    ant.position.set(0, 0.62, 0);
    const antTip = new THREE.Mesh(new THREE.SphereGeometry(0.075, 12, 12), eyeMat);
    antTip.position.set(0, 0.78, 0);

    head.add(neck, helmet, visor, eyeL, eyeR, smile, cupL, cupR, micBoom, micTip, ant, antTip);

    // Arms + articulated thumbs-up
    const armGeo = new THREE.CapsuleGeometry(0.13, 0.42, 8, 16);
    const leftArm = new THREE.Group();
    leftArm.position.set(-0.66, 1.24, 0);
    const lArmMesh = new THREE.Mesh(armGeo, ceramicMat);
    lArmMesh.position.y = -0.22;
    leftArm.add(
      lArmMesh,
      new THREE.Mesh(new THREE.SphereGeometry(0.17, 14, 14), accentMat),
      Object.assign(new THREE.Mesh(new THREE.SphereGeometry(0.14, 14, 14), darkMetalMat), {
        position: new THREE.Vector3(0, -0.5, 0),
      }),
    );
    body.add(leftArm);

    const rightArm = new THREE.Group();
    rightArm.position.set(0.66, 1.24, 0);
    const rArmMesh = new THREE.Mesh(armGeo, ceramicMat);
    rArmMesh.position.y = -0.22;
    const rFist = new THREE.Mesh(new THREE.SphereGeometry(0.145, 14, 14), ceramicMat);
    rFist.position.y = -0.5;
    const thumb = new THREE.Mesh(new THREE.CapsuleGeometry(0.052, 0.16, 6, 10), accentMat);
    thumb.position.set(0.1, -0.44, 0.08);
    thumb.rotation.z = -0.2;
    rightArm.add(
      rArmMesh,
      new THREE.Mesh(new THREE.SphereGeometry(0.17, 14, 14), accentMat),
      rFist,
      thumb,
    );
    body.add(rightArm);

    // Smoke / dust burst particles in full viewport space
    const puffs: { mesh: THREE.Mesh; vx: number; vy: number; vz: number; life: number }[] = [];
    const puffGeo = new THREE.SphereGeometry(0.22, 10, 10);
    const spawnPuff = (x: number, y: number, z: number, color = 0xe8e4f7) => {
      if (puffs.length > 60) return;
      const mat = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.72 });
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

    // Pointer tracking
    let targetLookX = 0;
    let targetLookY = 0;
    const onPointerMove = (e: PointerEvent) => {
      const { w, h } = getSize();
      targetLookX = (e.clientX / w - 0.5) * 2;
      targetLookY = (e.clientY / h - 0.5) * 2;
    };
    window.addEventListener("pointermove", onPointerMove);

    // Auto-cycle 10 animations every 3.0s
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

      // Measure live position of the "Test Your Agent" button!
      const anchor = document.getElementById(anchorId);
      const { w, h } = getSize();
      let landingX = 0;
      let landingY = 0;
      if (anchor) {
        const rect = anchor.getBoundingClientRect();
        const onScreen = rect.bottom > -120 && rect.top < h + 120;
        setAnchorVisible((prev) => (prev === onScreen ? prev : onScreen));
        const target = screenToWorld(rect.left + rect.width / 2, rect.top + 6);
        landingX = target.x;
        landingY = target.y;
      }
      const cornerTopRight = screenToWorld(w + 60, -40);
      const leftEdge = screenToWorld(w * 0.16, h * 0.34);
      const rightEdge = screenToWorld(w * 0.84, h * 0.32);

      let posX = landingX;
      let posY = landingY;
      let rotX = 0;
      let rotY = targetLookX * 0.32;
      let rotZ = 0;
      let sx = 1;
      let sy = 1;
      let headRx = targetLookY * 0.18;
      let headRy = targetLookX * 0.4;
      let headRz = 0;
      let lArmRx = 0;
      let lArmRz = 0.22;
      let rArmRx = 0;
      let rArmRz = -0.22;
      let thumbScale = 0.01;
      let flameOn = false;
      eyeMat.color.setHex(0x9ef0ff);

      if (state === "jetpack_crash") {
        if (dt < 1.15) {
          // Blast from real top-right corner of viewport in a dramatic curve down onto the button!
          const p = dt / 1.15;
          const ease = p * p;
          posX = THREE.MathUtils.lerp(cornerTopRight.x, landingX, ease) - Math.sin(p * Math.PI) * 3.8;
          posY = THREE.MathUtils.lerp(cornerTopRight.y, landingY, ease) + Math.sin(p * Math.PI) * 1.4;
          rotZ = THREE.MathUtils.lerp(0.85, -0.45, p);
          rotY = THREE.MathUtils.lerp(-0.9, 0.2, p);
          flameOn = true;
          crashPuffed = false;
          if (Math.random() < 0.75) {
            spawnPuff(posX + 0.35, posY + 0.3, -0.5, 0xfff0c2);
          }
        } else if (dt < 1.75) {
          // Funny crash-landing bounce + squash + comic dust burst right on the button!
          const b = (dt - 1.15) / 0.6;
          if (!crashPuffed) {
            crashPuffed = true;
            for (let k = 0; k < 14; k++) {
              spawnPuff(landingX + (Math.random() - 0.5) * 1.1, landingY + 0.2, (Math.random() - 0.5) * 0.6);
            }
          }
          posY = landingY + Math.abs(Math.sin(b * Math.PI * 2.5)) * 0.9 * (1 - b);
          rotZ = Math.sin(b * Math.PI * 3.5) * 0.48 * (1 - b);
          sy = b < 0.2 ? 0.72 : 1.0 + Math.sin(b * Math.PI * 2) * 0.18 * (1 - b);
          sx = 2 - sy;
          eyeMat.color.setHex(0xfbbf24);
        } else {
          // Stand up proud right on top of the Test Your Agent button & show thumbs up!
          const r = dt - 1.75;
          rArmRx = -1.55;
          rArmRz = -0.25;
          thumbScale = 1.65;
          headRz = Math.sin(r * 7) * 0.14 * Math.max(0, 1 - r);
          posY = landingY + Math.sin(r * 5) * 0.08;
          eyeMat.color.setHex(0x34d399);
        }
      } else if (state === "thumbs_up") {
        posY = landingY + Math.abs(Math.sin(dt * 4)) * 0.22;
        rArmRx = -1.6;
        rArmRz = -0.2;
        thumbScale = 1.75;
        lArmRz = 0.45;
        headRz = -0.14;
        eyeL.scale.y = 0.22 + 0.78 * Math.abs(Math.sin(dt * 2));
        eyeMat.color.setHex(0x34d399);
      } else if (state === "spin_360") {
        rotY = (dt / 3.0) * Math.PI * 2;
        posY = landingY + 0.45 + Math.sin(dt * 4) * 0.2;
        lArmRz = 0.7;
        rArmRz = -0.7;
        flameOn = true;
      } else if (state === "backflip") {
        const p = Math.min(dt / 1.5, 1);
        if (p < 0.18) {
          sy = 0.74;
          sx = 1.22;
        } else if (p < 0.86) {
          const j = (p - 0.18) / 0.68;
          posY = landingY + Math.sin(j * Math.PI) * 3.1;
          rotX = -j * Math.PI * 2;
          flameOn = j < 0.45;
        } else {
          const l = (p - 0.86) / 0.14;
          sy = 0.8 + 0.2 * l;
          sx = 1.18 - 0.18 * l;
          rArmRx = -1.5;
          thumbScale = 1.55;
        }
      } else if (state === "jetpack_patrol") {
        // Swoop horizontally across the full screen width and land back on the button!
        const p = dt / 3.0;
        if (p < 0.35) {
          const q = p / 0.35;
          posX = THREE.MathUtils.lerp(landingX, leftEdge.x, q);
          posY = THREE.MathUtils.lerp(landingY, leftEdge.y, q) + Math.sin(q * Math.PI) * 1.1;
          rotZ = 0.32;
          rotY = -0.55;
        } else if (p < 0.7) {
          const q = (p - 0.35) / 0.35;
          posX = THREE.MathUtils.lerp(leftEdge.x, rightEdge.x, q);
          posY = THREE.MathUtils.lerp(leftEdge.y, rightEdge.y, q) + Math.sin(q * Math.PI) * 1.2;
          rotZ = -0.32;
          rotY = 0.55;
        } else {
          const q = (p - 0.7) / 0.3;
          posX = THREE.MathUtils.lerp(rightEdge.x, landingX, q * q);
          posY = THREE.MathUtils.lerp(rightEdge.y, landingY, q * q);
          rotZ = 0.28 * (1 - q);
          rotY = -0.25 * (1 - q);
        }
        flameOn = true;
        if (Math.random() < 0.55) spawnPuff(posX, posY - 0.1, -0.5);
      } else if (state === "happy_dance") {
        posY = landingY + Math.abs(Math.sin(dt * 8)) * 0.35;
        rotZ = Math.sin(dt * 4) * 0.2;
        lArmRx = Math.sin(dt * 8) * 1.0 - 0.5;
        rArmRx = -Math.sin(dt * 8) * 1.0 - 0.5;
        headRz = Math.cos(dt * 4) * 0.2;
      } else if (state === "wave_hello") {
        rArmRx = -2.45;
        rArmRz = -0.3 + Math.sin(dt * 12) * 0.5;
        headRz = 0.16;
        posY = landingY + Math.sin(dt * 3) * 0.1;
      } else if (state === "alert_scan") {
        headRy = Math.sin(dt * 6) * 0.7;
        headRx = -0.06;
        eyeMat.color.setHex(0xfbbf24);
        lArmRx = -0.35;
        rArmRx = -0.35;
      } else if (state === "proud_nod") {
        headRx = Math.sin(dt * 7) * 0.28;
        posY = landingY + Math.abs(Math.sin(dt * 3.5)) * 0.18;
        rArmRx = -1.45;
        thumbScale = 1.6;
        eyeMat.color.setHex(0x34d399);
      } else if (state === "sleepy_bonk") {
        if (dt < 1.5) {
          headRx = 0.38 + Math.sin(dt * 2) * 0.08;
          rotZ = 0.14;
          eyeL.scale.y = 0.2;
          eyeR.scale.y = 0.2;
        } else {
          const w2 = dt - 1.5;
          posY = landingY + Math.max(0, Math.sin(w2 * 6) * 0.55 * (1 - w2 / 1.5));
          eyeL.scale.y = 1.0;
          eyeR.scale.y = 1.0;
          lArmRz = 0.65;
          rArmRz = -0.65;
        }
      }

      if (state !== "thumbs_up" && state !== "sleepy_bonk") {
        eyeL.scale.y = 1.0;
        eyeR.scale.y = 1.0;
      }

      robot.position.set(posX, posY, 0);
      robot.rotation.set(rotX, rotY, rotZ);
      body.scale.set(sx, sy, sx);
      head.rotation.set(headRx, headRy, headRz);
      leftArm.rotation.set(lArmRx, 0, lArmRz);
      rightArm.rotation.set(rArmRx, 0, rArmRz);
      thumb.scale.setScalar(thumbScale);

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

  const current = ANIM_ORDER[animIndex];

  return (
    <>
      <div
        ref={mountRef}
        aria-hidden="true"
        className={`fixed inset-0 z-30 pointer-events-none transition-opacity duration-300 ${
          anchorVisible ? "opacity-100" : "opacity-0"
        }`}
      />
      <div className="mb-2 text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-[var(--surface)]/90 border border-[var(--border)] text-[var(--text-muted)] shadow-sm tabular-nums">
        {animIndex + 1}/10 · {current.label}
      </div>
    </>
  );
}
