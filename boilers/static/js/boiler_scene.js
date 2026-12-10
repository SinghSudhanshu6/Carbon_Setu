/* Carbon Setu - animated 3D boiler backdrop + card tilt.
   Pure progressive enhancement: if WebGL is missing the CSS gradient stays. */
(function () {
  "use strict";
  var reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var isGuest = document.body.classList.contains("guest");

  /* ---------- card tilt (works without WebGL) ---------- */
  if (!reduce && window.matchMedia && matchMedia("(hover:hover)").matches) {
    var active = null;
    document.addEventListener("pointermove", function (e) {
      var card = e.target.closest && e.target.closest(".card");
      if (active && active !== card) release(active);
      if (!card || card.querySelector("input,select,table,form,textarea")) { active = null; return; }
      active = card;
      var r = card.getBoundingClientRect();
      var px = (e.clientX - r.left) / r.width, py = (e.clientY - r.top) / r.height;
      card.style.transform = "perspective(900px) rotateX(" + ((0.5 - py) * 5).toFixed(2) + "deg) rotateY(" +
        ((px - 0.5) * 6).toFixed(2) + "deg) translateZ(0)";
      card.style.setProperty("--mx", (px * 100).toFixed(1) + "%");
      card.style.setProperty("--my", (py * 100).toFixed(1) + "%");
      card.classList.add("lit");
    }, { passive: true });
    document.addEventListener("pointerleave", function () { if (active) release(active); active = null; });
    function release(c) { c.style.transform = ""; c.classList.remove("lit"); }
  }

  /* ---------- 3D scene ---------- */
  var canvas = document.getElementById("scene");
  if (!canvas || !window.THREE) return;
  var T = THREE, renderer;
  try {
    renderer = new T.WebGLRenderer({ canvas: canvas, antialias: true, alpha: true, powerPreference: "low-power" });
  } catch (err) { canvas.style.display = "none"; return; }

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
  var scene = new T.Scene();
  var camera = new T.PerspectiveCamera(42, 1, 0.1, 100);
  camera.position.set(0, 0.7, 10);

  var MINT = new T.Color(0x4df0c8), EMBER = new T.Color(0xff7a2e), STEEL = new T.Color(0x7fb4c4);
  var rig = new T.Group(); scene.add(rig);
  var boiler = new T.Group(); rig.add(boiler);

  function holo(geo, color, opacity, fill) {
    var g = new T.Group();
    g.add(new T.LineSegments(new T.EdgesGeometry(geo, 25),
      new T.LineBasicMaterial({ color: color, transparent: true, opacity: opacity, blending: T.AdditiveBlending, depthWrite: false })));
    if (fill) g.add(new T.Mesh(geo, new T.MeshBasicMaterial({ color: color, transparent: true, opacity: fill,
      blending: T.AdditiveBlending, depthWrite: false, side: T.DoubleSide })));
    return g;
  }

  /* furnace */
  var furnace = holo(new T.BoxGeometry(2.4, 1.3, 1.5), EMBER, 0.7, 0.05); furnace.position.y = -0.95; boiler.add(furnace);
  var inner = holo(new T.BoxGeometry(1.9, 0.8, 1.1), EMBER, 0.25, 0); inner.position.y = -0.95; boiler.add(inner);
  /* steam drum */
  var drum = holo(new T.CylinderGeometry(0.62, 0.62, 2.8, 36, 1, false), MINT, 0.75, 0.05);
  drum.rotation.z = Math.PI / 2; drum.position.y = 0.55; boiler.add(drum);
  for (var i = -2; i <= 2; i++) {
    var band = holo(new T.TorusGeometry(0.66, 0.025, 6, 40), MINT, 0.9, 0);
    band.rotation.y = Math.PI / 2; band.position.set(i * 0.6, 0.55, 0); boiler.add(band);
  }
  /* water tubes */
  for (var k = 0; k < 7; k++) for (var s = -1; s <= 1; s += 2) {
    var tube = holo(new T.CylinderGeometry(0.035, 0.035, 0.95, 6, 1), STEEL, 0.65, 0);
    tube.position.set(-1.0 + k * 0.333, -0.05, s * 0.38); boiler.add(tube);
  }
  /* stack + duct */
  var duct = holo(new T.BoxGeometry(1.1, 0.28, 0.5), STEEL, 0.5, 0.03); duct.position.set(1.55, 0.0, 0); boiler.add(duct);
  var stack = holo(new T.CylinderGeometry(0.17, 0.24, 3.0, 14, 4), STEEL, 0.7, 0.04); stack.position.set(2.0, 0.55, 0); boiler.add(stack);
  var STACK_TOP = 0.55 + 1.5;
  /* feed pipe + fuel hopper */
  var hopper = holo(new T.CylinderGeometry(0.5, 0.18, 0.7, 6, 1), STEEL, 0.55, 0.03); hopper.position.set(-1.8, -0.35, 0); boiler.add(hopper);
  var feed = holo(new T.CylinderGeometry(0.07, 0.07, 0.9, 8), STEEL, 0.6, 0); feed.rotation.z = Math.PI / 2.6; feed.position.set(-1.5, -0.85, 0); boiler.add(feed);

  /* glow textures */
  function glowTex() {
    var c = document.createElement("canvas"); c.width = c.height = 64;
    var x = c.getContext("2d"), g = x.createRadialGradient(32, 32, 0, 32, 32, 32);
    g.addColorStop(0, "rgba(255,255,255,1)"); g.addColorStop(0.35, "rgba(255,255,255,.35)"); g.addColorStop(1, "rgba(255,255,255,0)");
    x.fillStyle = g; x.fillRect(0, 0, 64, 64); return new T.CanvasTexture(c);
  }
  var gt = glowTex();
  var core = new T.Sprite(new T.SpriteMaterial({ map: gt, color: EMBER, transparent: true, blending: T.AdditiveBlending, depthWrite: false }));
  core.scale.set(2.8, 1.6, 1); core.position.set(0, -0.95, 0); boiler.add(core);

  /* base platform rings */
  var rings = new T.Group(); rings.position.y = -1.9; rig.add(rings);
  [2.6, 3.4, 4.3].forEach(function (r, idx) {
    var ring = new T.Mesh(new T.RingGeometry(r, r + 0.012, idx ? 96 : 6), new T.MeshBasicMaterial({ color: idx === 1 ? EMBER : MINT,
      transparent: true, opacity: 0.35 - idx * 0.07, side: T.DoubleSide, blending: T.AdditiveBlending, depthWrite: false }));
    ring.rotation.x = -Math.PI / 2; rings.add(ring);
  });
  var tick = new T.Mesh(new T.RingGeometry(3.4, 3.46, 64, 1, 0, 0.9), new T.MeshBasicMaterial({ color: MINT, transparent: true,
    opacity: 0.8, side: T.DoubleSide, blending: T.AdditiveBlending, depthWrite: false }));
  tick.rotation.x = -Math.PI / 2; rings.add(tick);

  /* particle systems */
  function makePoints(n, size) {
    var geo = new T.BufferGeometry();
    geo.setAttribute("position", new T.BufferAttribute(new Float32Array(n * 3), 3));
    geo.setAttribute("color", new T.BufferAttribute(new Float32Array(n * 3), 3));
    var pts = new T.Points(geo, new T.PointsMaterial({ size: size, map: gt, vertexColors: true, transparent: true,
      blending: T.AdditiveBlending, depthWrite: false, sizeAttenuation: true }));
    pts.frustumCulled = false; return pts;
  }
  var N_STEAM = 240, steam = makePoints(N_STEAM, 0.55), sp = [], steamAge = new Float32Array(N_STEAM);
  boiler.add(steam);
  for (var a = 0; a < N_STEAM; a++) { sp.push({ vx: 0, vy: 0, vz: 0 }); steamAge[a] = Math.random(); respawnSteam(a, true); }
  function respawnSteam(i, init) {
    var p = steam.geometry.attributes.position.array;
    p[i * 3] = 2.0 + (Math.random() - 0.5) * 0.2; p[i * 3 + 1] = STACK_TOP + (init ? Math.random() * 2.5 : 0); p[i * 3 + 2] = (Math.random() - 0.5) * 0.2;
    sp[i].vx = 0.1 + Math.random() * 0.22; sp[i].vy = 0.35 + Math.random() * 0.4; sp[i].vz = (Math.random() - 0.5) * 0.12;
    steamAge[i] = init ? Math.random() : 0;
  }
  var N_EMB = 90, embers = makePoints(N_EMB, 0.16), ea = new Float32Array(N_EMB * 2);
  boiler.add(embers);
  function respawnEmber(i) {
    var p = embers.geometry.attributes.position.array;
    p[i * 3] = (Math.random() - 0.5) * 1.8; p[i * 3 + 1] = -1.3 + Math.random() * 0.2; p[i * 3 + 2] = (Math.random() - 0.5) * 1.0;
    ea[i * 2] = Math.random(); ea[i * 2 + 1] = 0.3 + Math.random() * 0.5;
  }
  for (var b = 0; b < N_EMB; b++) { respawnEmber(b); embers.geometry.attributes.position.array[b * 3 + 1] += Math.random() * 1.0; }

  var N_DUST = 320, dust = makePoints(N_DUST, 0.05), dp = dust.geometry.attributes.position.array, dc = dust.geometry.attributes.color.array;
  for (var d = 0; d < N_DUST; d++) {
    dp[d * 3] = (Math.random() - 0.5) * 22; dp[d * 3 + 1] = (Math.random() - 0.5) * 12; dp[d * 3 + 2] = -4 - Math.random() * 8;
    var v = 0.15 + Math.random() * 0.35; dc[d * 3] = v * 0.4; dc[d * 3 + 1] = v; dc[d * 3 + 2] = v * 0.9;
  }
  scene.add(dust);

  /* biofuel share drives flame + steam colour (interactive link to the simulator slider) */
  var bio = 0, bioTarget = 0, flame = new T.Color();
  window.CarbonScene = { setBiofuel: function (p) { bioTarget = Math.max(0, Math.min(1, p)); } };
  var slider = document.getElementById("pct");
  if (slider) { slider.addEventListener("input", function () { bioTarget = slider.value / 100; }); bioTarget = slider.value / 100; bio = bioTarget; }

  /* layout + pointer */
  var mouse = { x: 0, y: 0 }, mx = 0, my = 0, W = 1, H = 1, scrollY = 0;
  addEventListener("pointermove", function (e) { mouse.x = e.clientX / innerWidth - 0.5; mouse.y = e.clientY / innerHeight - 0.5; }, { passive: true });
  addEventListener("scroll", function () { scrollY = window.scrollY || 0; }, { passive: true });
  var baseX = 0, baseY = 0, baseS = 1;
  function resize() {
    W = innerWidth; H = innerHeight; renderer.setSize(W, H, false); camera.aspect = W / H; camera.updateProjectionMatrix();
    var wide = W > 820;
    if (isGuest) { baseX = wide ? 2.4 : 0; baseY = wide ? 0.1 : 0.9; baseS = wide ? 0.95 : 0.7; }
    /* app pages: boiler sits dead-centre behind the main content, fixed to the screen */
    else { baseX = wide ? 0.55 : 0; baseY = wide ? 0.0 : 0.2; baseS = wide ? 1.45 : 0.95; }
    canvas.style.opacity = isGuest ? 1 : 1;
    if (reduce) frame(0.016);
  }
  addEventListener("resize", resize); resize();

  var clock = new T.Clock(), running = true, t = 0;
  document.addEventListener("visibilitychange", function () { running = !document.hidden; if (running) { clock.getDelta(); loop(); } });

  function frame(dt) {
    t += dt;
    bio += (bioTarget - bio) * Math.min(1, dt * 3);
    flame.copy(EMBER).lerp(MINT, bio);
    var pulse = 0.75 + Math.sin(t * 2.3) * 0.15 + Math.sin(t * 7.1) * 0.06;
    core.material.color.copy(flame); core.material.opacity = pulse;
    furnace.children[0].material.color.copy(flame); inner.children[0].material.color.copy(flame);

    /* slow turntable + pointer parallax + scroll drift */
    mx += (mouse.x - mx) * 0.05; my += (mouse.y - my) * 0.05;
    rig.position.set(baseX + mx * 0.6, baseY - my * 0.4, 0);
    rig.scale.setScalar(baseS);
    boiler.rotation.y = -0.55 + Math.sin(t * 0.18) * 0.5 + mx * 1.1 ;
    boiler.rotation.x = 0.12 + my * 0.35;
    boiler.position.y = Math.sin(t * 0.8) * 0.06;
    rings.rotation.y = t * 0.12; tick.rotation.z = -t * 0.6;
    drum.children[0].material.opacity = 0.6 + Math.sin(t * 1.6) * 0.15;

    /* steam */
    var sp3 = steam.geometry.attributes.position.array, sc = steam.geometry.attributes.color.array, i, life, f;
    for (i = 0; i < N_STEAM; i++) {
      steamAge[i] += dt * 0.28;
      if (steamAge[i] >= 1) respawnSteam(i, false);
      life = steamAge[i];
      sp3[i * 3] += sp[i].vx * dt * (0.6 + life); sp3[i * 3 + 1] += sp[i].vy * dt; sp3[i * 3 + 2] += sp[i].vz * dt;
      f = Math.sin(Math.min(1, life) * Math.PI) * 0.34;
      sc[i * 3] = (0.55 + bio * -0.1) * f; sc[i * 3 + 1] = (0.78 + bio * 0.15) * f; sc[i * 3 + 2] = 0.8 * f;
    }
    steam.geometry.attributes.position.needsUpdate = true; steam.geometry.attributes.color.needsUpdate = true;

    /* embers */
    var ep = embers.geometry.attributes.position.array, ec = embers.geometry.attributes.color.array;
    for (i = 0; i < N_EMB; i++) {
      ea[i * 2] += dt * 0.5;
      if (ea[i * 2] > 1) respawnEmber(i);
      ep[i * 3 + 1] += ea[i * 2 + 1] * dt * 0.9; ep[i * 3] += Math.sin(t * 2 + i) * dt * 0.1;
      f = Math.sin(Math.min(1, ea[i * 2]) * Math.PI);
      ec[i * 3] = flame.r * f; ec[i * 3 + 1] = flame.g * f; ec[i * 3 + 2] = flame.b * f;
    }
    embers.geometry.attributes.position.needsUpdate = true; embers.geometry.attributes.color.needsUpdate = true;

    dust.rotation.y = Math.sin(t * 0.05) * 0.15 + mx * 0.1; 
    renderer.render(scene, camera);
  }

  function loop() {
    if (!running) return;
    frame(Math.min(clock.getDelta(), 0.05));
    if (!reduce) requestAnimationFrame(loop);
  }
  if (reduce) { frame(0.016); } else { loop(); }
})();
