import * as THREE from "./vendor/three.module.min.js";

const VALID_STATES = new Set(["idle", "speaking", "thinking", "complete"]);
const DEFAULT_COLORS = ["#28745e", "#bd5b4f", "#3978a2", "#8664a0", "#b1842f", "#3f7e83"];
const CAMERA_TARGET = new THREE.Vector3(0, 1.25, 0);
const DEFAULT_CAMERA_DISTANCE = 14.64;
const DEFAULT_CAMERA_PITCH = 0.534;
const STATE_LABELS = {
  idle: "等待发言",
  speaking: "正在发言",
  thinking: "正在思考",
  complete: "已完成",
};

const runtime = {
  root: null,
  canvasHost: null,
  subtitleLayer: null,
  fallback: null,
  fallbackAgents: null,
  phaseTitle: null,
  phaseDetail: null,
  scene: null,
  table: null,
  camera: null,
  renderer: null,
  agents: new Map(),
  frameId: 0,
  observer: null,
  startedAt: 0,
  webgl: false,
  reducedMotion: false,
  projected: new THREE.Vector3(),
  dataRings: [],
  pulses: [],
  scoreboard: null,
  scoreRound: null,
  scoreProposal: null,
  scorePlan: null,
  scoreMetrics: null,
  scoreboardTimer: 0,
  evaluationTimer: 0,
  evaluationReadyAt: 0,
  phaseMode: "idle",
  cameraYaw: 0,
  cameraPitch: DEFAULT_CAMERA_PITCH,
  cameraZoom: 1,
  cameraBaseDistance: DEFAULT_CAMERA_DISTANCE,
  orbitHandlers: null,
  pointerId: null,
  pointerX: 0,
  pointerY: 0,
};

function material(color, options = {}) {
  return new THREE.MeshStandardMaterial({
    color,
    roughness: options.roughness ?? 0.55,
    metalness: options.metalness ?? 0.08,
    transparent: options.transparent ?? false,
    opacity: options.opacity ?? 1,
  });
}

function physicalMaterial(color, options = {}) {
  return new THREE.MeshPhysicalMaterial({
    color,
    roughness: options.roughness ?? 0.24,
    metalness: options.metalness ?? 0.42,
    transparent: options.transparent ?? false,
    opacity: options.opacity ?? 1,
    transmission: options.transmission ?? 0,
    thickness: options.thickness ?? 0.4,
    clearcoat: options.clearcoat ?? 0.7,
    clearcoatRoughness: options.clearcoatRoughness ?? 0.18,
    emissive: options.emissive ?? 0x000000,
    emissiveIntensity: options.emissiveIntensity ?? 0,
  });
}

