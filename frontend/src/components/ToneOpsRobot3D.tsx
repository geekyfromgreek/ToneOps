"use client";

import { useEffect, useRef, useState } from "react";
import * as THREE from "three";

type AnimState =
  | "jetpack_crash"
  | "thumbs_up"
  | "spin_360"
  | "backflip"
  | "happy_dance"
  | "wave_hello"
  | "jetpack_hover"
  | "alert_scan"
  | "proud_nod"
  | "sleepy_bonk";

const ANIM_ORDER: { id: AnimState; label: string }[] = [
  { id: "jetpack_crash", label: "Jetpack crash landing" },
  { id: "thumbs_up", label: "Thumbs up!" },
  { id: "spin_360", label: "360° turntable" },
  { id: "backflip", label: "Rocket backflip" },
  { id: "happy_dance", label: "Victory dance" },
  { id: "wave_hello", label: "Wave hello" },
  { id: "jetpack_hover", label: "Jetpack hover" },
  { id: "alert_scan", label: "Bug scan" },
  { id: "proud_nod", label: "Fix verified" },
  { id: "sleepy_bonk", label: "Power nap hop" },
];

export function ToneOpsRobot3D() {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const [animIndex, setAnimIndex] = useState(0);
  const animIndexRef = useRef(0);
  const stateStartRef = useRef(0);

  useEffect(() => {
    const container = mountRef.current;
    if (!container) return;

    const W = container.clientWidth || 320;
    const H = container.clientHeight || 220;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(36, W / H, 0.1, 100);
    camera.position.set(0, 1.35, 6.4);
    camera.lookAt(0, 0.85, 0);

    const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(W, H);
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.15;
    container.appendChild(renderer.domElement);

    // Studio lighting
    const hemi = new THREE.HemisphereLight(0xf6f4ff, 0x3a2e68, 1.15);
    scene.add(hemi);
    const key = new THREE.DirectionalLight(0xffffff, 1.65);
    key.position.set(4, 7, 5);
    scene.add(key);
    const rim = new THREE.DirectionalLight(0x8c7ae6, 1.25);
    rim.position.set(-5, 3, -4);
    scene.add(rim);
    const fill = new THREE.DirectionalLight(0x7ee8fa, 0.65);
    fill.position.set(3, 1, -3);
    scene.add(fill);

    // Materials (PBR game-model look)
    const ceramicMat = new THREE.MeshStandardMaterial({
      color: 0xf4f3fa,
      roughness: 0.24,
      metalness: 0.08,
    });
    const accentMat = new THREE.MeshStandardMaterial({
      color: 0x6750b9,
      roughness: 0.3,
      metalness: 0.25,
    });
    const darkMetalMat = new THREE.MeshStandardMaterial({
      color: 0x201f2b,
      roughness: 0.38,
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
      opacity: 0.92,
    });
    const flameInnerMat = new THREE.MeshBasicMaterial({
      color: 0xfff0a6,
      transparent: true,
      opacity: 0.95,
    });

    // Root robot rig
    const robot = new THREE.Group();
    scene.add(robot);

    // Shadow disc on floor
    const shadowGeo = new THREE.CircleGeometry(0.95, 32);
    const shadowMat = new THREE.MeshBasicMaterial({
      color: 0x2a2346,
      transparent: true,
      opacity: 0.16,
      depthWrite: false,
    });
    const shadowDisc = new THREE.Mesh(shadowGeo, shadowMat);
    shadowDisc.rotation.x = -Math.PI / 2;
    shadowDisc.position.y = -0.02;
    scene.add(shadowDisc);

    // Body group (for squash/stretch)
    const body = new THREE.Group();
    robot.add(body);

    // Legs
    const legGeo = new THREE.CapsuleGeometry(0.16, 0.34, 8, 16);
    const footGeo = new THREE.BoxGeometry(0.32, 0.14, 0.44);
    const leftLeg = new THREE.Mesh(legGeo, ceramicMat);
    leftLeg.position.set(-0.26, 0.42, 0);
    body.add(leftLeg);
    const rightLeg = new THREE.Mesh(legGeo, ceramicMat);
    rightLeg.position.set(0.26, 0.42, 0);
    body.add(rightLeg);

    const leftFoot = new THREE.Mesh(footGeo, accentMat);
    leftFoot.position.set(-0.26, 0.1, 0.08);
    body.add(leftFoot);
    const rightFoot = new THREE.Mesh(footGeo, accentMat);
    rightFoot.position.set(0.26, 0.1, 0.08);
    body.add(rightFoot);

    // Torso
    const torsoGeo = new THREE.CapsuleGeometry(0.52, 0.45, 12, 24);
    const torso = new THREE.Mesh(torsoGeo, ceramicMat);
    torso.position.y = 1.02;
    body.add(torso);

    // Chest badge
    const chestGeo = new THREE.CylinderGeometry(0.24, 0.24, 0.08, 24);
    const chest = new THREE.Mesh(chestGeo, accentMat);
    chest.rotation.x = Math.PI / 2;
    chest.position.set(0, 1.08, 0.49);
    body.add(chest);

    // Rocket Jetpack on back
    const jetpack = new THREE.Group();
    jetpack.position.set(0, 1.04, -0.56);
    body.add(jetpack);

    const tankGeo = new THREE.CapsuleGeometry(0.17, 0.48, 8, 16);
    const tankL = new THREE.Mesh(tankGeo, darkMetalMat);
    tankL.position.set(-0.2, 0, 0);
    jetpack.add(tankL);
    const tankR = new THREE.Mesh(tankGeo, darkMetalMat);
    tankR.position.set(0.2, 0, 0);
    jetpack.add(tankR);

    const bandGeo = new THREE.CylinderGeometry(0.185, 0.185, 0.12, 16);
    const bandL = new THREE.Mesh(bandGeo, accentMat);
    bandL.position.set(-0.2, 0.1, 0);
    jetpack.add(bandL);
    const bandR = new THREE.Mesh(bandGeo, accentMat);
    bandR.position.set(0.2, 0.1, 0);
    jetpack.add(bandR);

    const nozzleGeo = new THREE.ConeGeometry(0.12, 0.22, 16);
    const nozL = new THREE.Mesh(nozzleGeo, darkMetalMat);
    nozL.position.set(-0.2, -0.36, 0);
    jetpack.add(nozL);
    const nozR = new THREE.Mesh(nozzleGeo, darkMetalMat);
    nozR.position.set(0.2, -0.36, 0);
    jetpack.add(nozR);

    // Flame cones
    const flameGeo = new THREE.ConeGeometry(0.13, 0.65, 12);
    const flameInnerGeo = new THREE.ConeGeometry(0.07, 0.42, 10);
    const flameL = new THREE.Group();
    flameL.position.set(-0.2, -0.76, 0);
    const flOuterL = new THREE.Mesh(flameGeo, flameMat);
    flOuterL.rotation.x = Math.PI;
    const flInnerL = new THREE.Mesh(flameInnerGeo, flameInnerMat);
    flInnerL.rotation.x = Math.PI;
    flInnerL.position.y = 0.08;
    flameL.add(flOuterL, flInnerL);
    jetpack.add(flameL);

    const flameR = new THREE.Group();
    flameR.position.set(0.2, -0.76, 0);
    const flOuterR = new THREE.Mesh(flameGeo, flameMat);
    flOuterR.rotation.x = Math.PI;
    const flInnerR = new THREE.Mesh(flameInnerGeo, flameInnerMat);
    flInnerR.rotation.x = Math.PI;
    flInnerR.position.y = 0.08;
    flameR.add(flOuterR, flInnerR);
    jetpack.add(flameR);

    // Head group
    const head = new THREE.Group();
    head.position.set(0, 1.92, 0);
    body.add(head);

    const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.22, 0.2, 16), darkMetalMat);
    neck.position.y = -0.44;
    head.add(neck);

    const helmet = new THREE.Mesh(new THREE.SphereGeometry(0.56, 28, 24), ceramicMat);
    helmet.scale.set(1.14, 0.94, 0.96);
    head.add(helmet);

    const visor = new THREE.Mesh(new THREE.SphereGeometry(0.49, 24, 20), visorMat);
    visor.scale.set(1.06, 0.72, 0.45);
    visor.position.set(0, 0.0, 0.37);
    head.add(visor);

    // Eyes & smile
    const eyeGeo = new THREE.CapsuleGeometry(0.068, 0.06, 6, 12);
    const eyeL = new THREE.Mesh(eyeGeo, eyeMat);
    eyeL.position.set(-0.2, 0.05, 0.565);
    head.add(eyeL);
    const eyeR = new THREE.Mesh(eyeGeo, eyeMat);
    eyeR.position.set(0.2, 0.05, 0.565);
    head.add(eyeR);

    const smileGeo = new THREE.TorusGeometry(0.11, 0.025, 8, 18, Math.PI);
    const smile = new THREE.Mesh(smileGeo, eyeMat);
    smile.rotation.z = Math.PI;
    smile.position.set(0, -0.07, 0.565);
    head.add(smile);

    // Ear-cup headphones + mic boom
    const cupGeo = new THREE.CylinderGeometry(0.22, 0.22, 0.14, 20);
    const cupL = new THREE.Mesh(cupGeo, accentMat);
    cupL.rotation.z = Math.PI / 2;
    cupL.position.set(-0.66, 0, 0);
    head.add(cupL);
    const cupR = new THREE.Mesh(cupGeo, accentMat);
    cupR.rotation.z = Math.PI / 2;
    cupR.position.set(0.66, 0, 0);
    head.add(cupR);

    const micBoom = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.45, 8), accentMat);
    micBoom.rotation.set(0.6, 0, -1.0);
    micBoom.position.set(0.45, -0.22, 0.32);
    head.add(micBoom);
    const micTip = new THREE.Mesh(new THREE.SphereGeometry(0.055, 12, 12), darkMetalMat);
    micTip.position.set(0.25, -0.28, 0.48);
    head.add(micTip);

    // Antenna bobble
    const ant = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.26, 8), darkMetalMat);
    ant.position.set(0, 0.62, 0);
    head.add(ant);
    const antTip = new THREE.Mesh(new THREE.SphereGeometry(0.075, 12, 12), eyeMat);
    antTip.position.set(0, 0.78, 0);
    head.add(antTip);

    // Left arm
    const leftArm = new THREE.Group();
    leftArm.position.set(-0.66, 1.24, 0);
    body.add(leftArm);
    const armGeo = new THREE.CapsuleGeometry(0.13, 0.42, 8, 16);
    const lArmMesh = new THREE.Mesh(armGeo, ceramicMat);
    lArmMesh.position.y = -0.22;
    leftArm.add(lArmMesh);
    const lShoulder = new THREE.Mesh(new THREE.SphereGeometry(0.17, 14, 14), accentMat);
    leftArm.add(lShoulder);
    const lHand = new THREE.Mesh(new THREE.SphereGeometry(0.14, 14, 14), darkMetalMat);
    lHand.position.y = -0.5;
    leftArm.add(lHand);

    // Right arm with articulated thumb for THUMBS UP!
    const rightArm = new THREE.Group();
    rightArm.position.set(0.66, 1.24, 0);
    body.add(rightArm);
    const rArmMesh = new THREE.Mesh(armGeo, ceramicMat);
    rArmMesh.position.y = -0.22;
    rightArm.add(rArmMesh);
    const rShoulder = new THREE.Mesh(new THREE.SphereGeometry(0.17, 14, 14), accentMat);
    rightArm.add(rShoulder);
    const rFist = new THREE.Mesh(new THREE.SphereGeometry(0.145, 14, 14), ceramicMat);
    rFist.position.y = -0.5;
    rightArm.add(rFist);
    const thumb = new THREE.Mesh(new THREE.CapsuleGeometry(0.048, 0.14, 6, 10), accentMat);
    thumb.position.set(0.09, -0.44, 0.08);
    thumb.rotation.z = -0.2;
    rightArm.add(thumb);

    // Smoke / crash dust particles
    const puffs: { mesh: THREE.Mesh; vx: number; vy: number; vz: number; life: number }[] = [];
    const puffGeo = new THREE.SphereGeometry(0.16, 10, 10);
    const spawnPuff = (x: number, y: number, z: number, color = 0xe6e3f5) => {
      const mat = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.72 });
      const mesh = new THREE.Mesh(puffGeo, mat);
      mesh.position.set(x, y, z);
      scene.add(mesh);
      puffs.push({
        mesh,
        vx: (Math.random() - 0.5) * 1.8,
        vy: Math.random() * 1.2 + 0.4,
        vz: (Math.random() - 0.5) * 1.4,
        life: 1.0,
      });
    };

    // Real-time pointer look offset
    let targetLookX = 0;
    let targetLookY = 0;
    const onPointerMove = (e: PointerEvent) => {
      const rect = container.getBoundingClientRect();
      targetLookX = ((e.clientX - rect.left) / rect.width - 0.5) * 2;
      targetLookY = ((e.clientY - rect.top) / rect.height - 0.5) * 2;
    };
    window.addEventListener("pointermove", onPointerMove);

    // Auto-cycle 10 unique animations every 3.0 seconds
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

      // Reset neutral pose smoothly
      let posX = 0;
      let posY = 0;
      let rotX = 0;
      let rotY = targetLookX * 0.28;
      let rotZ = 0;
      let sx = 1;
      let sy = 1;
      let headRx = targetLookY * 0.16;
      let headRy = targetLookX * 0.35;
      let headRz = 0;
      let lArmRx = 0;
      let lArmRz = 0.22;
      let rArmRx = 0;
      let rArmRz = -0.22;
      let thumbScale = 0.01;
      let flameOn = false;
      eyeMat.color.setHex(0x9ef0ff);

      if (state === "jetpack_crash") {
        if (dt < 0.85) {
          // Fly in diagonally from top-right corner with rocket firing!
          const p = dt / 0.85;
          posX = THREE.MathUtils.lerp(4.4, 0.0, p * p);
          posY = THREE.MathUtils.lerp(3.2, 0.0, p * p);
          rotZ = THREE.MathUtils.lerp(0.65, -0.35, p);
          flameOn = true;
          crashPuffed = false;
          if (Math.random() < 0.6) spawnPuff(robot.position.x + 0.35, robot.position.y + 0.3, -0.6, 0xfff0c2);
        } else if (dt < 1.35) {
          // Funny crash bounce + squash + dust cloud!
          const b = (dt - 0.85) / 0.5;
          if (!crashPuffed) {
            crashPuffed = true;
            for (let k = 0; k < 10; k++) spawnPuff((Math.random() - 0.5) * 0.8, 0.15, (Math.random() - 0.5) * 0.6);
          }
          posY = Math.abs(Math.sin(b * Math.PI * 2)) * 0.52 * (1 - b);
          rotZ = Math.sin(b * Math.PI * 3) * 0.38 * (1 - b);
          sy = b < 0.22 ? 0.78 : 1.0 + Math.sin(b * Math.PI * 2) * 0.14 * (1 - b);
          sx = 2 - sy;
          eyeMat.color.setHex(0xfbbf24);
        } else {
          // Shake it off & show proud thumbs up!
          const r = dt - 1.35;
          rArmRx = -1.45;
          rArmRz = -0.3;
          thumbScale = 1.35;
          headRz = Math.sin(r * 6) * 0.12 * Math.max(0, 1 - r);
          posY = Math.sin(r * 5) * 0.06;
          eyeMat.color.setHex(0x34d399);
        }
      } else if (state === "thumbs_up") {
        posY = Math.abs(Math.sin(dt * 4)) * 0.14;
        rArmRx = -1.55;
        rArmRz = -0.22;
        thumbScale = 1.5;
        lArmRz = 0.4;
        headRz = -0.12;
        eyeL.scale.y = 0.25 + 0.75 * Math.abs(Math.sin(dt * 2));
        eyeMat.color.setHex(0x34d399);
      } else if (state === "spin_360") {
        rotY = (dt / 3.0) * Math.PI * 2;
        posY = Math.sin(dt * 4) * 0.12;
        lArmRz = 0.65;
        rArmRz = -0.65;
        flameOn = dt > 0.6 && dt < 2.2;
      } else if (state === "backflip") {
        const p = Math.min(dt / 1.4, 1);
        if (p < 0.18) {
          sy = 0.78;
          sx = 1.18;
        } else if (p < 0.86) {
          const j = (p - 0.18) / 0.68;
          posY = Math.sin(j * Math.PI) * 1.95;
          rotX = -j * Math.PI * 2;
          flameOn = j < 0.4;
        } else {
          const l = (p - 0.86) / 0.14;
          sy = 0.84 + 0.16 * l;
          sx = 1.14 - 0.14 * l;
          rArmRx = -1.45;
          thumbScale = 1.3;
        }
      } else if (state === "happy_dance") {
        posY = Math.abs(Math.sin(dt * 8)) * 0.22;
        rotZ = Math.sin(dt * 4) * 0.16;
        lArmRx = Math.sin(dt * 8) * 0.9 - 0.5;
        rArmRx = -Math.sin(dt * 8) * 0.9 - 0.5;
        headRz = Math.cos(dt * 4) * 0.18;
      } else if (state === "wave_hello") {
        rArmRx = -2.4;
        rArmRz = -0.35 + Math.sin(dt * 12) * 0.45;
        headRz = 0.14;
        posY = Math.sin(dt * 3) * 0.08;
      } else if (state === "jetpack_hover") {
        flameOn = true;
        posY = 0.55 + Math.sin(dt * 5) * 0.22;
        rotZ = Math.sin(dt * 2.5) * 0.12;
        lArmRz = 0.48;
        rArmRz = -0.48;
        if (Math.random() < 0.35) spawnPuff((Math.random() - 0.5) * 0.5, posY + 0.2, -0.65);
      } else if (state === "alert_scan") {
        headRy = Math.sin(dt * 6) * 0.65;
        headRx = -0.06;
        eyeMat.color.setHex(0xfbbf24);
        rotZ = Math.sin(dt * 6) * 0.06;
        lArmRx = -0.3;
        rArmRx = -0.3;
      } else if (state === "proud_nod") {
        headRx = Math.sin(dt * 7) * 0.26;
        posY = Math.abs(Math.sin(dt * 3.5)) * 0.12;
        rArmRx = -1.4;
        thumbScale = 1.4;
        eyeMat.color.setHex(0x34d399);
      } else if (state === "sleepy_bonk") {
        if (dt < 1.5) {
          headRx = 0.35 + Math.sin(dt * 2) * 0.08;
          rotZ = 0.12;
          eyeL.scale.y = 0.2;
          eyeR.scale.y = 0.2;
        } else {
          const w = dt - 1.5;
          posY = Math.max(0, Math.sin(w * 6) * 0.35 * (1 - w / 1.5));
          eyeL.scale.y = 1.0;
          eyeR.scale.y = 1.0;
          lArmRz = 0.6;
          rArmRz = -0.6;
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

      // Floor shadow responds to height!
      const shScale = Math.max(0.45, 1.0 - posY * 0.22);
      shadowDisc.scale.set(shScale, shScale, 1);
      shadowMat.opacity = Math.max(0.05, 0.18 - posY * 0.04);

      // Flame flicker
      flameL.visible = flameOn;
      flameR.visible = flameOn;
      if (flameOn) {
        const flick = 0.8 + Math.random() * 0.55;
        flameL.scale.set(1, flick, 1);
        flameR.scale.set(1, 0.8 + Math.random() * 0.55, 1);
      }

      // Update smoke puffs
      for (let i = puffs.length - 1; i >= 0; i--) {
        const p = puffs[i];
        p.life -= 0.028;
        p.mesh.position.x += p.vx * 0.016;
        p.mesh.position.y += p.vy * 0.016;
        p.mesh.position.z += p.vz * 0.016;
        p.mesh.scale.setScalar(1.0 + (1.0 - p.life) * 1.8);
        (p.mesh.material as THREE.MeshBasicMaterial).opacity = Math.max(0, p.life * 0.65);
        if (p.life <= 0) {
          scene.remove(p.mesh);
          (p.mesh.material as THREE.Material).dispose();
          puffs.splice(i, 1);
        }
      }

      renderer.render(scene, camera);
    };
    animate();

    const onResize = () => {
      if (!container) return;
      const nw = container.clientWidth || 320;
      const nh = container.clientHeight || 220;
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
  }, []);

  const current = ANIM_ORDER[animIndex];

  return (
    <div className="relative flex flex-col items-center">
      <div
        ref={mountRef}
        aria-label="Interactive 3D ToneOps robot mascot with jetpack and 10 physics animations"
        className="w-[290px] sm:w-[340px] h-[190px] sm:h-[215px] -mb-5 pointer-events-none select-none"
      />
      <div className="mb-1 text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-[var(--surface)]/85 border border-[var(--border)] text-[var(--text-muted)] shadow-sm tabular-nums">
        {animIndex + 1}/10 · {current.label}
      </div>
    </div>
  );
}
