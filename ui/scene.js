// Project particles at different depths through a camera that follows the pointer.
function spaceScene(root) {
  const sky = root.querySelector('.space');
  const canvas = sky.querySelector('canvas');
  const ctx = canvas.getContext('2d');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let planet;
  let lastPlanet = -1;
  let dx = 0,
    dy = 0;
  const stars = Array.from({ length: 460 }, () => ({
    x: Math.random() - 0.5,
    y: Math.random() - 0.5,
    z: 0.4 + Math.random() * 2,
    phase: Math.random() * Math.PI * 2,
  }));
  let w,
    h,
    px = 0,
    py = 0,
    frame,
    last = 0,
    visible = true;
  let time = 0;
  function resize() {
    w = sky.clientWidth;
    h = sky.clientHeight;
    const scale = Math.min(devicePixelRatio, 2);
    canvas.width = w * scale;
    canvas.height = h * scale;
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    draw();
  }
  function draw() {
    ctx.clearRect(0, 0, w, h);
    sky.style.setProperty('--dx', px + 'px');
    sky.style.setProperty('--dy', py + 'px');
    ctx.fillStyle = '#eeeaff';
    for (const star of stars) {
      const z = ((star.z - ((time * 0.008) % 2) + 1.6) % 2) + 0.4;
      const x = w / 2 + (star.x * w * 2 + px * 1.5) / z;
      const y = h / 2 + (star.y * h * 2 + py * 1.5) / z;
      ctx.globalAlpha =
        (0.53 + 0.39 * Math.sin(time * 0.9 + star.phase)) * Math.min(1, (2.4 - z) * 3, (z - 0.4) * 5);
      ctx.beginPath();
      ctx.arc(x, y, 0.96 / z, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
    // A grazing orbital path with a luminous satellite, on an inclined plane.
    for (const side of [-1, 1]) {
      const radius = Math.max(w * 0.32, 320);
      const theta = time * 0.09 + (side < 0 ? 1.12 : 2.35);
      ctx.save();
      ctx.translate(side < 0 ? w * 0.09 : w * 0.92, side < 0 ? h * 0.46 : h * 0.36);
      ctx.rotate(-0.43);
      ctx.scale(side, 1);
      ctx.strokeStyle = 'rgba(193,188,255,.19)';
      ctx.lineWidth = 0.8;
      ctx.beginPath();
      ctx.ellipse(0, 0, radius, radius * 0.236, 0, 0, 2 * Math.PI);
      ctx.stroke();
      const z = Math.sin(theta) * radius * 0.97;
      if (z > 0) {
        ctx.translate(radius * Math.cos(theta), z * 0.243);
        const glow = ctx.createRadialGradient(0, 0, 0, 0, 0, 14);
        glow.addColorStop(0, '#ffffff');
        glow.addColorStop(0.16, '#b1acff');
        glow.addColorStop(0.32, '#8564ff70');
        glow.addColorStop(1, '#715cff00');
        ctx.fillStyle = glow;
        ctx.fillRect(-14, -14, 28, 28);
        ctx.fillStyle = '#fff';
      }
      ctx.restore();
    }
  }
  function animate(now) {
    if (now - last >= 32) {
      time += Math.min(0.1, (now - last) / 1000);
      if (planet === undefined) planet = gasGiant(sky.querySelector('.saturn'));
      if (planet && time - lastPlanet > 0.045) {
        dx += (px - dx) * 0.12;
        dy += (py - dy) * 0.12;
        planet(time, dx, dy);
        lastPlanet = time;
      }
      last = now;
      draw();
    }
    frame = requestAnimationFrame(animate);
  }
  function resume() {
    cancelAnimationFrame(frame);
    if (visible && !document.hidden && !reduced.matches && !root.classList.contains('still')) {
      frame = requestAnimationFrame(animate);
    } else {
      px = py = 0;
      draw();
    }
  }
  const observer = new ResizeObserver(resize);
  observer.observe(sky);
  const inView = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    resume();
  });
  inView.observe(sky);
  root.onpointermove = (event) => {
    if (reduced.matches || root.classList.contains('still') || event.pointerType === 'touch') return;
    px = (event.clientX / w - 0.5) * 14;
    py = (event.clientY / h - 0.5) * 10;
    const card = event.target.closest('.tile');
    if (card) {
      const b = card.getBoundingClientRect();
      card.style.transform =
        'perspective(750px) rotateX(' +
        (0.5 - (event.clientY - b.top) / b.height) * 9 +
        'deg) rotateY(' +
        ((event.clientX - b.left) / b.width - 0.5) * 10 +
        'deg) translateZ(9px)';
      card.onpointerleave = () => (card.style.transform = '');
    }
  };
  document.addEventListener('visibilitychange', resume);
  reduced.addEventListener('change', resume);
  return {
    resume,
    destroy() {
      cancelAnimationFrame(frame);
      observer.disconnect();
      inView.disconnect();
      reduced.removeEventListener('change', resume);
      document.removeEventListener('visibilitychange', resume);
    },
  };
}
