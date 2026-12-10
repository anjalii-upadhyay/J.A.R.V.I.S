const LESSON = {
 title: 'A server and what is inside',
 terms: [['server', 'A computer whose job is answering requests.'], ['network port', 'Where the cable joins the server to the network.'], ['CPU', 'Follows instructions. The thinker.'], ['software', 'Programs that tell the hardware what to do.'], ['RAM', 'Short-term memory, wiped without power.'], ['disk', 'Long-term storage that survives power off.']],
 quiz: [
  {q: 'Which part forgets everything when the power goes off?', options: ['RAM', 'Disk', 'Network port'], answer: 0, right: 'Right. RAM is fast but forgets; the disk keeps the website.', wrong: 'Not quite. That one keeps its data. RAM is the part that forgets.'},
  {q: 'What does the network port do?', options: ['Stores the website', 'Connects the server to the network', 'Runs the web server program'], answer: 1, right: 'Exactly. Every request arrives there.', wrong: 'That is another part. The port is where the cable joins the server to the network.'},
 ],
 start: [0, 9, 22],
 build(S) {
  const {C} = S, k = {};
  // your laptop, with a browser drawn on its screen
  k.base = S.box(2.6, .14, 1.8, [-8, .07, 2]); S.box(2.6, 1.65, .07, [-8, .95, 1.12], C.dim, [-.12, 0, 0]);
  const scr = S.screen(2.35, 1.4, [-8, .97, 1.16], [-.12, 0, 0]); k.screen = scr.mesh;
  k.setScreen = (st) => scr.draw((g, W, H) => {
   g.fillStyle = '#03101a'; g.fillRect(0, 0, W, H); g.fillStyle = '#082033'; g.fillRect(0, 0, W, 40);
   g.fillStyle = '#02090f'; g.fillRect(80, 10, W - 100, 20); g.fillStyle = '#7fa6bd'; g.font = '14px monospace'; g.fillText('myblog.example/article', 92, 25); g.textAlign = 'center';
   if (st === 'blank') { g.fillStyle = '#6f9ab2'; g.font = '18px monospace'; g.fillText('press Enter to load', W / 2, H / 2 + 20); }
   if (st === 'load') { g.fillStyle = '#ffb547'; [-30, 0, 30].forEach((x) => { g.beginPath(); g.arc(W / 2 + x, H / 2 + 10, 8, 0, 7); g.fill(); }); }
   if (st === 'page') { g.fillStyle = '#ffb547'; g.fillRect(30, 62, 250, 22); g.fillStyle = '#3f7a95'; [100, 118, 136].forEach((y, i) => g.fillRect(30, y, W - 60 - i * 40, 9)); }
   if (st === 'error') { g.strokeStyle = '#ff4d5e'; g.lineWidth = 6; g.beginPath(); g.arc(W / 2, H / 2, 32, 0, 7); g.stroke(); g.fillStyle = '#ff4d5e'; g.font = '16px monospace'; g.fillText('no response · timed out', W / 2, H / 2 + 66); }
  });
  k.setScreen('blank');
  // router
  k.router = S.box(1.3, .32, .9, [-3.5, .16, .8]); S.box(.05, .7, .05, [-3.95, .6, .45]); S.box(.05, .7, .05, [-3.05, .6, .45]);
  k.rled = [-.4, -.13, .13, .4].map((x) => S.light(.09, .05, .02, [-3.5 + x, .2, 1.26], C.grn, 4));
  // the rack: frame, plain servers, a switch on top, and our server as a group so it can slide out
  const rx = 3.2;
  [[-1.5, -.95], [1.5, -.95], [-1.5, .95], [1.5, .95]].forEach(([x, z]) => S.box(.12, 5.6, .12, [rx + x, 2.8, z], C.steel));
  S.box(3.2, .12, 2.1, [rx, 5.6, 0], C.steel); S.box(3.2, .12, 2.1, [rx, .06, 0], C.steel);
  [.7, 1.5, 3.1, 3.9].forEach((y) => { S.box(2.8, .6, 1.8, [rx, y, 0]); [0, 1, 2].forEach((i) => S.light(.5, .03, .01, [rx - .9 + i * .55, y, .91], C.cy, 1.2)); });
  k.sw = S.box(2.8, .45, 1.8, [rx, 4.75, 0], 0x10293a); k.swl = [...Array(8)].map((_, i) => S.light(.12, .08, .01, [rx - 1 + i * .28, 4.75, .91], C.grn, 3));
  k.srv = S.group([rx, 2.3, 0]);
  S.into(k.srv, () => {
   S.box(2.8, .06, 1.8, [0, -.27, 0], 0x0a1f2c); S.box(.05, .55, 1.8, [-1.38, 0, 0], C.steel); S.box(.05, .55, 1.8, [1.38, 0, 0], C.steel);
   S.box(2.8, .55, .05, [0, 0, .9], 0x10293a); k.fled = S.light(.08, .08, .01, [1.15, .1, .93], C.grn, 4);
   k.port = S.box(.32, .16, .12, [-1, -.12, .84], 0x08141c); k.pled = [S.light(.05, .03, .01, [-1.1, -.01, .91], C.grn, .4), S.light(.05, .03, .01, [-.9, -.01, .91], C.am, .4)];
   k.cpu = S.box(.6, .07, .6, [-.15, -.2, -.05], C.steel); k.die = S.light(.32, .02, .32, [-.15, -.16, -.05], C.cy, .3);
   k.fins = [...Array(7)].map((_, i) => S.box(.5, .16, .025, [-.15, -.07, -.28 + i * .075], 0x1d4257));
   k.ramPcb = [0, 1, 2, 3].map((i) => S.box(.03, .2, .75, [.35 + i * .085, -.14, -.05], 0x0e3a2c));
   k.ram = []; k.ramPcb.forEach((b) => [-.24, 0, .24].forEach((z) => k.ram.push(S.light(.012, .08, .15, [b.position.x + .02, -.14, -.05 + z], C.am, .25))));
   k.disk = S.box(.62, .09, .48, [.95, -.2, .42], 0x0b2230); k.plat = S.disc(.17, [.95, -.15, .42], C.cy, .5); k.dled = S.light(.04, .03, .01, [1.22, -.18, .66], C.grn, .4);
   k.fans = [-.7, .7].map((x) => { const g = S.group([x, -.05, -.78]); S.into(g, () => { S.ring(.2, [0, 0, 0], C.cy, .6); [0, 1, 2, 3].forEach((i) => S.box(.17, .05, .01, [0, 0, 0], 0x1d4257, [0, 0, i * Math.PI / 2 + .4]).geometry.translate(.09, 0, 0)); }); return g; });
   k.t1 = S.wire([[-1, -.23, .74], [-.8, -.235, .2], [-.45, -.235, .05]], C.cy, .25, .012);
   k.t2 = S.wire([[.15, -.235, -.05], [.3, -.235, -.05]], C.cy, .25, .012);
   k.t3 = S.wire([[.55, -.235, .1], [.75, -.235, .35], [.68, -.235, .42]], C.cy, .25, .012);
   k.ft1 = S.flow(k.t1, {size: .5, count: 3, speed: .6}); k.ft2 = S.flow(k.t2, {size: .5, count: 2, speed: .8, color: C.am}); k.ft3 = S.flow(k.t3, {size: .5, count: 3, speed: .6, color: C.am});
   k.halo = S.ring(.3, [-.15, .55, -.05], C.am, 0, [Math.PI / 2, 0, 0]);
   k.lamp = S.lamp(0x9fe8ff, 0, [0, .8, .3], 4);
   k.lid = S.box(2.8, .04, 1.8, [0, .29, 0], 0x12304a);
  });
  // cables, and the packets on them
  k.w1 = S.wire([[-6.7, .06, 2], [-5.2, .05, 1.5], [-4.2, .15, 1]]); k.w2 = S.wire([[-2.8, .15, 1], [-.5, .05, .9], [1.4, 1.5, 1.2], [2.2, 4.6, 1]]);
  k.f1 = S.flow(k.w1); k.f2 = S.flow(k.w2, {count: 8, speed: .35}); k.f1b = S.flow(k.w1, {color: C.am, reverse: true}); k.f2b = S.flow(k.w2, {color: C.am, reverse: true, count: 8, speed: .35});
  S.label('your laptop', k.base, [0, 2.1, 0], {kind: 'YOU'});
  k.powered = [k.die, ...k.ram, k.plat, k.dled, k.fled, ...k.pled, k.halo];
  return k;
 },
 tick(S, k, t, dt) {
  k.rled.forEach((l, i) => l.visible = Math.sin(t * 9 + i * 1.9) > -.3);
  k.swl.forEach((l, i) => l.visible = Math.sin(t * 7 + i * 2.3) > -.5);
  if (!k.off) { k.fans.forEach((f) => f.rotation.z += dt * 9); k.plat.rotation.y += dt * (k.spin || 2); }
  k.halo.rotation.z += dt * .8;
 },
 beats: [
  {b: 'This is a rack in a data centre. Every website you visit lives on machines like these.', i: 'A rack of servers in a data centre: where most websites physically live.', p: 'A rack of 1U servers: the physical home of most websites.', run: (S, k) => S.cam([0, 4.5, 13], [0, 2, 0], 3.5)},
  {b: 'You press Enter. Your laptop sends a request: a small message asking for a page.', i: 'Pressing Enter sends an HTTP request, cut into packets.', p: 'Enter fires an HTTP request, split into packets by your network stack.', run: (S, k) => { S.cam([-6, 2.6, 6.5], [-7.5, .8, 1.5], 2.6); k.setScreen('load'); k.f1.on = true; }},
  {b: 'It crosses the network, hop by hop, until it reaches this rack.', i: 'Routers pass it along until it reaches the data centre.', p: 'Routers forward it hop by hop to the top-of-rack switch.', run: (S, k) => { k.f1.on = false; k.f2.on = true; S.cam([-1.5, 3.6, 9], [1.2, 2.6, 0], 2.8); S.label('router', k.router, [0, .9, 0], {kind: 'NETWORK'}); S.label('network switch', k.sw, [-1.9, .2, 0], {kind: 'RACK'}); }},
  {b: 'A server is just a computer whose job is answering requests. Let’s pull one out and open it.', i: 'A server is a computer built to answer requests all day. Let’s open one.', p: 'A server: a computer built to answer requests, all day, without a screen.', term: 'server', run: (S, k) => { k.f2.on = false; S.move(k.srv, [3.2, 2.3, 2.4], 1.6, .4); S.move(k.lid, [0, 1.1, 0], 1.2, 2); S.fade(k.lid, 0, 1, 2.4); S.cam([3.2, 6.4, 5.6], [3.2, 2, 2.35], 2.8, .2); S.dim(k.lamp, 6, 1.2, 2.2); S.sweep(k.srv, {h: 1.2, delay: 2.2}); }},
  {b: 'The request arrives through the network port, where the cable plugs in.', i: 'It arrives through the network port.', p: 'Packets land on the NIC, the network interface card.', term: 'network port', run: (S, k) => { S.cam([2.8, 6, 5.5], [2.75, 2, 2.5], 1.6); S.highlight(k.port); S.label('network port', k.port, [0, .3, 0], {kind: 'IN'}); k.pled.forEach((l) => S.glow(l, S.C.grn, 5, .3)); S.spark(k.sw, k.port, S.C.cy, .6, .3); k.ft1.on = true; }},
  {b: 'The CPU is the thinker. It follows the web server program, the software that knows how to answer.', i: 'The CPU runs the web server program, the software that builds the answer.', p: 'The CPU runs the web server process, software such as nginx, which parses the request.', term: ['CPU', 'software'], run: (S, k) => { S.cam([3.05, 6, 5.3], [3.05, 2, 2.35], 1.6); S.highlight([k.cpu, ...k.fins]); S.glow(k.die, S.C.cy, 5, .5, .4); S.glow(k.halo, S.C.am, 3, .8, .8); S.label('CPU', k.cpu, [-.6, .15, 0], {kind: 'THINKS'}); S.label('web server program', k.halo, [0, .3, 0], {kind: 'SOFTWARE', cls: 'amber'}); }},
  {b: 'It needs the page fast, so it looks in RAM: short-term memory that is wiped when the power goes off.', i: 'Pages it needs often sit in RAM: fast, but wiped without power.', p: 'Hot data is served from RAM, nanoseconds away but volatile.', term: 'RAM', run: (S, k) => { k.ft1.on = false; k.ft2.on = true; S.cam([3.6, 6, 5.3], [3.6, 2, 2.35], 1.6); S.highlight(k.ramPcb); k.ram.forEach((r, i) => S.glow(r, S.C.am, 4, .4, .3 + i * .05)); S.label('RAM', k.ramPcb[3], [.3, .25, 0], {kind: 'FAST · FORGETS', cls: 'amber'}); }},
  {b: 'If it isn’t in RAM, it reads the disk: long-term storage that keeps everything, even with the power off.', i: 'Otherwise it reads the disk, which keeps data with the power off.', p: 'Misses fall through to the SSD: slower, but persistent.', term: 'disk', run: (S, k) => { k.ft2.on = false; k.ft3.on = true; k.spin = 9; S.cam([3.95, 6, 5.6], [3.95, 2, 2.65], 1.6); S.highlight([k.disk]); S.glow(k.plat, S.C.cy, 3, .5); S.glow(k.dled, S.C.grn, 5, .3); S.label('disk', k.disk, [0, .35, 0], {kind: 'SLOW · KEEPS', cls: 'green'}); }},
  {b: 'The finished page goes back out through the port and across the network to you.', i: 'The page goes back out of the port to you.', p: 'The response streams back out of the NIC, across the same path.', run: (S, k) => { k.ft3.on = false; k.spin = 2; k.f2b.on = true; k.f1b.on = true; S.cam([-2.5, 5.5, 12], [-1.5, 1.5, 0], 3); S.tween(.1, () => k.setScreen('page'), 2.6); }},
  {b: 'So a server is a port to listen, a CPU to think, RAM and disk to remember, and software to tell it what to do.', i: 'Port, CPU, RAM, disk and software: that is a server.', p: 'Port, CPU, RAM, disk and software: every server is these five.', run: (S, k) => { k.f2b.on = false; k.f1b.on = false; S.cam([3.2, 6.4, 5.6], [3.2, 2, 2.35], 3); [k.port, [k.cpu, ...k.fins], k.ramPcb, k.disk].forEach((p) => S.highlight(p, {c: S.C.cy})); [[k.port, 'network port', 'LISTENS'], [k.cpu, 'CPU', 'THINKS'], [k.ramPcb[3], 'RAM', 'FAST · FORGETS'], [k.disk, 'disk', 'SLOW · KEEPS']].forEach(([o, t, kd]) => S.label(t, o, [0, .25, 0], {kind: kd})); }},
 ],
 bench: {
  cut: {label: 'Cut the cable', run: (S, k, on) => { S.glow({material: k.w2.mesh.material}, on ? S.C.red : S.C.cy, on ? 1.4 : .45, .4); k.f2.on = false; k.f2b.on = false; k.setScreen(on ? 'error' : 'page'); return on ? 'The request never arrives, so the browser times out. Every part inside is fine; only the path is broken.' : 'Cable fixed. Packets flow again.'; }},
  power: {label: 'Pull the power', run: (S, k, on) => { k.off = on; k.save ??= k.powered.map((m) => m.material.color.clone()); k.powered.forEach((m, i) => on ? m.material.color.setRGB(.02, .03, .04) : m.material.color.copy(k.save[i])); return on ? 'Power gone: RAM is wiped and the CPU stops. The disk still holds the website, so it comes back after a restart.' : 'Power back. RAM refills from the disk.'; }},
  lid: {label: 'Close the lid', run: (S, k, on) => { S.move(k.lid, on ? [0, .29, 0] : [0, 1.1, 0], .8); S.fade(k.lid, on ? 1 : 0, .6); return on ? 'Lid on. The server works the same; you just cannot see inside.' : 'Lid off again.'; }},
 },
};