function shadowed(mesh) {
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

function addMesh(parent, geometry, surface, position, name) {
  const mesh = shadowed(new THREE.Mesh(geometry, surface));
  mesh.position.set(...position);
  mesh.name = name;
  parent.add(mesh);
  return mesh;
}

function disposeObject(object) {
  if (!object) return;
  object.traverse((child) => {
    child.geometry?.dispose();
    const materials = Array.isArray(child.material) ? child.material : [child.material];
    materials.filter(Boolean).forEach((item) => {
      item.map?.dispose();
      item.dispose();
    });
  });
  object.removeFromParent();
}

function buildEnvironment() {
  runtime.scene = new THREE.Scene();
  runtime.scene.background = new THREE.Color(0xf2f6f7);
  runtime.scene.fog = new THREE.Fog(0xf2f6f7, 15, 27);

  runtime.camera = new THREE.PerspectiveCamera(34, 1, 0.1, 60);
  updateCameraPose();

  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.domElement.className = "roundtable-canvas";
  runtime.canvasHost.replaceChildren(renderer.domElement);
  runtime.renderer = renderer;

  const hemisphere = new THREE.HemisphereLight(0xf8fbff, 0x6e7779, 2.1);
  runtime.scene.add(hemisphere);
  const key = new THREE.DirectionalLight(0xfff5df, 4.2);
  key.position.set(-4.5, 10, 7);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.camera.left = -9;
  key.shadow.camera.right = 9;
  key.shadow.camera.top = 8;
  key.shadow.camera.bottom = -8;
  runtime.scene.add(key);

  const ground = new THREE.Mesh(
    new THREE.PlaneGeometry(25, 19),
    material(0xe8edef, { roughness: 0.94 }),
  );
  ground.rotation.x = -Math.PI / 2;
  ground.receiveShadow = true;
  ground.name = "ground";
  runtime.scene.add(ground);
  const grid = new THREE.GridHelper(22, 32, 0x8fc9c2, 0xcbd8dc);
  grid.position.y = 0.012;
  grid.material.transparent = true;
  grid.material.opacity = 0.28;
  runtime.scene.add(grid);

  const table = new THREE.Group();
  table.name = "elliptical-roundtable";
  const rim = addMesh(
    table,
    new THREE.CylinderGeometry(3.28, 3.28, 0.18, 72),
    physicalMaterial(0xb9c8cd, { roughness: 0.16, metalness: 0.9, clearcoat: 1 }),
    [0, 1.82, 0],
    "metallic-rim",
  );
  rim.scale.z = 0.64;
  const tabletop = addMesh(
    table,
    new THREE.CylinderGeometry(3.12, 3.12, 0.22, 72),
    physicalMaterial(0xa8ddd5, { roughness: 0.12, metalness: 0.18, transparent: true, opacity: 0.78, transmission: 0.16, clearcoat: 1 }),
    [0, 1.93, 0],
    "tabletop",
  );
  tabletop.scale.z = 0.64;
  const tableBody = addMesh(
    table,
    new THREE.CylinderGeometry(1.35, 1.62, 1.52, 48),
    physicalMaterial(0xd5e0e3, { roughness: 0.28, metalness: 0.56 }),
    [0, 0.82, 0],
    "table-body",
  );
  tableBody.scale.z = 0.7;

  const lowerDeck = addMesh(
    table,
    new THREE.CylinderGeometry(2.55, 2.7, 0.12, 72),
    physicalMaterial(0x48646c, { roughness: 0.22, metalness: 0.72 }),
    [0, 1.68, 0],
    "lower-data-deck",
  );
  lowerDeck.scale.z = 0.64;

  const core = addMesh(
    table,
    new THREE.CylinderGeometry(0.56, 0.68, 0.34, 48),
    physicalMaterial(0xb8f3e7, {
      roughness: 0.08,
      metalness: 0.2,
      transparent: true,
      opacity: 0.88,
      transmission: 0.18,
      emissive: 0x2ab795,
      emissiveIntensity: 0.5,
    }),
    [0, 2.13, 0],
    "consensus-core",
  );
  core.scale.z = 0.72;

  [0.86, 1.22, 2.82].forEach((radius, index) => {
    const ring = new THREE.Mesh(
      new THREE.TorusGeometry(radius, index === 2 ? 0.026 : 0.038, 12, 96),
      new THREE.MeshBasicMaterial({
        color: [0x2bb798, 0x438ec2, 0xd4a543][index],
        transparent: true,
        opacity: index === 2 ? 0.42 : 0.72,
      }),
    );
    ring.name = "data-ring";
    ring.rotation.x = Math.PI / 2;
    ring.scale.z = 0.64;
    ring.position.y = 2.34 + index * 0.035;
    table.add(ring);
    runtime.dataRings.push(ring);
  });
  runtime.scene.add(table);
  runtime.table = table;
}

function createSubtitle(agent) {
  const subtitle = document.createElement("section");
  subtitle.className = "roundtable-subtitle roundtable-subtitle-lane";
  subtitle.dataset.agentId = agent.id;
  subtitle.dataset.state = "idle";
  subtitle.style.setProperty("--agent-color", agent.color);

  const heading = document.createElement("div");
  heading.className = "roundtable-subtitle__heading";
  const name = document.createElement("strong");
  name.textContent = `${agent.name} Agent`;
  const status = document.createElement("span");
  status.className = "roundtable-subtitle__status";
  status.textContent = STATE_LABELS.idle;
  heading.append(name, status);

  const explanation = document.createElement("p");
  explanation.className = "roundtable-subtitle__explanation";
  const plan = document.createElement("p");
  plan.className = "roundtable-subtitle__plan";
  const body = document.createElement("div");
  body.className = "roundtable-subtitle__body";
  body.append(explanation, plan);
  const scores = document.createElement("div");
  scores.className = "roundtable-subtitle__scores";
  subtitle.append(heading, body, scores);
  runtime.subtitleLayer.appendChild(subtitle);
  return { subtitle, status, body, explanation, plan, scores };
}

function agentAngle(index, count) {
  if (count === 1) return -Math.PI / 2;
  return -Math.PI / 2 + (Math.PI * 2 * index) / count;
}

function buildAgent(agent, index, count) {
  const angle = agentAngle(index, count);
  const x = Math.cos(angle) * 4.15;
  const z = Math.sin(angle) * 2.85;
  const root = new THREE.Group();
  root.name = `agent-${agent.id}`;
  root.position.set(x, 0, z);
  root.lookAt(0, 0, 0);

  const seat = new THREE.Group();
  seat.name = "seat";
  addMesh(seat, new THREE.BoxGeometry(1.04, 0.24, 0.88), material(0x68747a, { roughness: 0.76 }), [0, 0.52, -0.1], "seat-cushion");
  addMesh(seat, new THREE.BoxGeometry(1.04, 1.05, 0.18), material(0x566168, { roughness: 0.72 }), [0, 1.0, -0.48], "seat-back");
  root.add(seat);

  const body = new THREE.Group();
  body.name = "body";
  const torso = addMesh(
    body,
    new THREE.CylinderGeometry(0.4, 0.52, 1.18, 24),
    physicalMaterial(0xe9f0f2, { roughness: 0.24, metalness: 0.5, clearcoat: 0.9 }),
    [0, 1.47, 0.02],
    "torso",
  );
  torso.scale.z = 0.72;
  addMesh(body, new THREE.SphereGeometry(0.4, 20, 14), physicalMaterial(0xf4f8f9, { roughness: 0.18, metalness: 0.42 }), [0, 2.38, 0], "agent-head");
  addMesh(body, new THREE.BoxGeometry(0.54, 0.16, 0.09), physicalMaterial(0x183b46, { roughness: 0.1, metalness: 0.76, emissive: 0x2aa990, emissiveIntensity: 0.18 }), [0, 2.41, 0.35], "agent-visor");
  addMesh(body, new THREE.BoxGeometry(0.46, 0.34, 0.08), physicalMaterial(agent.color, { roughness: 0.18, metalness: 0.62, emissive: agent.color, emissiveIntensity: 0.2 }), [0, 1.55, 0.38], "identity-core");
  const leftArm = addMesh(body, new THREE.CylinderGeometry(0.11, 0.13, 0.86, 16), physicalMaterial(0xcbd8dc, { roughness: 0.28, metalness: 0.48 }), [-0.51, 1.48, 0.05], "left-arm");
  const rightArm = addMesh(body, new THREE.CylinderGeometry(0.11, 0.13, 0.86, 16), physicalMaterial(0xcbd8dc, { roughness: 0.28, metalness: 0.48 }), [0.51, 1.48, 0.05], "right-arm");
  leftArm.rotation.z = -0.16;
  rightArm.rotation.z = 0.16;
  root.add(body);

  const haloMaterial = new THREE.MeshBasicMaterial({ color: agent.color, transparent: true, opacity: 0.22 });
  const halo = new THREE.Mesh(new THREE.TorusGeometry(0.78, 0.045, 12, 48), haloMaterial);
  halo.name = "halo";
  halo.rotation.x = -Math.PI / 2;
  halo.position.y = 0.04;
  root.add(halo);

  const marker = addMesh(
    root,
    new THREE.CylinderGeometry(0.16, 0.16, 0.055, 24),
    material(agent.color, { roughness: 0.28, metalness: 0.45 }),
    [0, 2.08, 1.28],
    "table-marker",
  );
  marker.castShadow = false;

  const anchor = new THREE.Object3D();
  anchor.name = "subtitle-anchor";
  anchor.position.set(0, 3.08, 0);
  root.add(anchor);
  runtime.scene.add(root);

  return { root, body, halo, anchor, angle, basePosition: root.position.clone() };
}

function renderFallback() {
  runtime.webgl = false;
  runtime.canvasHost.classList.add("hidden");
  runtime.fallback.classList.add("is-active");
}

function buildFallbackAgent(agent, index, count) {
  const angle = agentAngle(index, count);
  const figure = document.createElement("div");
  figure.className = "roundtable-fallback__agent";
  figure.dataset.agentId = agent.id;
  figure.dataset.state = "idle";
  figure.style.setProperty("--agent-color", agent.color);
  figure.style.left = `${50 + Math.cos(angle) * 39}%`;
  figure.style.top = `${50 + Math.sin(angle) * 36}%`;
  figure.innerHTML = '<span class="roundtable-fallback__halo"></span><span class="roundtable-fallback__seat"></span><span class="roundtable-fallback__agent-body"></span><span class="roundtable-fallback__agent-head"></span>';
  runtime.fallbackAgents.appendChild(figure);
  return { fallbackElement: figure, angle };
}

function resizeScene() {
  if (!runtime.root) return;
  const rect = runtime.root.getBoundingClientRect();
  const width = Math.max(1, Math.round(rect.width));
  const height = Math.max(1, Math.round(rect.height));
  if (runtime.renderer && runtime.camera) {
    runtime.renderer.setSize(width, height, false);
    runtime.camera.aspect = width / height;
    fitCameraToStage(width, height);
    runtime.camera.updateProjectionMatrix();
  }
  projectSubtitles();
}

function updateCameraPose() {
  if (!runtime.camera) return;
  const distance = runtime.cameraBaseDistance * runtime.cameraZoom;
  const horizontal = Math.cos(runtime.cameraPitch) * distance;
  runtime.camera.position.set(
    CAMERA_TARGET.x + Math.sin(runtime.cameraYaw) * horizontal,
    CAMERA_TARGET.y + Math.sin(runtime.cameraPitch) * distance,
    CAMERA_TARGET.z + Math.cos(runtime.cameraYaw) * horizontal,
  );
  runtime.camera.lookAt(CAMERA_TARGET);
}

function fitCameraToStage(width, height) {
  const aspect = width / Math.max(1, height);
  const narrowScale = Math.max(1, 1.42 / Math.max(0.58, aspect));
  const crowdScale = Math.max(1, Math.min(1.3, Math.sqrt(Math.max(1, runtime.agents.size) / 6)));
  runtime.cameraBaseDistance = DEFAULT_CAMERA_DISTANCE * narrowScale * crowdScale;
  updateCameraPose();
}

function detachOrbitControls() {
  const canvas = runtime.renderer?.domElement;
  const handlers = runtime.orbitHandlers;
  if (!canvas || !handlers) return;
  canvas.removeEventListener("pointerdown", handlers.pointerdown);
  canvas.removeEventListener("pointermove", handlers.pointermove);
  canvas.removeEventListener("pointerup", handlers.pointerup);
  canvas.removeEventListener("pointercancel", handlers.pointerup);
  canvas.removeEventListener("wheel", handlers.wheel);
  runtime.orbitHandlers = null;
  runtime.pointerId = null;
}

function attachOrbitControls() {
  const canvas = runtime.renderer?.domElement;
  if (!canvas) return;
  detachOrbitControls();
  const pointerdown = (event) => {
    if (event.button !== 0) return;
    runtime.pointerId = event.pointerId;
    runtime.pointerX = event.clientX;
    runtime.pointerY = event.clientY;
    canvas.setPointerCapture?.(event.pointerId);
    canvas.classList.add("is-dragging");
  };
  const pointermove = (event) => {
    if (event.pointerId !== runtime.pointerId) return;
    const deltaX = event.clientX - runtime.pointerX;
    const deltaY = event.clientY - runtime.pointerY;
    runtime.pointerX = event.clientX;
    runtime.pointerY = event.clientY;
    runtime.cameraYaw -= deltaX * 0.007;
    runtime.cameraPitch = THREE.MathUtils.clamp(runtime.cameraPitch + deltaY * 0.005, 0.24, 1.02);
    updateCameraPose();
    projectSubtitles();
  };
  const pointerup = (event) => {
    if (event.pointerId !== runtime.pointerId) return;
    runtime.pointerId = null;
    canvas.releasePointerCapture?.(event.pointerId);
    canvas.classList.remove("is-dragging");
  };
  const wheel = (event) => {
    event.preventDefault();
    runtime.cameraZoom = THREE.MathUtils.clamp(runtime.cameraZoom * Math.exp(event.deltaY * 0.001), 0.72, 1.65);
    updateCameraPose();
    projectSubtitles();
  };
  runtime.orbitHandlers = { pointerdown, pointermove, pointerup, wheel };
  canvas.addEventListener("pointerdown", pointerdown);
  canvas.addEventListener("pointermove", pointermove);
  canvas.addEventListener("pointerup", pointerup);
  canvas.addEventListener("pointercancel", pointerup);
  canvas.addEventListener("wheel", wheel, { passive: false });
}

function parseSpeech(speech) {
  const normalized = speech.replace(/^\s*(?:【解释】|解释[：:])\s*/, "");
  const parts = normalized.split(/(?:【方案】|\n\s*方案[：:])\s*/);
  return {
    explanation: parts[0] || "",
    plan: parts.length > 1 ? parts.slice(1).join("\n方案：") : "",
  };
}

function scrollSpeechToBottom(body) {
  body.scrollTop = body.scrollHeight;
}

function followAgentSpeech(entity) {
  if (entity.speechFollowEnabled) scrollSpeechToBottom(entity.body);
}

function moveSubtitlePreservingScroll(entity, parent) {
  if (entity.subtitle.parentElement === parent) return;
  const previousScrollTop = entity.body.scrollTop;
  parent.appendChild(entity.subtitle);
  if (entity.speechFollowEnabled) scrollSpeechToBottom(entity.body);
  else entity.body.scrollTop = previousScrollTop;
}

function renderSpeech(entity) {
  const parts = parseSpeech(entity.speech);
  entity.explanation.textContent = parts.explanation ? `解释：${parts.explanation}` : "";
  entity.plan.textContent = parts.plan ? `方案：${parts.plan}` : "";
  entity.subtitle.classList.toggle("has-speech", Boolean(entity.speech));
  followAgentSpeech(entity);
}

function isNearSpeechBottom(body, tolerance = 12) {
  return body.scrollHeight - body.scrollTop - body.clientHeight <= tolerance;
}

function pumpSpeechQueue(entity) {
  if (entity.pumping) return;
  entity.pumping = true;
  const generation = entity.speechGeneration;
  const pump = () => {
    if (generation !== entity.speechGeneration) return;
    const character = entity.speechQueue.shift();
    if (character === undefined) {
      entity.pumping = false;
      entity.speechTimer = 0;
      finishSpeechPlayback(entity);
      return;
    }
    entity.speech += character;
    renderSpeech(entity);
    projectSubtitles();
    followAgentSpeech(entity);
    entity.speechTimer = window.setTimeout(pump, 18);
  };
  pump();
}

function applyAgentState(entity, nextState) {
  entity.state = VALID_STATES.has(nextState) ? nextState : "idle";
  entity.status.textContent = STATE_LABELS[entity.state];
  entity.subtitle.dataset.state = entity.state;
  if (entity.fallbackElement) entity.fallbackElement.dataset.state = entity.state;
}

function applyAgentProposal(entity, proposal = {}) {
  const explanation = String(proposal.explanation || "").trim();
  const plan = String(proposal.plan || proposal.summary || "").trim();
  entity.speech = [
    explanation ? `【解释】${explanation}` : "",
    plan ? `【方案】${plan}` : "",
  ].filter(Boolean).join("\n");
  renderSpeech(entity);
}

function finishSpeechPlayback(entity) {
  if (entity.pendingProposal) {
    applyAgentProposal(entity, entity.pendingProposal);
    entity.pendingProposal = null;
  }
  if (entity.pendingState) {
    applyAgentState(entity, entity.pendingState);
    entity.pendingState = null;
  }
  projectSubtitles();
  followAgentSpeech(entity);
}

function clearSpeech(entity) {
  if (entity.speechTimer) window.clearTimeout(entity.speechTimer);
  if (entity.speechInteractionTimer) window.clearTimeout(entity.speechInteractionTimer);
  entity.speechGeneration += 1;
  entity.speechTimer = 0;
  entity.speechInteractionTimer = 0;
  entity.speechUserInteracting = false;
  entity.speechQueue.length = 0;
  entity.pumping = false;
  entity.pendingProposal = null;
  entity.pendingState = null;
  entity.speech = "";
  entity.speechFollowEnabled = true;
  entity.body.scrollTop = 0;
  entity.explanation.textContent = "";
  entity.plan.textContent = "";
  entity.subtitle.classList.remove("has-speech");
}

function projectedPoint(entity, rect) {
  if (runtime.webgl && runtime.camera && entity.anchor) {
    const point = entity.anchor.getWorldPosition(runtime.projected).project(runtime.camera);
    return {
      x: (point.x * 0.5 + 0.5) * rect.width,
      y: (-point.y * 0.5 + 0.5) * rect.height,
    };
  }
  return {
    x: (0.5 + Math.cos(entity.angle) * 0.39) * rect.width,
    y: (0.5 + Math.sin(entity.angle) * 0.36) * rect.height,
  };
}

function rectangle(left, top, width, height) {
  return { left, top, right: left + width, bottom: top + height, width, height };
}

export function rectsIntersect(first, second, gap = 0) {
  if (!first || !second) return false;
  return first.left < second.right + gap
    && first.right > second.left - gap
    && first.top < second.bottom + gap
    && first.bottom > second.top - gap;
}

function projectTableBounds(rect) {
  if (!runtime.webgl || !runtime.camera || !runtime.table) {
    const fallbackTable = runtime.fallback?.querySelector(".roundtable-fallback__table");
    const fallbackRect = fallbackTable?.getBoundingClientRect();
    if (fallbackRect?.width) {
      return rectangle(
        fallbackRect.left - rect.left,
        fallbackRect.top - rect.top,
        fallbackRect.width,
        fallbackRect.height,
      );
    }
    return rectangle(rect.width * 0.27, rect.height * 0.33, rect.width * 0.46, rect.height * 0.34);
  }

  runtime.scene.updateMatrixWorld(true);
  const points = [];
  for (let index = 0; index < 24; index += 1) {
    const angle = (Math.PI * 2 * index) / 24;
    for (const y of [1.68, 2.08]) {
      const world = runtime.table.localToWorld(new THREE.Vector3(Math.cos(angle) * 3.42, y, Math.sin(angle) * 2.2));
      world.project(runtime.camera);
      points.push({
        x: (world.x * 0.5 + 0.5) * rect.width,
        y: (-world.y * 0.5 + 0.5) * rect.height,
      });
    }
  }
  const xs = points.map((point) => point.x);
  const ys = points.map((point) => point.y);
  const left = Math.min(...xs);
  const top = Math.min(...ys);
  return rectangle(left, top, Math.max(...xs) - left, Math.max(...ys) - top);
}

function expandRect(rect, padding) {
  return rectangle(
    rect.left - padding,
    rect.top - padding,
    rect.width + padding * 2,
    rect.height + padding * 2,
  );
}

function viewportRect(rect, stageRect) {
  return rectangle(rect.left + stageRect.left, rect.top + stageRect.top, rect.width, rect.height);
}

function setSubtitlePosition(entity, left, top, width) {
  entity.subtitle.style.width = `${Math.round(width)}px`;
  entity.subtitle.style.left = `${Math.round(left)}px`;
  entity.subtitle.style.top = `${Math.round(top)}px`;
  entity.subtitle.style.transform = "none";
  entity.subtitle.style.setProperty("--anchor-x", `${Math.round(entity.point.x)}px`);
  entity.subtitle.style.setProperty("--anchor-y", `${Math.round(entity.point.y)}px`);
  const height = entity.subtitle.getBoundingClientRect().height || 80;
  const centerX = left + width / 2;
  const centerY = top + height / 2;
  const deltaX = entity.point.x - centerX;
  const deltaY = entity.point.y - centerY;
  entity.subtitle.dataset.tail = Math.abs(deltaX) > Math.abs(deltaY)
    ? (deltaX < 0 ? "left" : "right")
    : (deltaY < 0 ? "top" : "bottom");
}

function subtitleCandidates(entity, stageRect, tableRect, width, height) {
  const inset = 14;
  const gap = 14;
  const centerX = tableRect.left + tableRect.width / 2;
  const centerY = tableRect.top + tableRect.height / 2;
  const horizontalSide = entity.point.x < centerX ? "left" : "right";
  const verticalSide = entity.point.y < centerY ? "top" : "bottom";
  const horizontalWeight = Math.abs(entity.point.x - centerX) / Math.max(tableRect.width, 1);
  const verticalWeight = Math.abs(entity.point.y - centerY) / Math.max(tableRect.height, 1);
  const preferred = horizontalWeight >= verticalWeight
    ? [horizontalSide, verticalSide]
    : [verticalSide, horizontalSide];
  const order = [...preferred, horizontalSide === "left" ? "right" : "left", verticalSide === "top" ? "bottom" : "top"];

  return order.map((side) => {
    if (side === "left") {
      return { side, x: tableRect.left - gap - width, y: entity.point.y - height / 2, axis: "y" };
    }
    if (side === "right") {
      return { side, x: tableRect.right + gap, y: entity.point.y - height / 2, axis: "y" };
    }
    if (side === "top") {
      return { side, x: entity.point.x - width / 2, y: tableRect.top - gap - height, axis: "x" };
    }
    return { side, x: entity.point.x - width / 2, y: tableRect.bottom + gap, axis: "x" };
  }).map((candidate) => ({
    ...candidate,
    x: Math.max(inset, Math.min(stageRect.width - width - inset, candidate.x)),
    y: Math.max(inset, Math.min(stageRect.height - height - inset, candidate.y)),
  }));
}

function collisionCount(subtitleRect, tableSafeRect, agentAnchorZones, placedSubtitleRects) {
  const hitsTable = rectsIntersect(subtitleRect, tableSafeRect);
  const hitsAgent = agentAnchorZones.some((zone) => rectsIntersect(subtitleRect, zone));
  const hitsSubtitle = placedSubtitleRects.some((placed) => rectsIntersect(subtitleRect, placed, 8));
  return Number(hitsTable) + Number(hitsAgent) + Number(hitsSubtitle);
}

function prepareSubtitleForLayout(entity) {
  moveSubtitlePreservingScroll(entity, runtime.subtitleLayer);
  entity.subtitle.classList.remove("is-overflow");
}

function layoutWideSubtitles(entities, stageRect, tableLocalRect, tableSafeRect, agentAnchorZones) {
  const placedSubtitleRects = [];
  const overflowEntities = [];
  const offsets = [0, 18, -18, 36, -36, 54, -54, 72, -72];
  const width = Math.min(248, Math.max(164, stageRect.width * 0.27));

  entities.sort((first, second) => first.point.y - second.point.y).forEach((entity) => {
    prepareSubtitleForLayout(entity);
    setSubtitlePosition(entity, -10000, 0, width);
    const measuredHeight = Math.max(72, Math.min(154, entity.subtitle.getBoundingClientRect().height || 92));
    const candidates = subtitleCandidates(entity, stageRect, tableLocalRect, width, measuredHeight);
    let placed = false;

    for (const candidate of candidates) {
      for (const offset of offsets) {
        const left = candidate.axis === "x" ? candidate.x + offset : candidate.x;
        const top = candidate.axis === "y" ? candidate.y + offset : candidate.y;
        const boundedLeft = Math.max(14, Math.min(stageRect.width - width - 14, left));
        const boundedTop = Math.max(14, Math.min(stageRect.height - measuredHeight - 14, top));
        setSubtitlePosition(entity, boundedLeft, boundedTop, width);
        const subtitleRect = entity.subtitle.getBoundingClientRect();
        const collisions = collisionCount(subtitleRect, tableSafeRect, agentAnchorZones, placedSubtitleRects);
        if (collisions === 0) {
          placedSubtitleRects.push(subtitleRect);
          placed = true;
          break;
        }
      }
      if (placed) break;
    }
    if (!placed) overflowEntities.push(entity);
  });
  return { overflowEntities, placedSubtitleRects };
}

function layoutSmallRoundtableBubbles(entities, stageRect) {
  const placedSubtitleRects = [];
  const width = Math.min(220, Math.max(142, stageRect.width * 0.25));
  const inset = 18;

  entities.sort((first, second) => first.index - second.index).forEach((entity) => {
    prepareSubtitleForLayout(entity);
    setSubtitlePosition(entity, -10000, 0, width);
    const height = Math.max(72, Math.min(154, entity.subtitle.getBoundingClientRect().height || 92));
    const sine = Math.sin(entity.angle);
    const cosine = Math.cos(entity.angle);
    let left;
    let top;
    if (sine < -0.45) {
      left = entity.point.x - width / 2;
      top = inset;
    } else if (sine > 0.45) {
      left = entity.point.x - width / 2;
      top = stageRect.height - height - inset;
    } else if (cosine >= 0) {
      left = stageRect.width - width - inset;
      top = entity.point.y - height / 2;
    } else {
      left = inset;
      top = entity.point.y - height / 2;
    }
    const boundedLeft = Math.max(inset, Math.min(stageRect.width - width - inset, left));
    const boundedTop = Math.max(inset, Math.min(stageRect.height - height - inset, top));
    setSubtitlePosition(entity, boundedLeft, boundedTop, width);
    placedSubtitleRects.push(entity.subtitle.getBoundingClientRect());
  });
  return { overflowEntities: [], placedSubtitleRects };
}

function layoutNarrowSubtitleQueue(entities, stageRect, tableLocalRect, tableSafeRect, agentAnchorZones) {
  const placedSubtitleRects = [];
  const overflowEntities = [];
  const width = Math.max(1, stageRect.width - 28);
  let queueTop = Math.min(stageRect.height - 72, tableLocalRect.bottom + 14);

  entities.sort((first, second) => first.point.x - second.point.x).forEach((entity) => {
    prepareSubtitleForLayout(entity);
    setSubtitlePosition(entity, 14, queueTop, width);
    const height = Math.max(54, Math.min(154, entity.subtitle.getBoundingClientRect().height || 64));
    let attempts = 0;
    let subtitleRect = entity.subtitle.getBoundingClientRect();
    while (collisionCount(subtitleRect, tableSafeRect, agentAnchorZones, placedSubtitleRects) > 0 && attempts < 16) {
      queueTop += 12;
      setSubtitlePosition(entity, 14, queueTop, width);
      subtitleRect = entity.subtitle.getBoundingClientRect();
      attempts += 1;
    }
    if (collisionCount(subtitleRect, tableSafeRect, agentAnchorZones, placedSubtitleRects) === 0) {
      placedSubtitleRects.push(subtitleRect);
      queueTop += height + 8;
    } else {
      overflowEntities.push(entity);
    }
  });
  return { overflowEntities, placedSubtitleRects };
}

function subtractVerticalZone(intervals, zone, railLeft, railRight) {
  if (zone.right <= railLeft || zone.left >= railRight) return intervals;
  return intervals.flatMap(([top, bottom]) => {
    if (zone.bottom <= top || zone.top >= bottom) return [[top, bottom]];
    const remaining = [];
    if (zone.top > top) remaining.push([top, zone.top - 8]);
    if (zone.bottom < bottom) remaining.push([zone.bottom + 8, bottom]);
    return remaining.filter(([start, end]) => end > start);
  });
}

function findOverflowRailRect(stageRect, tableLocalRect, agentAnchorZonesLocal, narrow) {
  if (narrow) {
    const safeBottom = Math.max(tableLocalRect.bottom, ...agentAnchorZonesLocal.map((zone) => zone.bottom));
    const top = safeBottom + 12;
    return rectangle(14, top, Math.max(1, stageRect.width - 28), Math.max(1, stageRect.height - top - 14));
  }

  const left = tableLocalRect.right + 14;
  const width = Math.max(1, Math.min(220, stageRect.width - left - 14));
  const intervals = agentAnchorZonesLocal.reduce(
    (available, zone) => subtractVerticalZone(available, zone, left, left + width),
    [[14, stageRect.height - 14]],
  );
  if (!intervals.length) {
    const railLeft = Math.max(tableLocalRect.right, ...agentAnchorZonesLocal.map((zone) => zone.right)) + 14;
    return rectangle(railLeft, 14, Math.max(1, stageRect.width - railLeft - 14), Math.max(1, stageRect.height - 28));
  }
  const [top, bottom] = intervals.sort((first, second) => (second[1] - second[0]) - (first[1] - first[0]))[0];
  return rectangle(left, top, width, Math.max(1, bottom - top));
}

function overflowRailCollisionCount(railViewportRect, tableSafeRect, agentAnchorZones, placedSubtitleRects) {
  const hitsTable = rectsIntersect(railViewportRect, tableSafeRect);
  const hitsAgent = agentAnchorZones.some((zone) => rectsIntersect(railViewportRect, zone));
  const hitsSubtitle = placedSubtitleRects.some((placed) => rectsIntersect(railViewportRect, placed, 8));
  return Number(hitsTable) + Number(hitsAgent) + Number(hitsSubtitle);
}

function findClearOverflowRailRect(initialRect, stageRect, tableSafeRect, agentAnchorZones, placedSubtitleRects) {
  for (let down = 0; down <= stageRect.height; down += 16) {
    for (let right = 0; right <= stageRect.width; right += 16) {
      const candidate = rectangle(initialRect.left + right, initialRect.top + down, initialRect.width, initialRect.height);
      if (candidate.right > stageRect.width - 14 || candidate.bottom > stageRect.height - 14) continue;
      const railViewportRect = viewportRect(candidate, stageRect);
      if (overflowRailCollisionCount(railViewportRect, tableSafeRect, agentAnchorZones, placedSubtitleRects) === 0) {
        return { rect: candidate, external: false };
      }
    }
  }
  return {
    rect: rectangle(
      14,
      Math.max(14, stageRect.height - Math.min(146, stageRect.height * 0.28) - 14),
      Math.max(1, stageRect.width - 28),
      Math.min(146, stageRect.height * 0.28),
    ),
    external: false,
  };
}

function placeInOverflowRail(overflowEntities, placedSubtitleRects, stageRect, tableLocalRect, tableSafeRect, agentAnchorZonesLocal, agentAnchorZones, narrow) {
  let rail = runtime.subtitleLayer.querySelector(".roundtable-subtitle-overflow-rail");
  if (!rail) {
    rail = document.createElement("div");
    rail.className = "roundtable-subtitle-overflow-rail";
    rail.setAttribute("aria-label", "Overflow subtitles");
    runtime.subtitleLayer.appendChild(rail);
  }
  rail.hidden = overflowEntities.length === 0;
  if (!overflowEntities.length) {
    rail.classList.remove("is-external");
    runtime.root.classList.remove("has-external-subtitle-rail");
    return;
  }

  const initialRailRect = findOverflowRailRect(stageRect, tableLocalRect, agentAnchorZonesLocal, narrow);
  const placement = findClearOverflowRailRect(initialRailRect, stageRect, tableSafeRect, agentAnchorZones, placedSubtitleRects);
  const railRect = placement.rect;
  rail.classList.toggle("is-narrow", narrow);
  rail.classList.toggle("is-external", placement.external);
  runtime.root.classList.toggle("has-external-subtitle-rail", placement.external);
  rail.style.left = `${Math.round(railRect.left)}px`;
  rail.style.top = `${Math.round(railRect.top)}px`;
  rail.style.width = `${Math.round(railRect.width)}px`;
  rail.style.height = `${Math.round(railRect.height)}px`;
  overflowEntities.forEach((entity) => {
    entity.subtitle.classList.add("is-overflow");
    entity.subtitle.dataset.tail = "none";
    entity.subtitle.style.removeProperty("left");
    entity.subtitle.style.removeProperty("top");
    entity.subtitle.style.removeProperty("width");
    entity.subtitle.style.removeProperty("transform");
    moveSubtitlePreservingScroll(entity, rail);
  });
}

function projectSubtitles() {
  if (!runtime.root || !runtime.subtitleLayer) return;
  const rect = runtime.root.getBoundingClientRect();
  if (!rect.width || !rect.height) return;
  const visible = [...runtime.agents.values()].filter((entity) =>
    entity.speech || entity.state === "speaking" || entity.state === "thinking" || entity.state === "retrying"
  );
  const located = visible.map((entity) => ({ ...entity, point: projectedPoint(entity, rect) }));
  const tableLocalRect = expandRect(projectTableBounds(rect), 12);
  const tableSafeRect = viewportRect(tableLocalRect, rect);
  const agentAnchorZonesLocal = [...runtime.agents.values()].map((entity) => {
    const point = projectedPoint(entity, rect);
    return rectangle(point.x - 36, point.y - 28, 72, 88);
  });
  const agentAnchorZones = agentAnchorZonesLocal.map((zone) => viewportRect(zone, rect));
  const narrow = rect.width < 720;
  runtime.subtitleLayer.classList.toggle("is-narrow", narrow);
  const { overflowEntities, placedSubtitleRects } = located.length <= 4
    ? layoutSmallRoundtableBubbles(located, rect)
    : narrow
      ? layoutNarrowSubtitleQueue(located, rect, tableLocalRect, tableSafeRect, agentAnchorZones)
      : layoutWideSubtitles(located, rect, tableLocalRect, tableSafeRect, agentAnchorZones);
  placeInOverflowRail(
    overflowEntities,
    placedSubtitleRects,
    rect,
    tableLocalRect,
    tableSafeRect,
    agentAnchorZonesLocal,
    agentAnchorZones,
    narrow,
  );
  visible.forEach(followAgentSpeech);
}

function spawnEvaluationPulse(entity) {
  if (!runtime.webgl || !runtime.scene || !entity?.root) return;
  const pulse = new THREE.Mesh(
    new THREE.SphereGeometry(0.075, 16, 12),
    new THREE.MeshBasicMaterial({ color: entity.color, transparent: true, opacity: 0.95 }),
  );
  pulse.name = "data-pulse";
  const start = entity.root.position.clone();
  start.y = 2.18;
  const end = new THREE.Vector3(0, 2.28, 0);
  pulse.position.copy(start);
  runtime.scene.add(pulse);
  runtime.pulses.push({ mesh: pulse, start, end, startedAt: performance.now(), duration: 760 });
}

function animateDataLayer(now, elapsed) {
  if (!runtime.reducedMotion) {
    runtime.dataRings.forEach((ring, index) => {
      ring.rotation.z = elapsed * (index % 2 ? -0.00018 : 0.00022) * (index + 1);
      ring.material.opacity = 0.42 + Math.sin(elapsed * 0.002 + index) * 0.12;
    });
  }
  runtime.pulses = runtime.pulses.filter((pulse) => {
    const progress = Math.min(1, (now - pulse.startedAt) / pulse.duration);
    const eased = 1 - (1 - progress) ** 3;
    pulse.mesh.position.lerpVectors(pulse.start, pulse.end, eased);
    pulse.mesh.scale.setScalar(1 + Math.sin(progress * Math.PI) * 1.5);
    pulse.mesh.material.opacity = 1 - progress;
    if (progress < 1) return true;
    disposeObject(pulse.mesh);
    return false;
  });
}

function animateAgent(entity, elapsed) {
  const phase = elapsed * 0.001 + entity.index * 0.83;
  const breathing = Math.sin(phase * 2.1) * 0.018;
  const moving = !runtime.reducedMotion;
  const targetLean = entity.state === "speaking" ? -0.16 : entity.state === "thinking" ? 0.07 : 0;
  entity.body.rotation.x = THREE.MathUtils.lerp(entity.body.rotation.x, moving ? targetLean : 0, 0.12);
  entity.body.scale.y = moving ? 1 + breathing : 1;
  entity.body.position.y = moving && entity.state === "speaking" ? Math.sin(phase * 4.3) * 0.025 : 0;
  entity.root.position.copy(entity.basePosition);
  if (moving && entity.state === "retrying") entity.root.position.x += Math.sin(phase * 12) * 0.07;

  const active = entity.state === "speaking" || entity.state === "retrying";
  const haloPulse = moving ? 1 + Math.sin(phase * (active ? 5 : 2)) * 0.08 : 1;
  entity.halo.scale.setScalar(haloPulse);
  entity.halo.material.opacity = active ? 0.42 : entity.state === "thinking" ? 0.28 : 0.14;
  entity.halo.rotation.z = entity.state === "thinking" && moving ? phase * 0.45 : 0;
}

function renderFrame(now) {
  if (!runtime.renderer || !runtime.scene || !runtime.camera) return;
  const elapsed = now - runtime.startedAt;
  runtime.agents.forEach((entity) => {
    if (entity.root) animateAgent(entity, elapsed);
  });
  animateDataLayer(now, elapsed);
  projectSubtitles();
  runtime.renderer.render(runtime.scene, runtime.camera);
  runtime.frameId = requestAnimationFrame(renderFrame);
}

function clearAgents() {
  runtime.agents.forEach((entity) => {
    if (entity.speechTimer) window.clearTimeout(entity.speechTimer);
    if (entity.speechInteractionTimer) window.clearTimeout(entity.speechInteractionTimer);
    disposeObject(entity.root);
    entity.subtitle?.remove();
    entity.fallbackElement?.remove();
  });
  runtime.agents.clear();
  runtime.fallbackAgents?.replaceChildren();
}

export function createRoundtable(root) {
  destroy();
  runtime.root = typeof root === "string" ? document.querySelector(root) : root;
  if (!runtime.root) return false;
  runtime.canvasHost = runtime.root.querySelector("#roundtableCanvasHost");
  runtime.subtitleLayer = runtime.root.querySelector("#roundtableSubtitleLayer");
  runtime.fallback = runtime.root.querySelector("#roundtableFallback");
  runtime.fallbackAgents = runtime.root.querySelector("#agentSeats");
  runtime.phaseTitle = runtime.root.querySelector("#tableStatus");
  runtime.phaseDetail = runtime.root.querySelector("#tableMeta");
  runtime.scoreboard = runtime.root.querySelector("#roundtableScoreboard");
  runtime.scoreRound = runtime.root.querySelector("#scoreRound");
  runtime.scoreProposal = runtime.root.querySelector("#scoreProposal");
  runtime.scorePlan = runtime.root.querySelector("#scorePlan");
  runtime.scoreMetrics = runtime.root.querySelector("#scoreMetrics");
  runtime.reducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

  try {
    buildEnvironment();
    runtime.webgl = true;
    runtime.fallback.classList.remove("is-active");
    runtime.canvasHost.classList.remove("hidden");
    runtime.startedAt = performance.now();
    attachOrbitControls();
    resizeScene();
    runtime.frameId = requestAnimationFrame(renderFrame);
  } catch (error) {
    runtime.renderer?.dispose();
    runtime.renderer = null;
    runtime.scene = null;
    runtime.camera = null;
    renderFallback();
  }

  runtime.observer = new ResizeObserver(resizeScene);
  runtime.observer.observe(runtime.root);
  return runtime.webgl;
}

export function setAgents(agents = []) {
  if (!runtime.root) return;
  clearAgents();
  runtime.phaseMode = "proposal";
  const normalized = agents.map((agent, index) => ({
    id: String(agent.id ?? agent.user_id ?? index),
    name: String(agent.name || agent.id || agent.user_id || `Agent ${index + 1}`),
    color: agent.color || DEFAULT_COLORS[index % DEFAULT_COLORS.length],
  }));
  normalized.forEach((agent, index) => {
    const subtitleParts = createSubtitle(agent);
    const visual = runtime.webgl ? buildAgent(agent, index, normalized.length) : buildFallbackAgent(agent, index, normalized.length);
    const entity = {
      ...agent,
      ...subtitleParts,
      ...visual,
      index,
      state: "idle",
      speech: "",
      speechQueue: [],
      speechTimer: 0,
      speechGeneration: 0,
      speechFollowEnabled: true,
      speechUserInteracting: false,
      speechInteractionTimer: 0,
      pumping: false,
      pendingProposal: null,
      pendingState: null,
      pendingEvaluation: null,
    };
    entity.body.addEventListener("wheel", (event) => {
      if (!event.isTrusted) return;
      entity.speechUserInteracting = true;
      if (entity.speechInteractionTimer) window.clearTimeout(entity.speechInteractionTimer);
      entity.speechInteractionTimer = window.setTimeout(() => {
        entity.speechFollowEnabled = isNearSpeechBottom(entity.body);
        entity.speechUserInteracting = false;
        entity.speechInteractionTimer = 0;
      }, 140);
    }, { passive: true });
    entity.body.addEventListener("scroll", (event) => {
      if (!event.isTrusted) return;
      if (!entity.speechUserInteracting) return;
      entity.speechFollowEnabled = isNearSpeechBottom(entity.body);
    }, { passive: true });
    runtime.agents.set(agent.id, entity);
  });
  resizeScene();
}

export function setAgentState(agentId, nextState) {
  const entity = runtime.agents.get(String(agentId));
  if (!entity) return;
  if (nextState !== "speaking" && (entity.pumping || entity.speechQueue.length)) {
    entity.pendingState = nextState;
    return;
  }
  applyAgentState(entity, nextState);
  projectSubtitles();
}

export function appendSpeech(agentId, delta = "") {
  const entity = runtime.agents.get(String(agentId));
  if (!entity || !delta) return;
  entity.speechQueue.push(...Array.from(String(delta)));
  pumpSpeechQueue(entity);
}

export function resetSpeech(agentId) {
  const entity = runtime.agents.get(String(agentId));
  if (!entity) return;
  clearSpeech(entity);
}

export function setAgentProposal(agentId, proposal = {}) {
  const entity = runtime.agents.get(String(agentId));
  if (!entity) return;
  if (entity.pumping || entity.speechQueue.length) {
    entity.pendingProposal = proposal;
    return;
  }
  applyAgentProposal(entity, proposal);
  projectSubtitles();
}

function buildEvaluationGroup(className, label, evaluations, proposalById) {
  const group = document.createElement("section");
  group.className = className;
  const heading = document.createElement("b");
  heading.textContent = label;
  const items = document.createElement("div");
  items.className = "evaluation-group__items";
  if (!evaluations.length) {
    const empty = document.createElement("span");
    empty.className = "evaluation-empty";
    empty.textContent = "无";
    items.appendChild(empty);
  }
  evaluations.forEach((evaluation) => {
    const proposal = proposalById.get(evaluation.proposal_id);
    const author = runtime.agents.get(String(proposal?.author_user_id));
    const chip = document.createElement("span");
    const decision = evaluation.decision === "can_accept" ? "accept" : evaluation.decision;
    chip.className = `evaluation-chip ${decision || "accept"}`;
    const decisionLabel = { agree: "同意", accept: "接受", reject: "拒绝" }[decision] || "评分";
    chip.textContent = `${author?.name || proposal?.author_user_id || "候选"} · ${decisionLabel} ${evaluation.satisfaction ?? 0}`;
    items.appendChild(chip);
  });
  group.append(heading, items);
  return group;
}

function renderAgentEvaluation(entity, evaluations = [], proposals = []) {
  const proposalById = new Map(proposals.map((proposal) => [proposal.id, proposal]));
  entity.scores.replaceChildren();
  const positive = evaluations.filter((evaluation) => evaluation.decision !== "reject");
  const negative = evaluations.filter((evaluation) => evaluation.decision === "reject");
  entity.scores.append(
    buildEvaluationGroup("evaluation-group positive", "同意 / 接受", positive, proposalById),
    buildEvaluationGroup("evaluation-group negative", "拒绝", negative, proposalById),
  );
  entity.subtitle.classList.toggle("has-scores", evaluations.length > 0);
  applyAgentState(entity, "complete");
  entity.status.textContent = "评价完成";
  spawnEvaluationPulse(entity);
  projectSubtitles();
}

export function beginEvaluationPhase() {
  if (runtime.evaluationTimer) window.clearTimeout(runtime.evaluationTimer);
  runtime.phaseMode = "evaluation-pending";
  const pendingCharacters = Math.max(
    0,
    ...[...runtime.agents.values()].map((entity) => entity.speechQueue.length),
  );
  const delay = Math.min(6000, pendingCharacters * 18 + 180);
  runtime.evaluationReadyAt = performance.now() + delay;
  setPhase("方案陈述收尾", "全部方案说完后进入交叉评分");
  runtime.evaluationTimer = window.setTimeout(() => {
    runtime.evaluationTimer = 0;
    runtime.phaseMode = "evaluation";
    runtime.evaluationReadyAt = performance.now();
    runtime.agents.forEach((entity) => {
      const pendingEvaluation = entity.pendingEvaluation;
      clearSpeech(entity);
      entity.scores.replaceChildren();
      entity.subtitle.classList.remove("has-scores");
      applyAgentState(entity, "thinking");
      if (pendingEvaluation) {
        renderAgentEvaluation(entity, pendingEvaluation.evaluations, pendingEvaluation.proposals);
        entity.pendingEvaluation = null;
      }
    });
    setPhase("交叉评分中", "仅展示同意、接受与拒绝");
    projectSubtitles();
  }, delay);
}

export function setAgentEvaluation(agentId, evaluations = [], proposals = []) {
  const entity = runtime.agents.get(String(agentId));
  if (!entity) return;
  if (runtime.phaseMode !== "evaluation") {
    entity.pendingEvaluation = { evaluations, proposals };
    return;
  }
  renderAgentEvaluation(entity, evaluations, proposals);
}

export function setRoundScoreboard(round = {}, authorResolver = null) {
  const best = [...(round.scoreboard || [])].sort((a, b) =>
    a.reject_count - b.reject_count
    || b.accept_count - a.accept_count
    || b.average_satisfaction - a.average_satisfaction
    || b.minimum_satisfaction - a.minimum_satisfaction
  )[0];
  if (!runtime.scoreboard || !best?.proposal) return;
  const proposal = best.proposal;
  const author = typeof authorResolver === "function"
    ? authorResolver(proposal)
    : runtime.agents.get(String(proposal.author_user_id))?.name || proposal.author_user_id;
  const acceptable = best.acceptable_count
    ?? Math.max(0, (best.accept_count || 0) - (best.agree_count || 0));
  if (runtime.scoreboardTimer) window.clearTimeout(runtime.scoreboardTimer);
  runtime.scoreboard.classList.add("hidden");
  const showScoreboard = () => {
    runtime.scoreboardTimer = 0;
    runtime.phaseMode = "result";
    runtime.agents.forEach((entity) => {
      clearSpeech(entity);
      applyAgentState(entity, "idle");
      entity.scores?.replaceChildren();
      entity.subtitle?.classList.remove("has-scores");
      entity.pendingEvaluation = null;
    });
    runtime.scoreRound.textContent = `Agent 第 ${round.agent_round || 0} 轮 · 本轮最优`;
    runtime.scoreProposal.textContent = `${author || "未知"} Agent 提案`;
    runtime.scorePlan.textContent = proposal.plan || proposal.summary || proposal.title || "";
    runtime.scoreMetrics.replaceChildren();
    [
      ["agree", `同意 ${best.agree_count || 0}`],
      ["accept", `接受 ${acceptable}`],
      ["reject", `拒绝 ${best.reject_count || 0}`],
      ["score", `满意度 ${Math.round(best.average_satisfaction || 0)}`],
    ].forEach(([kind, text]) => {
      const metric = document.createElement("span");
      metric.className = `scoreboard-metric ${kind}`;
      metric.textContent = text;
      runtime.scoreMetrics.appendChild(metric);
    });
    runtime.scoreboard.classList.remove("hidden");
    setPhase(`第 ${round.agent_round || 0} 轮完成`, "完整结果已归档到右侧");
    projectSubtitles();
  };
  const untilEvaluation = Math.max(0, runtime.evaluationReadyAt - performance.now());
  const delay = Math.min(8200, untilEvaluation + 2200);
  runtime.scoreboardTimer = window.setTimeout(showScoreboard, delay);
}

export function resetRoundVisuals() {
  if (runtime.scoreboardTimer) window.clearTimeout(runtime.scoreboardTimer);
  if (runtime.evaluationTimer) window.clearTimeout(runtime.evaluationTimer);
  runtime.scoreboardTimer = 0;
  runtime.evaluationTimer = 0;
  runtime.evaluationReadyAt = 0;
  runtime.phaseMode = "proposal";
  runtime.scoreboard?.classList.add("hidden");
  runtime.agents.forEach((entity) => {
    clearSpeech(entity);
    entity.scores?.replaceChildren();
    entity.subtitle?.classList.remove("has-scores");
    entity.pendingEvaluation = null;
  });
  runtime.pulses.forEach((pulse) => disposeObject(pulse.mesh));
  runtime.pulses = [];
}

export function resetView() {
  runtime.cameraYaw = 0;
  runtime.cameraPitch = DEFAULT_CAMERA_PITCH;
  runtime.cameraZoom = 1;
  if (runtime.root) {
    const rect = runtime.root.getBoundingClientRect();
    fitCameraToStage(Math.max(1, rect.width), Math.max(1, rect.height));
    projectSubtitles();
  } else {
    runtime.cameraBaseDistance = DEFAULT_CAMERA_DISTANCE;
    updateCameraPose();
  }
}

export function setPhase(title, detail = "") {
  if (!runtime.phaseTitle || !runtime.phaseDetail) return;
  if (typeof title === "object" && title) {
    runtime.phaseTitle.textContent = title.title || "";
    runtime.phaseDetail.textContent = title.detail || "";
    return;
  }
  runtime.phaseTitle.textContent = title || "";
  runtime.phaseDetail.textContent = detail || "";
}

export function destroy() {
  if (runtime.frameId) cancelAnimationFrame(runtime.frameId);
  runtime.frameId = 0;
  runtime.observer?.disconnect();
  runtime.observer = null;
  if (runtime.scoreboardTimer) window.clearTimeout(runtime.scoreboardTimer);
  if (runtime.evaluationTimer) window.clearTimeout(runtime.evaluationTimer);
  runtime.scoreboardTimer = 0;
  runtime.evaluationTimer = 0;
  runtime.evaluationReadyAt = 0;
  runtime.phaseMode = "idle";
  detachOrbitControls();
  resetRoundVisuals();
  clearAgents();
  if (runtime.scene) disposeObject(runtime.scene);
  if (runtime.renderer) {
    runtime.renderer.dispose();
    runtime.renderer.forceContextLoss?.();
    runtime.renderer.domElement.remove();
  }
  runtime.renderer = null;
  runtime.scene = null;
  runtime.table = null;
  runtime.dataRings = [];
  runtime.camera = null;
  runtime.canvasHost?.replaceChildren();
  runtime.subtitleLayer?.replaceChildren();
  runtime.fallback?.classList.remove("is-active");
  runtime.root?.classList.remove("has-external-subtitle-rail");
  runtime.root = null;
  runtime.canvasHost = null;
  runtime.subtitleLayer = null;
  runtime.fallback = null;
  runtime.fallbackAgents = null;
  runtime.phaseTitle = null;
  runtime.phaseDetail = null;
  runtime.scoreboard = null;
  runtime.scoreRound = null;
  runtime.scoreProposal = null;
  runtime.scorePlan = null;
  runtime.scoreMetrics = null;
  runtime.webgl = false;
}
