<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import * as THREE from 'three';
  import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';

  export let planet: 'earth' | 'moon' | 'mars' = 'earth';
  export let markers: Array<{ lat: number; lon: number; label: string; color?: string }> = [];

  let container: HTMLDivElement;
  let scene: THREE.Scene;
  let camera: THREE.PerspectiveCamera;
  let renderer: THREE.WebGLRenderer;
  let controls: OrbitControls;
  let globeMesh: THREE.Mesh;
  let wireMesh: THREE.Mesh;
  let atmosphereMesh: THREE.Mesh;
  let markerGroup: THREE.Group;
  let animId: number;

  const PLANET_THEMES = {
    earth: {
      baseColor: 0x0b2545,
      wireColor: 0x38bdf8,
      glowColor: 0x0ea5e9,
      gridOpacity: 0.22,
    },
    moon: {
      baseColor: 0x374151,
      wireColor: 0x9ca3af,
      glowColor: 0xd1d5db,
      gridOpacity: 0.18,
    },
    mars: {
      baseColor: 0x451a10,
      wireColor: 0xf97316,
      glowColor: 0xea580c,
      gridOpacity: 0.25,
    },
  };

  function createProceduralTexture(p: 'earth' | 'moon' | 'mars'): THREE.CanvasTexture {
    const canvas = document.createElement('canvas');
    canvas.width = 512;
    canvas.height = 256;
    const ctx = canvas.getContext('2d')!;

    if (p === 'earth') {
      ctx.fillStyle = '#071930';
      ctx.fillRect(0, 0, 512, 256);
      // Continents stylized tactical patches
      ctx.fillStyle = '#0f3b5c';
      for (let i = 0; i < 45; i++) {
        ctx.beginPath();
        ctx.arc(
          (Math.sin(i * 12.3) * 0.5 + 0.5) * 512,
          (Math.cos(i * 7.1) * 0.4 + 0.5) * 256,
          12 + (i % 24),
          0,
          Math.PI * 2
        );
        ctx.fill();
      }
    } else if (p === 'moon') {
      ctx.fillStyle = '#1f2937';
      ctx.fillRect(0, 0, 512, 256);
      for (let i = 0; i < 90; i++) {
        ctx.strokeStyle = i % 2 === 0 ? '#4b5563' : '#111827';
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.arc(
          (Math.sin(i * 19.7) * 0.5 + 0.5) * 512,
          (Math.cos(i * 23.1) * 0.45 + 0.5) * 256,
          3 + (i % 14),
          0,
          Math.PI * 2
        );
        ctx.stroke();
      }
    } else {
      ctx.fillStyle = '#4a180d';
      ctx.fillRect(0, 0, 512, 256);
      ctx.fillStyle = '#7c2d12';
      for (let i = 0; i < 55; i++) {
        ctx.beginPath();
        ctx.arc(
          (Math.sin(i * 9.4) * 0.5 + 0.5) * 512,
          (Math.cos(i * 14.2) * 0.45 + 0.5) * 256,
          8 + (i % 18),
          0,
          Math.PI * 2
        );
        ctx.fill();
      }
    }

    // Tactical lat/lon grid lines
    ctx.strokeStyle = 'rgba(255,255,255,0.08)';
    ctx.lineWidth = 1;
    for (let x = 0; x < 512; x += 32) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, 256);
      ctx.stroke();
    }
    for (let y = 0; y < 256; y += 32) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(512, y);
      ctx.stroke();
    }

    const tex = new THREE.CanvasTexture(canvas);
    tex.needsUpdate = true;
    return tex;
  }

  function latLonToVector3(lat: number, lon: number, radius: number): THREE.Vector3 {
    const phi = (90 - lat) * (Math.PI / 180);
    const theta = (lon + 180) * (Math.PI / 180);
    const x = -(radius * Math.sin(phi) * Math.cos(theta));
    const z = radius * Math.sin(phi) * Math.sin(theta);
    const y = radius * Math.cos(phi);
    return new THREE.Vector3(x, y, z);
  }

  $: if (globeMesh && wireMesh && atmosphereMesh) {
    const theme = PLANET_THEMES[planet];
    (globeMesh.material as THREE.MeshPhongMaterial).map = createProceduralTexture(planet);
    (globeMesh.material as THREE.MeshPhongMaterial).needsUpdate = true;
    (wireMesh.material as THREE.MeshBasicMaterial).color.setHex(theme.wireColor);
    (wireMesh.material as THREE.MeshBasicMaterial).opacity = theme.gridOpacity;
    (atmosphereMesh.material as THREE.MeshBasicMaterial).color.setHex(theme.glowColor);
  }

  $: if (markerGroup) {
    while (markerGroup.children.length > 0) {
      markerGroup.remove(markerGroup.children[0]);
    }
    for (const m of markers) {
      const pos = latLonToVector3(m.lat, m.lon, 2.04);
      const pinGeo = new THREE.SphereGeometry(0.045, 16, 16);
      const pinMat = new THREE.MeshBasicMaterial({ color: m.color || '#22d3ee' });
      const pin = new THREE.Mesh(pinGeo, pinMat);
      pin.position.copy(pos);
      markerGroup.add(pin);

      // Ring pulse
      const ringGeo = new THREE.RingGeometry(0.06, 0.085, 24);
      const ringMat = new THREE.MeshBasicMaterial({
        color: m.color || '#22d3ee',
        side: THREE.DoubleSide,
        transparent: true,
        opacity: 0.75,
      });
      const ring = new THREE.Mesh(ringGeo, ringMat);
      ring.position.copy(pos);
      ring.lookAt(new THREE.Vector3(0, 0, 0));
      markerGroup.add(ring);
    }
  }

  onMount(() => {
    const width = container.clientWidth;
    const height = container.clientHeight;

    scene = new THREE.Scene();
    camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 1000);
    camera.position.z = 5.4;

    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    container.appendChild(renderer.domElement);

    controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.05;
    controls.minDistance = 2.8;
    controls.maxDistance = 12;

    // Starfield
    const starGeo = new THREE.BufferGeometry();
    const starPos = new Float32Array(1200 * 3);
    for (let i = 0; i < starPos.length; i++) {
      starPos[i] = (Math.random() - 0.5) * 80;
    }
    starGeo.setAttribute('position', new THREE.BufferAttribute(starPos, 3));
    const starMat = new THREE.PointsMaterial({ color: 0x94a3b8, size: 0.08 });
    scene.add(new THREE.Points(starGeo, starMat));

    // Lighting
    scene.add(new THREE.AmbientLight(0xffffff, 0.7));
    const dirLight = new THREE.DirectionalLight(0xffffff, 1.2);
    dirLight.position.set(5, 3, 5);
    scene.add(dirLight);

    // Primary Globe
    const geo = new THREE.SphereGeometry(2, 64, 64);
    const mat = new THREE.MeshPhongMaterial({
      map: createProceduralTexture(planet),
      shininess: 15,
    });
    globeMesh = new THREE.Mesh(geo, mat);
    scene.add(globeMesh);

    // Tactical Wireframe Overlay
    const wireGeo = new THREE.SphereGeometry(2.01, 24, 18);
    const wireMat = new THREE.MeshBasicMaterial({
      color: PLANET_THEMES[planet].wireColor,
      wireframe: true,
      transparent: true,
      opacity: PLANET_THEMES[planet].gridOpacity,
    });
    wireMesh = new THREE.Mesh(wireGeo, wireMat);
    scene.add(wireMesh);

    // Atmosphere Rim
    const atmoGeo = new THREE.SphereGeometry(2.12, 48, 48);
    const atmoMat = new THREE.MeshBasicMaterial({
      color: PLANET_THEMES[planet].glowColor,
      transparent: true,
      opacity: 0.08,
      side: THREE.BackSide,
    });
    atmosphereMesh = new THREE.Mesh(atmoGeo, atmoMat);
    scene.add(atmosphereMesh);

    markerGroup = new THREE.Group();
    globeMesh.add(markerGroup);

    const handleResize = () => {
      if (!container) return;
      const w = container.clientWidth;
      const h = container.clientHeight;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    window.addEventListener('resize', handleResize);

    const animate = () => {
      animId = requestAnimationFrame(animate);
      globeMesh.rotation.y += 0.0008;
      wireMesh.rotation.y += 0.0008;
      controls.update();
      renderer.render(scene, camera);
    };
    animate();

    return () => {
      window.removeEventListener('resize', handleResize);
    };
  });

  onDestroy(() => {
    if (animId) cancelAnimationFrame(animId);
    if (renderer) renderer.dispose();
  });
</script>

<div bind:this={container} class="w-full h-full cursor-grab active:cursor-grabbing"></div>
